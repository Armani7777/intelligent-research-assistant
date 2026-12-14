from rest_framework import serializers

from .models import Highlight, PaperFile


class PaperFileSerializer(serializers.ModelSerializer):
    library_item_id = serializers.UUIDField(read_only=True)
    status_detail = serializers.SerializerMethodField()
    parser = serializers.SerializerMethodField()

    class Meta:
        model = PaperFile
        fields = [
            "id",
            "library_item_id",
            "filename",
            "size_bytes",
            "sha256",
            "page_count",
            "text_pages",
            "status",
            "status_detail",
            "parser",
            "created_at",
            "parsed_at",
        ]

    def get_status_detail(self, f) -> str | None:
        return f.status_detail or None

    def get_parser(self, f) -> str | None:
        return f.parser or None


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()


class FileSearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(min_length=1, max_length=200, trim_whitespace=True)


class FileSearchHitSerializer(serializers.Serializer):
    page = serializers.IntegerField()
    snippet = serializers.CharField()
    chunk_id = serializers.IntegerField()


class FileSearchResponseSerializer(serializers.Serializer):
    results = FileSearchHitSerializer(many=True)
    total = serializers.IntegerField()


class RectField(serializers.ListField):
    child = serializers.FloatField(min_value=0, max_value=1)

    def __init__(self, **kw):
        super().__init__(min_length=4, max_length=4, **kw)


class HighlightSerializer(serializers.ModelSerializer):
    file_id = serializers.UUIDField(read_only=True)
    rects = serializers.ListField(child=RectField(), min_length=1, max_length=50)
    quote = serializers.CharField(max_length=5000, allow_blank=True, trim_whitespace=False)
    comment = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")
    page = serializers.IntegerField(min_value=1)

    class Meta:
        model = Highlight
        fields = ["id", "file_id", "page", "rects", "quote", "color", "comment", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class HighlightPatchSerializer(serializers.Serializer):
    color = serializers.ChoiceField(choices=Highlight.Color.choices, required=False)
    comment = serializers.CharField(max_length=5000, allow_blank=True, required=False)
