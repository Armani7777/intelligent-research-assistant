from rest_framework import serializers

from apps.documents.serializers import ProjectRefSerializer

from .models import SavedGraph

RELATIONS = ["seed", "reference", "citation"]


class BuildSerializer(serializers.Serializer):
    seed_item_id = serializers.UUIDField()
    direction = serializers.ChoiceField(choices=SavedGraph.Direction.choices, default="both")
    limit = serializers.IntegerField(min_value=10, max_value=50, default=30)


class GraphNodeSerializer(serializers.Serializer):
    paper_id = serializers.UUIDField()
    title = serializers.CharField()
    authors = serializers.ListField(child=serializers.CharField())
    authors_total = serializers.IntegerField()
    year = serializers.IntegerField(allow_null=True)
    venue = serializers.CharField(allow_blank=True)
    cited_by_count = serializers.IntegerField(allow_null=True)
    relation = serializers.ChoiceField(choices=RELATIONS)
    library_item_id = serializers.UUIDField(allow_null=True)


class GraphEdgeSerializer(serializers.Serializer):
    source = serializers.UUIDField()
    target = serializers.UUIDField()
    kind = serializers.ChoiceField(choices=["cites"])


class GraphProvenanceSerializer(serializers.Serializer):
    provider = serializers.CharField()
    licence = serializers.CharField()
    retrieved_at = serializers.DateTimeField()
    cached = serializers.BooleanField()
    cost_usd = serializers.FloatField()
    references_total = serializers.IntegerField(allow_null=True)
    citations_total = serializers.IntegerField(allow_null=True)


class TruncatedSerializer(serializers.Serializer):
    references = serializers.BooleanField()
    citations = serializers.BooleanField()


class GraphSerializer(serializers.Serializer):
    seed = serializers.UUIDField()
    nodes = GraphNodeSerializer(many=True)
    edges = GraphEdgeSerializer(many=True)
    provenance = GraphProvenanceSerializer()
    truncated = TruncatedSerializer()


class SaveNodeSerializer(serializers.Serializer):
    paper_id = serializers.UUIDField()
    relation = serializers.ChoiceField(choices=RELATIONS)


class SaveGraphSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    seed_item_id = serializers.UUIDField()
    direction = serializers.ChoiceField(choices=SavedGraph.Direction.choices)
    limit = serializers.IntegerField(min_value=10, max_value=50)
    nodes = SaveNodeSerializer(many=True, max_length=101, min_length=1)


class SavedGraphSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    project = ProjectRefSerializer()
    title = serializers.CharField()
    seed_item_id = serializers.UUIDField(allow_null=True)
    direction = serializers.ChoiceField(choices=SavedGraph.Direction.choices)
    limit = serializers.IntegerField()
    node_count = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()

    def get_node_count(self, g) -> int:
        return len(g.node_ids)


class SavedGraphSerializer(SavedGraphSummarySerializer):
    nodes = GraphNodeSerializer(many=True)
    edges = GraphEdgeSerializer(many=True)


class GraphListQuery(serializers.Serializer):
    project = serializers.UUIDField(required=False)
