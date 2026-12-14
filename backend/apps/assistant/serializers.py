from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.documents.serializers import ProjectRefSerializer

from .models import AssistantMessage, Conversation


class ConsentStateSerializer(serializers.Serializer):
    accepted = serializers.BooleanField()
    accepted_at = serializers.DateTimeField(allow_null=True)


class AssistantBudgetSerializer(serializers.Serializer):
    month = serializers.CharField()
    cap_usd = serializers.DecimalField(max_digits=10, decimal_places=2, coerce_to_string=False)
    spent_usd = serializers.DecimalField(max_digits=12, decimal_places=6, coerce_to_string=False)
    reserved_usd = serializers.DecimalField(max_digits=12, decimal_places=6, coerce_to_string=False)


class AssistantStatusSerializer(serializers.Serializer):
    configured = serializers.BooleanField()
    provider = serializers.ChoiceField(choices=["anthropic", "none"])
    model = serializers.CharField(allow_null=True)
    message = serializers.CharField()
    consent = ConsentStateSerializer()
    budget = AssistantBudgetSerializer()
    disclosure = serializers.CharField()


class ConsentWriteSerializer(serializers.Serializer):
    accept = serializers.BooleanField()


class ConversationSerializer(serializers.ModelSerializer):
    project = ProjectRefSerializer(allow_null=True, read_only=True)
    message_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "title", "project", "created_at", "updated_at", "message_count"]

    def get_message_count(self, o) -> int:
        return o.messages.count()


class ConversationWriteSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    project_id = serializers.UUIDField(required=False, allow_null=True)


class ConversationListQuery(serializers.Serializer):
    project = serializers.UUIDField(required=False)


class SentenceSerializer(serializers.Serializer):
    text = serializers.CharField()
    sources = serializers.ListField(child=serializers.CharField())
    supported = serializers.BooleanField()


class AssistantSourceSerializer(serializers.Serializer):
    key = serializers.CharField()
    library_item_id = serializers.UUIDField()
    paper_id = serializers.UUIDField()
    paper_title = serializers.CharField()
    kind = serializers.ChoiceField(choices=["pdf", "abstract"])
    file_id = serializers.UUIDField(allow_null=True)
    page = serializers.IntegerField(allow_null=True)
    chunk_id = serializers.IntegerField(allow_null=True)
    text = serializers.CharField()


class ScopeSerializer(serializers.Serializer):
    project_id = serializers.UUIDField(allow_null=True)
    item_ids = serializers.ListField(child=serializers.UUIDField())


class AssistantMessageSerializer(serializers.ModelSerializer):
    answer = serializers.SerializerMethodField()
    sources = serializers.SerializerMethodField()
    scope = serializers.SerializerMethodField()
    cost_usd = serializers.DecimalField(max_digits=10, decimal_places=6, coerce_to_string=False)
    error = serializers.SerializerMethodField()
    model = serializers.SerializerMethodField()

    class Meta:
        model = AssistantMessage
        fields = [
            "id", "question", "scope", "status", "answer", "sources", "provider", "model", "prompt_version",
            "input_tokens", "output_tokens", "cost_usd", "error", "created_at",
        ]  # fmt: skip

    @extend_schema_field(SentenceSerializer(many=True))
    def get_answer(self, o):
        return o.answer

    @extend_schema_field(AssistantSourceSerializer(many=True))
    def get_sources(self, o):
        return o.sources

    @extend_schema_field(ScopeSerializer)
    def get_scope(self, o):
        return {"project_id": o.scope.get("project_id"), "item_ids": o.scope.get("item_ids", [])}

    def get_error(self, o) -> str | None:
        return o.error or None

    def get_model(self, o) -> str | None:
        return o.model or None


class AskSerializer(serializers.Serializer):
    question = serializers.CharField(min_length=1, max_length=2000, trim_whitespace=True)
    item_ids = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=50, default=list)
