from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .identifiers import identifier_url
from .models import Paper

ABSTRACT_PREVIEW = 600


def _ids(p: Paper) -> dict[str, str]:
    if p.owner_workspace_id:
        return dict(p.private_identifiers)
    return {i.scheme: i.value for i in p.identifiers.all()}


def _sources(p: Paper) -> list[str]:
    out = []
    ids = _ids(p)
    if "openalex" in ids:
        out.append("openalex")
    if p.corpora.all():
        out.append("arxiv-corpus")
    if p.owner_workspace_id:
        out.append("import")
    return out


def missing_fields(p: Paper) -> list[str]:
    ids = _ids(p)
    m = []
    if "doi" not in ids:
        m.append("doi")
    if not p.venue:
        m.append("venue")
    if p.cited_by_count is None:
        m.append("citation_count")
    if not p.abstract:
        m.append("abstract")
    if p.publication_year is None:
        m.append("year")
    return m


class PaperSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    authors = serializers.SerializerMethodField()
    authors_total = serializers.IntegerField()
    year = serializers.IntegerField(source="publication_year", allow_null=True)
    publication_date = serializers.DateField(allow_null=True)
    venue = serializers.SerializerMethodField()
    type = serializers.SerializerMethodField()
    doi = serializers.SerializerMethodField()
    arxiv_id = serializers.SerializerMethodField()
    is_oa = serializers.BooleanField(allow_null=True)
    oa_url = serializers.SerializerMethodField()
    cited_by_count = serializers.IntegerField(allow_null=True)
    abstract = serializers.SerializerMethodField()
    sources = serializers.SerializerMethodField()
    missing = serializers.SerializerMethodField()
    library_item_id = serializers.SerializerMethodField()

    def get_library_item_id(self, p) -> str | None:
        # The caller's own library item for this paper, when the view supplied the lookup in context.
        found = self.context.get("library_ids", {}).get(p.id)
        return str(found) if found else None

    def get_authors(self, p) -> list[str]:
        return [a.name for a in p.authorships.all()[:10]]

    def get_venue(self, p) -> str | None:
        return p.venue or None

    def get_type(self, p) -> str | None:
        return p.type or None

    def get_doi(self, p) -> str | None:
        return _ids(p).get("doi")

    def get_arxiv_id(self, p) -> str | None:
        return _ids(p).get("arxiv")

    def get_oa_url(self, p) -> str | None:
        return p.oa_url or None

    def get_abstract(self, p) -> str | None:
        if not p.abstract:
            return None
        return (
            p.abstract if len(p.abstract) <= ABSTRACT_PREVIEW else p.abstract[:ABSTRACT_PREVIEW].rsplit(" ", 1)[0] + "…"
        )

    def get_sources(self, p) -> list[str]:
        return _sources(p)

    def get_missing(self, p) -> list[str]:
        return missing_fields(p)


class AuthorSerializer(serializers.Serializer):
    name = serializers.CharField()
    position = serializers.IntegerField()
    orcid = serializers.CharField(allow_null=True)


class IdentifierSerializer(serializers.Serializer):
    scheme = serializers.CharField()
    value = serializers.CharField()
    url = serializers.URLField()


class ProvenanceSerializer(serializers.Serializer):
    provider = serializers.CharField()
    external_id = serializers.CharField()
    retrieved_at = serializers.DateTimeField()
    licence = serializers.CharField()


class PaperDetailSerializer(PaperSummarySerializer):
    authors = serializers.SerializerMethodField()  # type: ignore[assignment]
    identifiers = serializers.SerializerMethodField()
    provenance = serializers.SerializerMethodField()
    language = serializers.SerializerMethodField()
    references = serializers.SerializerMethodField()

    @extend_schema_field(AuthorSerializer(many=True))
    def get_authors(self, p) -> list[dict]:  # type: ignore[override]
        return AuthorSerializer(
            [{"name": a.name, "position": a.position, "orcid": a.orcid or None} for a in p.authorships.all()], many=True
        ).data

    def get_abstract(self, p) -> str | None:
        return p.abstract or None

    @extend_schema_field(IdentifierSerializer(many=True))
    def get_identifiers(self, p) -> list[dict]:
        rows = [
            {"scheme": i.scheme, "value": i.value, "url": identifier_url(i.scheme, i.value)}
            for i in p.identifiers.all()
        ]
        return IdentifierSerializer(sorted(rows, key=lambda r: r["scheme"]), many=True).data

    @extend_schema_field(ProvenanceSerializer(many=True))
    def get_provenance(self, p) -> list[dict]:
        return ProvenanceSerializer(p.source_records.all().order_by("provider"), many=True).data

    def get_language(self, p) -> str | None:
        return p.language or None

    def get_references(self, p) -> list[str] | None:
        return None  # reference lists arrive with the citation graph (V1)


class BudgetSerializer(serializers.Serializer):
    provider = serializers.CharField()
    spent_today_usd = serializers.FloatField()
    limit_usd = serializers.FloatField()
    resets_at = serializers.CharField()
    keyed = serializers.BooleanField()


class SearchResponseSerializer(serializers.Serializer):
    results = PaperSummarySerializer(many=True)
    page = serializers.IntegerField()
    per_page = serializers.IntegerField()
    total = serializers.IntegerField(allow_null=True)
    source = serializers.ChoiceField(choices=["openalex", "local"])
    algorithm = serializers.CharField()
    cached = serializers.BooleanField()
    cost_usd = serializers.FloatField()
    budget = BudgetSerializer(allow_null=True)
    search_run_id = serializers.UUIDField()


class SearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(min_length=1, max_length=300, trim_whitespace=True)
    source = serializers.ChoiceField(choices=["openalex", "local"], default="openalex")
    year_from = serializers.IntegerField(min_value=1000, max_value=2100, required=False)
    year_to = serializers.IntegerField(min_value=1000, max_value=2100, required=False)
    type = serializers.RegexField(r"^[a-z\-]{2,40}$", required=False)
    oa = serializers.BooleanField(required=False, default=False)
    sort = serializers.ChoiceField(choices=["relevance", "date", "citations"], default="relevance")
    page = serializers.IntegerField(min_value=1, max_value=400, default=1)
    per_page = serializers.IntegerField(min_value=10, max_value=50, default=25)

    def validate(self, attrs):
        if attrs.get("year_from") and attrs.get("year_to") and attrs["year_from"] > attrs["year_to"]:
            raise serializers.ValidationError({"year_to": ["Must be the same as or after year_from."]})
        return attrs
