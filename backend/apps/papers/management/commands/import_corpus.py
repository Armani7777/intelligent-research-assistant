import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.papers.corpus import import_corpus


class Command(BaseCommand):
    help = "Import a local arXiv corpus (JSONL as in arxiv-similar-paper-retrieval, or the plan's CSV schema)."

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--name", required=True)
        parser.add_argument("--format", choices=["jsonl", "csv"])

    def handle(self, path, name, format=None, **_):
        p = Path(path)
        if not p.is_file():
            raise CommandError(f"File not found: {p}")
        try:
            report = import_corpus(p, name, format)
        except ValueError as e:
            raise CommandError(str(e)) from e
        self.stdout.write(json.dumps(report.as_dict(), indent=2))
