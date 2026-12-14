"""Consistent error envelope: {"error": {code, message, fields, request_id}}."""

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404, JsonResponse
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from .middleware import current_request_id


def envelope(code: str, message: str, fields: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "fields": fields or {}, "request_id": current_request_id()}}


def _flatten(detail) -> dict[str, list[str]]:
    if isinstance(detail, dict):
        return {k: [str(x) for x in (v if isinstance(v, list) else [v])] for k, v in detail.items()}
    return {"non_field_errors": [str(x) for x in (detail if isinstance(detail, list) else [detail])]}


def exception_handler(exc, context):
    if isinstance(exc, exceptions.NotAuthenticated | exceptions.AuthenticationFailed):
        return Response(envelope("not_authenticated", "Authentication required."), status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()
    response = drf_exception_handler(exc, context)
    if response is None:
        return None  # unhandled: Django returns 500 and logs it with the request id
    if isinstance(exc, exceptions.ValidationError):
        fields = _flatten(exc.detail)
        code = getattr(exc, "envelope_code", "validation_error")
        if code == "validation_error":
            message = "Some fields are invalid."
        else:
            # A specific code carries one human message: take it from whichever field raised it.
            first = fields.get("non_field_errors") or next((v for v in fields.values() if v), [""])
            message = first[0]
        response.data = envelope(code, message, fields)
    else:
        code = getattr(exc, "default_code", "error")
        response.data = envelope(code, str(getattr(exc, "detail", "Error")))
    return response


def csrf_failure(request, reason=""):
    return JsonResponse(envelope("csrf_failed", "CSRF verification failed. Reload the page and try again."), status=403)
