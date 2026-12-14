from django.urls import path

from . import views

urlpatterns = [
    path("library/items/<uuid:item_id>/files", views.ItemFilesView.as_view()),
    path("files/<uuid:id>", views.FileView.as_view()),
    path("files/<uuid:id>/content", views.FileContentView.as_view()),
    path("files/<uuid:id>/reparse", views.ReparseView.as_view()),
    path("files/<uuid:id>/search", views.FileSearchView.as_view()),
    path("files/<uuid:id>/highlights", views.HighlightsView.as_view()),
    path("highlights/<uuid:id>", views.HighlightView.as_view()),
]
