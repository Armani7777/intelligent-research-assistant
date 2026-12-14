from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.papers.serializers import PaperSummarySerializer

from .models import LibraryItem

UUIDS = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=200)


class RefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()


class ItemFileSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    filename = serializers.CharField()
    status = serializers.CharField()
    page_count = serializers.IntegerField(allow_null=True)


class LibraryItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=LibraryItem.Status.choices)
    paper = PaperSummarySerializer()
    collections = RefSerializer(many=True)
    tags = RefSerializer(many=True)
    projects = serializers.SerializerMethodField()
    note_count = serializers.SerializerMethodField()
    files = ItemFileSerializer(many=True)
    added_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()

    @extend_schema_field(RefSerializer(many=True))
    def get_projects(self, it) -> list[dict]:
        return RefSerializer([{"id": p.id, "name": p.title} for p in it.projects.all()], many=True).data

    def get_note_count(self, it) -> int:
        return it.note_count if hasattr(it, "note_count") else it.notes.count()


class ItemListResponse(serializers.Serializer):
    results = LibraryItemSerializer(many=True)
    total = serializers.IntegerField()
    page = serializers.IntegerField()
    per_page = serializers.IntegerField()


class ItemQuerySerializer(serializers.Serializer):
    q = serializers.CharField(max_length=200, required=False, trim_whitespace=True)
    status = serializers.ChoiceField(choices=LibraryItem.Status.choices, required=False)
    collection = serializers.CharField(max_length=40, required=False)  # uuid or "none"
    tag = serializers.UUIDField(required=False)
    project = serializers.UUIDField(required=False)
    sort = serializers.ChoiceField(choices=["added", "title", "year"], default="added")
    page = serializers.IntegerField(min_value=1, default=1)
    per_page = serializers.IntegerField(min_value=10, max_value=100, default=50)


class SaveItemSerializer(serializers.Serializer):
    paper_id = serializers.UUIDField()
    project_id = serializers.UUIDField(required=False, allow_null=True)
    collection_id = serializers.UUIDField(required=False, allow_null=True)
    status = serializers.ChoiceField(choices=LibraryItem.Status.choices, required=False)


class BulkSaveSerializer(serializers.Serializer):
    paper_ids = UUIDS
    project_id = serializers.UUIDField(required=False, allow_null=True)
    collection_id = serializers.UUIDField(required=False, allow_null=True)


class BulkSaveResponse(serializers.Serializer):
    saved = serializers.IntegerField()
    created = serializers.IntegerField()
    item_ids = serializers.ListField(child=serializers.UUIDField())


class ItemPatchSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=LibraryItem.Status.choices, required=False)
    tags = serializers.ListField(child=serializers.CharField(max_length=60), max_length=50, required=False)
    collection_ids = serializers.ListField(child=serializers.UUIDField(), max_length=200, required=False)
    project_ids = serializers.ListField(child=serializers.UUIDField(), max_length=200, required=False)


class BulkActionSerializer(serializers.Serializer):
    item_ids = UUIDS
    action = serializers.ChoiceField(
        choices=[
            "set_status",
            "add_tag",
            "remove_tag",
            "add_to_collection",
            "remove_from_collection",
            "add_to_project",
            "remove_from_project",
            "delete",
        ]
    )
    value = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class CountResponse(serializers.Serializer):
    affected = serializers.IntegerField()


class CollectionSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    name = serializers.CharField(max_length=120)
    parent_id = serializers.UUIDField(allow_null=True, required=False)
    item_count = serializers.IntegerField(read_only=True, default=0)
    created_at = serializers.DateTimeField(read_only=True)


class CollectionPatchSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    parent_id = serializers.UUIDField(allow_null=True, required=False)


class TagSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    item_count = serializers.IntegerField()


class SummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    by_status = serializers.DictField(child=serializers.IntegerField())
    notes = serializers.IntegerField()
    collections = serializers.IntegerField()


class NotePaperSerializer(serializers.Serializer):
    library_item_id = serializers.UUIDField()
    paper_id = serializers.UUIDField()
    title = serializers.CharField()


class NoteSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    body = serializers.CharField(max_length=20000, allow_blank=False, trim_whitespace=False)
    project_id = serializers.UUIDField(allow_null=True, required=False)
    library_item_id = serializers.UUIDField(allow_null=True, required=False)
    paper = serializers.SerializerMethodField()
    project_title = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    @extend_schema_field(NotePaperSerializer(allow_null=True))
    def get_paper(self, n) -> dict | None:
        if not n.library_item_id:
            return None
        return {
            "library_item_id": n.library_item_id,
            "paper_id": n.library_item.paper_id,
            "title": n.library_item.paper.title,
        }

    def get_project_title(self, n) -> str | None:
        return n.project.title if n.project_id else None


class NotePatchSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False, allow_blank=True)
    body = serializers.CharField(max_length=20000, required=False, trim_whitespace=False)
    project_id = serializers.UUIDField(allow_null=True, required=False)
    library_item_id = serializers.UUIDField(allow_null=True, required=False)


class NoteQuerySerializer(serializers.Serializer):
    project = serializers.UUIDField(required=False)
    library_item = serializers.UUIDField(required=False)


class ImportPreviewRequest(serializers.Serializer):
    format = serializers.ChoiceField(choices=["bibtex", "ris", "csv"])
    filename = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    content = serializers.CharField(max_length=5_000_000, trim_whitespace=False)


class ImportEntrySerializer(serializers.Serializer):
    index = serializers.IntegerField()
    status = serializers.ChoiceField(choices=["new", "duplicate_in_library", "duplicate_in_file", "error"])
    title = serializers.CharField(allow_blank=True)
    authors = serializers.ListField(child=serializers.CharField())
    year = serializers.IntegerField(allow_null=True)
    venue = serializers.CharField(allow_blank=True, allow_null=True)
    doi = serializers.CharField(allow_null=True)
    arxiv_id = serializers.CharField(allow_null=True)
    paper_id = serializers.UUIDField(allow_null=True)
    error = serializers.CharField(allow_null=True)


class ImportPreviewResponse(serializers.Serializer):
    id = serializers.UUIDField()
    format = serializers.CharField()
    filename = serializers.CharField()
    counts = serializers.DictField(child=serializers.IntegerField())
    entries = ImportEntrySerializer(many=True)


class ImportCommitRequest(serializers.Serializer):
    skip = serializers.ListField(child=serializers.IntegerField(min_value=0), required=False, default=list)
    project_id = serializers.UUIDField(required=False, allow_null=True)
    collection_id = serializers.UUIDField(required=False, allow_null=True)


class ImportReport(serializers.Serializer):
    created_papers = serializers.IntegerField()
    linked_existing = serializers.IntegerField()
    skipped = serializers.IntegerField()
    item_ids = serializers.ListField(child=serializers.UUIDField())


class ExportQuerySerializer(serializers.Serializer):
    format = serializers.ChoiceField(choices=["bibtex", "ris", "csv"])
    ids = serializers.CharField(required=False, max_length=8000)  # comma-separated library item ids
    collection = serializers.UUIDField(required=False)
    tag = serializers.UUIDField(required=False)
    project = serializers.UUIDField(required=False)
