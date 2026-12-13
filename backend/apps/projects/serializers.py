from rest_framework import serializers

from .models import Project


class ProjectSerializer(serializers.ModelSerializer):
    title = serializers.CharField(max_length=200, allow_blank=False, trim_whitespace=True)
    question = serializers.CharField(max_length=2000, required=False, allow_blank=True, default="")
    description = serializers.CharField(max_length=10000, required=False, allow_blank=True, default="")

    class Meta:
        model = Project
        fields = ["id", "title", "question", "description", "status", "created_at", "updated_at", "archived_at"]
        read_only_fields = ["id", "status", "created_at", "updated_at", "archived_at"]
