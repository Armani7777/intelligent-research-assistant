from django.urls import path

from . import views

U = "<uuid:id>"

urlpatterns = [
    path("library/items", views.LibraryItemsView.as_view()),
    path("library/items/bulk-save", views.BulkSaveView.as_view()),
    path("library/items/bulk", views.BulkActionView.as_view()),
    path(f"library/items/{U}", views.LibraryItemView.as_view()),
    path("library/summary", views.SummaryView.as_view()),
    path("library/collections", views.CollectionsView.as_view()),
    path(f"library/collections/{U}", views.CollectionView.as_view()),
    path("library/tags", views.TagsView.as_view()),
    path(f"library/tags/{U}", views.TagView.as_view()),
    path("library/imports", views.ImportPreviewView.as_view()),
    path(f"library/imports/{U}/commit", views.ImportCommitView.as_view()),
    path("library/export", views.ExportView.as_view()),
    path("notes", views.NotesView.as_view()),
    path(f"notes/{U}", views.NoteView.as_view()),
]
