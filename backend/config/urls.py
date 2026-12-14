from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from apps.core import views as core

urlpatterns = [
    path("health/live", core.live),
    path("health/ready", core.ready),
    path("api/v1/schema", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.projects.urls")),
    path("api/v1/", include("apps.papers.urls")),
    path("api/v1/", include("apps.library.urls")),
    path("api/v1/", include("apps.files.urls")),
    path("api/v1/", include("apps.algorithms.urls")),
    path("api/v1/", include("apps.documents.urls")),
    path("api/v1/", include("apps.reviews.urls")),
    path("api/v1/", include("apps.graphs.urls")),
    path("api/v1/", include("apps.assistant.urls")),
]
