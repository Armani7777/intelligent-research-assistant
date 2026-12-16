from django.apps import AppConfig


class AlgorithmsConfig(AppConfig):
    name = "apps.algorithms"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        from . import recommendation, retrieval, textgraph  # noqa: F401 - registers the implementations
