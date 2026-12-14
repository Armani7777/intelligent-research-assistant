from django.urls import path

from . import views

urlpatterns = [
    path("documents", views.DocumentsView.as_view()),
    path("projects/<uuid:project_id>/documents", views.ProjectDocumentsView.as_view()),
    path("documents/<uuid:id>", views.DocumentView.as_view()),
    path("documents/<uuid:id>/snapshots", views.SnapshotsView.as_view()),
    path("documents/<uuid:id>/bibliography", views.BibliographyView.as_view()),
    path("documents/<uuid:id>/export", views.ExportView.as_view()),
    path("snapshots/<uuid:id>", views.SnapshotView.as_view()),
    path("snapshots/<uuid:id>/restore", views.RestoreView.as_view()),
    path("library/items/<uuid:item_id>/citation-metadata", views.CitationMetadataView.as_view()),
]
