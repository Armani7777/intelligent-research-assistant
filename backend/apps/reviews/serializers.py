from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.documents.serializers import ProjectRefSerializer
from apps.files.models import PaperFile

from . import services
from .models import Column, Entry


def Reason():  # noqa: N802 - field factory; DRF fields cannot be shared
    return serializers.CharField(max_length=80)


class CountsSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    pending = serializers.IntegerField()
    included = serializers.IntegerField()
    excluded = serializers.IntegerField()
    maybe = serializers.IntegerField()
    excluded_by_reason = serializers.DictField(child=serializers.IntegerField())


class ReviewSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    project = ProjectRefSerializer()
    title = serializers.CharField()
    question = serializers.CharField()
    criteria = serializers.CharField()
    exclusion_reasons = serializers.ListField(child=serializers.CharField())
    counts = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()

    def get_counts(self, obj) -> CountsSerializer:
        return services.counts(obj)


class ReviewWriteSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    question = serializers.CharField(max_length=2000, required=False, allow_blank=True)
    criteria = serializers.CharField(max_length=5000, required=False, allow_blank=True)
    exclusion_reasons = serializers.ListField(child=Reason(), max_length=30, required=False)


class ReviewListQuery(serializers.Serializer):
    project = serializers.UUIDField(required=False)


class AddEntriesSerializer(serializers.Serializer):
    item_ids = serializers.ListField(child=serializers.UUIDField(), max_length=500, required=False)
    from_project = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if not attrs.get("from_project") and not attrs.get("item_ids"):
            raise serializers.ValidationError("Give item_ids or from_project.")
        return attrs


class AddEntriesResult(serializers.Serializer):
    added = serializers.IntegerField()
    skipped = serializers.IntegerField()


class EntryQuery(serializers.Serializer):
    decision = serializers.ChoiceField(choices=Entry.Decision.choices, required=False)
    q = serializers.CharField(max_length=200, required=False, allow_blank=True)


class EvidenceSerializer(serializers.Serializer):
    file_id = serializers.UUIDField(allow_null=True)
    page = serializers.IntegerField(min_value=1)
    quote = serializers.CharField(max_length=1000)


class EvidenceInSerializer(EvidenceSerializer):
    file_id = serializers.UUIDField()


class CellSerializer(serializers.Serializer):
    value = serializers.CharField(allow_blank=True)
    evidence = serializers.SerializerMethodField()
    updated_at = serializers.DateTimeField()

    @extend_schema_field(EvidenceSerializer(allow_null=True))
    def get_evidence(self, c):
        if not c.evidence_page:
            return None
        return {"file_id": c.evidence_file_id, "page": c.evidence_page, "quote": c.evidence_quote}


class EntryItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    authors = serializers.ListField(child=serializers.CharField())
    year = serializers.IntegerField(allow_null=True)
    venue = serializers.CharField()
    files = serializers.ListField(child=serializers.DictField())


class EntrySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    item = serializers.SerializerMethodField()
    decision = serializers.ChoiceField(choices=Entry.Decision.choices)
    reason = serializers.CharField()
    note = serializers.CharField()
    decided_at = serializers.DateTimeField(allow_null=True)
    cells = serializers.SerializerMethodField()

    def get_item(self, e) -> EntryItemSerializer:
        p = e.item.paper
        return {
            "id": e.item_id,
            "title": p.title,
            "authors": [a.name for a in p.authorships.all()],
            "year": p.publication_year,
            "venue": p.venue,
            "files": [
                {"id": str(f.id), "filename": f.filename, "page_count": f.page_count}
                for f in e.item.files.all()
                if f.status == PaperFile.Status.READY
            ],
        }

    @extend_schema_field(serializers.DictField(child=CellSerializer()))
    def get_cells(self, e):
        return {str(c.column_id): CellSerializer(c).data for c in e.cells.all()}


class EntryPatchSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=Entry.Decision.choices, required=False)
    reason = serializers.CharField(max_length=80, required=False, allow_blank=True)
    note = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class ColumnSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    kind = serializers.ChoiceField(choices=Column.Kind.choices)
    choices = serializers.ListField(child=serializers.CharField())
    position = serializers.IntegerField()


class ColumnWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=80)
    kind = serializers.ChoiceField(choices=Column.Kind.choices, default=Column.Kind.TEXT)
    choices = serializers.ListField(child=Reason(), max_length=30, required=False)
    position = serializers.IntegerField(min_value=0, required=False)


class CellPutSerializer(serializers.Serializer):
    value = serializers.CharField(max_length=5000, allow_blank=True, trim_whitespace=False)
    evidence = EvidenceInSerializer(required=False, allow_null=True)


class ExportQuery(serializers.Serializer):
    format = serializers.ChoiceField(choices=["csv"])
