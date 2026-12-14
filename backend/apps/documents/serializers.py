from rest_framework import serializers

from .citations import CSL_TYPES, FIELDS
from .models import Document, Snapshot


class ProjectRefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()


class DocumentSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    project = ProjectRefSerializer()
    title = serializers.CharField()
    revision = serializers.IntegerField()
    citation_style = serializers.ChoiceField(choices=Document.Style.choices)
    word_count = serializers.IntegerField()
    citation_count = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class DocumentSerializer(DocumentSummarySerializer):
    content = serializers.JSONField()


class DocumentListQuerySerializer(serializers.Serializer):
    project = serializers.UUIDField(required=False)


class DocumentCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=300, trim_whitespace=True)
    citation_style = serializers.ChoiceField(choices=Document.Style.choices, default=Document.Style.APA)


class DocumentPatchSerializer(serializers.Serializer):
    base_revision = serializers.IntegerField(min_value=1)
    title = serializers.CharField(max_length=300, trim_whitespace=True, required=False)
    content = serializers.JSONField(required=False)
    citation_style = serializers.ChoiceField(choices=Document.Style.choices, required=False)
    keep_mine = serializers.BooleanField(required=False, default=False)


class SnapshotSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    revision = serializers.IntegerField()
    kind = serializers.ChoiceField(choices=Snapshot.Kind.choices)
    label = serializers.CharField()
    word_count = serializers.IntegerField()
    created_at = serializers.DateTimeField()


class SnapshotDetailSerializer(SnapshotSerializer):
    title = serializers.CharField()
    content = serializers.JSONField()


class SnapshotCreateSerializer(serializers.Serializer):
    label = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class RestoreSerializer(serializers.Serializer):
    base_revision = serializers.IntegerField(min_value=1)


class StyleQuerySerializer(serializers.Serializer):
    style = serializers.ChoiceField(choices=Document.Style.choices, required=False)


class ExportQuerySerializer(StyleQuerySerializer):
    format = serializers.ChoiceField(choices=["markdown", "html"])


class RenderedCitationSerializer(serializers.Serializer):
    id = serializers.CharField()
    text = serializers.CharField(allow_blank=True)
    missing_item_ids = serializers.ListField(child=serializers.CharField())


class BibEntrySerializer(serializers.Serializer):
    item_id = serializers.CharField()
    text = serializers.CharField()
    html = serializers.CharField(allow_blank=True)


class BibliographySerializer(serializers.Serializer):
    style = serializers.ChoiceField(choices=Document.Style.choices)
    style_title = serializers.CharField()
    engine = serializers.CharField()
    citations = RenderedCitationSerializer(many=True)
    entries = BibEntrySerializer(many=True)
    missing_item_ids = serializers.ListField(child=serializers.CharField())


class CslNameSerializer(serializers.Serializer):
    family = serializers.CharField(max_length=200, required=False, allow_blank=True)
    given = serializers.CharField(max_length=200, required=False, allow_blank=True)
    literal = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate(self, attrs):
        attrs = {k: v.strip() for k, v in attrs.items() if v and v.strip()}
        if not attrs.get("family") and not attrs.get("literal"):
            raise serializers.ValidationError("Each author needs a family name or a full name.")
        if attrs.get("literal") and (attrs.get("family") or attrs.get("given")):
            raise serializers.ValidationError("Use either a full name or family and given names.")
        return attrs


class CslFieldsSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=CSL_TYPES, required=False)
    title = serializers.CharField(max_length=1000, required=False)
    authors = CslNameSerializer(many=True, required=False, max_length=500)
    year = serializers.IntegerField(min_value=1000, max_value=2100, required=False, allow_null=True)
    container_title = serializers.CharField(max_length=500, required=False, allow_blank=True)
    volume = serializers.CharField(max_length=40, required=False, allow_blank=True)
    issue = serializers.CharField(max_length=40, required=False, allow_blank=True)
    page = serializers.CharField(max_length=40, required=False, allow_blank=True)
    publisher = serializers.CharField(max_length=300, required=False, allow_blank=True)
    doi = serializers.CharField(max_length=300, required=False, allow_blank=True)
    url = serializers.URLField(max_length=1000, required=False, allow_blank=True)


class CitationMetadataPutSerializer(serializers.Serializer):
    overrides = CslFieldsSerializer()


class CitationMetadataSerializer(serializers.Serializer):
    effective = serializers.DictField()
    overrides = serializers.DictField()
    source = serializers.DictField(child=serializers.ChoiceField(choices=["paper", "override"]))


assert set(CslFieldsSerializer().fields) == set(FIELDS)
