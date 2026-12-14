"""Maps (capability, algorithm id) to an implementation and version. The default comes from settings, never the UI."""

import time
from dataclasses import asdict, dataclass

from django.conf import settings
from django.db.models import Max, Sum
from rest_framework.exceptions import ValidationError

from .contracts import CONTRACT_VERSION
from .models import AlgorithmRun


@dataclass(frozen=True)
class Registered:
    capability: str
    id: str
    version: int
    description: str
    factory: type


_REGISTRY: dict[tuple[str, str], Registered] = {}


def register(capability: str, id: str, version: int, description: str):
    def deco(cls):
        _REGISTRY[(capability, id)] = Registered(capability, id, version, description, cls)
        return cls

    return deco


def default_id(capability: str) -> str:
    return settings.IRA_ALGORITHM_DEFAULTS[capability]


def available() -> list[dict]:
    return [
        {
            "capability": r.capability,
            "id": r.id,
            "version": r.version,
            "description": r.description,
            "default": r.id == default_id(r.capability),
        }
        for r in sorted(_REGISTRY.values(), key=lambda r: (r.capability, r.id))
    ]


def resolve(capability: str, algorithm_id: str | None = None) -> Registered:
    key = (capability, algorithm_id or default_id(capability))
    if key not in _REGISTRY:
        raise ValidationError({"algorithm": [f"Unknown {capability} algorithm."]})
    return _REGISTRY[key]


def corpus_snapshot() -> dict:
    from apps.papers.models import Corpus

    agg = Corpus.objects.aggregate(records=Sum("record_count"), latest=Max("imported_at"))
    return {
        "corpus_records": agg["records"] or 0,
        "latest_import": agg["latest"].isoformat() if agg["latest"] else None,
    }


def run(capability: str, algorithm_id: str | None, workspace, request, method: str):
    """Call the implementation and log the run, also when it fails."""
    reg = resolve(capability, algorithm_id)
    params = {
        k: (str(v) if not isinstance(v, (int, float, str, bool, type(None))) else v)
        for k, v in asdict(request).items()
        if k != "workspace_id"
    }
    if isinstance(params.get("seed_paper_ids"), str):
        params["seed_paper_ids"] = [str(x) for x in request.seed_paper_ids]
    log = AlgorithmRun(
        workspace=workspace,
        capability=capability,
        algorithm_id=reg.id,
        version=reg.version,
        contract_version=CONTRACT_VERSION,
        params=params,
        corpus_snapshot=corpus_snapshot(),
    )
    t0 = time.perf_counter()
    try:
        result = getattr(reg.factory(), method)(request)
    except Exception as exc:
        log.error = f"{type(exc).__name__}: {exc}"[:300]
        log.latency_ms = int((time.perf_counter() - t0) * 1000)
        log.save()
        raise
    items = result[0] if isinstance(result, tuple) else result
    log.result_count = len(items)
    log.latency_ms = int((time.perf_counter() - t0) * 1000)
    log.save()
    return reg, log, result
