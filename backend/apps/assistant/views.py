from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.library import services as library

from . import serializers as s
from . import services


def _status(request):
    return Response(s.AssistantStatusSerializer(services.status(request.user.workspace)).data)


class StatusView(APIView):
    @extend_schema(responses={200: s.AssistantStatusSerializer})
    def get(self, request):
        return _status(request)


class ConsentView(APIView):
    @extend_schema(request=s.ConsentWriteSerializer, responses={200: s.AssistantStatusSerializer})
    def post(self, request):
        b = s.ConsentWriteSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        services.set_consent(request.user.workspace, b.validated_data["accept"])
        return _status(request)

    @extend_schema(responses={200: s.AssistantStatusSerializer})
    def delete(self, request):
        services.set_consent(request.user.workspace, False)
        return _status(request)


class ConversationsView(APIView):
    @extend_schema(parameters=[s.ConversationListQuery], responses={200: s.ConversationSerializer(many=True)})
    def get(self, request):
        q = s.ConversationListQuery(data=request.query_params)
        q.is_valid(raise_exception=True)
        qs = services.conversations_for(request.user.workspace).order_by("-updated_at")
        if q.validated_data.get("project"):
            qs = qs.filter(project_id=q.validated_data["project"])
        return Response(s.ConversationSerializer(qs, many=True).data)

    @extend_schema(request=s.ConversationWriteSerializer, responses={201: s.ConversationSerializer})
    def post(self, request):
        ws = request.user.workspace
        b = s.ConversationWriteSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        d = b.validated_data
        project = library.get_project(ws, d["project_id"]) if d.get("project_id") else None
        c = services.conversations_for(ws).create(
            workspace=ws, project=project, title=d.get("title") or "New conversation"
        )
        return Response(s.ConversationSerializer(c).data, status=201)


class ConversationView(APIView):
    @extend_schema(responses={200: s.ConversationSerializer})
    def get(self, request, id):
        return Response(s.ConversationSerializer(services.get_conversation(request.user.workspace, id)).data)

    @extend_schema(request=s.ConversationWriteSerializer, responses={200: s.ConversationSerializer})
    def patch(self, request, id):
        c = services.get_conversation(request.user.workspace, id)
        b = s.ConversationWriteSerializer(data=request.data, partial=True)
        b.is_valid(raise_exception=True)
        if b.validated_data.get("title"):
            c.title = b.validated_data["title"]
            c.save(update_fields=["title", "updated_at"])
        return Response(s.ConversationSerializer(c).data)

    @extend_schema(responses={204: None})
    def delete(self, request, id):
        services.get_conversation(request.user.workspace, id).delete()
        return Response(status=204)


class MessagesView(APIView):
    @extend_schema(responses={200: s.AssistantMessageSerializer(many=True)})
    def get(self, request, id):
        c = services.get_conversation(request.user.workspace, id)
        return Response(s.AssistantMessageSerializer(c.messages.order_by("created_at"), many=True).data)

    @extend_schema(request=s.AskSerializer, responses={201: s.AssistantMessageSerializer})
    def post(self, request, id):
        ws = request.user.workspace
        c = services.get_conversation(ws, id)
        b = s.AskSerializer(data=request.data)
        b.is_valid(raise_exception=True)
        m = services.ask(
            ws, c, b.validated_data["question"], b.validated_data["item_ids"], provider=_provider_override()
        )
        return Response(s.AssistantMessageSerializer(m).data, status=201)


def _provider_override():
    """Seam for tests: they patch this to return a fake provider. Production returns None (the real client)."""
    return None
