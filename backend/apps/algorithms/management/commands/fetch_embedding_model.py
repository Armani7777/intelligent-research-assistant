"""Download the pinned bge-small-en-v1.5 ONNX model into IRA_EMBED_MODEL_DIR and verify SHA-256."""

import shutil
import tempfile
from pathlib import Path

import httpx
from django.core.management.base import BaseCommand, CommandError

from apps.algorithms import embeddings as emb

BASE = "https://huggingface.co/{repo}/resolve/{rev}/{path}"


class Command(BaseCommand):
    help = "Download the text-graph-ppr embedding model (bge-small-en-v1.5, MIT) at its pinned revision."

    def handle(self, *args, **opts):
        d = emb.model_dir()
        for rel, digest in emb.FILES.items():
            dest = d / rel
            if dest.is_file() and emb.sha256(dest) == digest:
                self.stdout.write(f"ok   {rel}")
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            url = BASE.format(repo=emb.REPO, rev=emb.REVISION, path=rel)
            with tempfile.NamedTemporaryFile(delete=False, dir=dest.parent) as tmp:
                with httpx.stream("GET", url, follow_redirects=True, timeout=120) as r:
                    r.raise_for_status()
                    for chunk in r.iter_bytes(1 << 20):
                        tmp.write(chunk)
            got = emb.sha256(Path(tmp.name))
            if got != digest:
                Path(tmp.name).unlink()
                raise CommandError(f"{rel}: sha256 {got} != pinned {digest}")
            shutil.move(tmp.name, dest)
            self.stdout.write(f"got  {rel}")
        self.stdout.write(self.style.SUCCESS(f"Model ready in {d}"))
