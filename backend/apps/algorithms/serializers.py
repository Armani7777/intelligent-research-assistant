from rest_framework import serializers

from apps.papers.serializers import PaperSummarySerializer


class AlgorithmSerializer(serializers.Serializer):
    capability = serializers.ChoiceField(choices=["retrieval", "recommendation"])
    id = serializers.CharField()
    version = serializers.IntegerField()
    description = serializers.CharField()
    default = serializers.BooleanField()


class AlgorithmRefSerializer(serializers.Serializer):
    id = serializers.CharField()
    version = serializers.IntegerField()


class PassageQuerySerializer(serializers.Serializer):
    q = serializers.CharField(min_length=1, max_length=300, trim_whitespace=True)
    project = serializers.UUIDField(required=False)
    item = serializers.UUIDField(required=False)
    k = serializers.IntegerField(min_value=1, max_value=50, default=10)
    algorithm = serializers.CharField(max_length=64, required=False)


class PassageSerializer(serializers.Serializer):
    chunk_id = serializers.IntegerField(allow_null=True)
    library_item_id = serializers.UUIDField()
    paper_id = serializers.UUIDField()
    paper_title = serializers.CharField()
    source = serializers.ChoiceField(choices=["pdf", "abstract"])
    file_id = serializers.UUIDField(allow_null=True)
    page = serializers.IntegerField(allow_null=True)
    char_start = serializers.IntegerField(allow_null=True)
    char_end = serializers.IntegerField(allow_null=True)
    text = serializers.CharField()
    score = serializers.FloatField()


class PassageResponseSerializer(serializers.Serializer):
    results = PassageSerializer(many=True)
    algorithm = AlgorithmRefSerializer()
    run_id = serializers.IntegerField()
    total_candidates = serializers.IntegerField()


class RecommendationRequestSerializer(serializers.Serializer):
    seed_item_ids = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=50, required=False)
    project_id = serializers.UUIDField(required=False)
    k = serializers.IntegerField(min_value=1, max_value=50, default=20)
    algorithm = serializers.CharField(max_length=64, required=False)

    def validate(self, attrs):
        if bool(attrs.get("seed_item_ids")) == bool(attrs.get("project_id")):
            raise serializers.ValidationError({"seed_item_ids": ["Give either seed_item_ids or project_id."]})
        return attrs


class RecommendationSerializer(serializers.Serializer):
    paper = PaperSummarySerializer()
    score = serializers.FloatField()
    reasons = serializers.ListField(child=serializers.CharField())


class SeedWarningSerializer(serializers.Serializer):
    paper_id = serializers.UUIDField()
    title = serializers.CharField()
    reliability = serializers.FloatField()


class RecommendationResponseSerializer(serializers.Serializer):
    results = RecommendationSerializer(many=True)
    algorithm = AlgorithmRefSerializer()
    run_id = serializers.IntegerField()
    seeds = serializers.IntegerField()
    scope = serializers.CharField()
    seed_warnings = SeedWarningSerializer(many=True)
