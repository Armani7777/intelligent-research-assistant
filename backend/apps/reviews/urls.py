from django.urls import path

from . import views

urlpatterns = [
    path("reviews", views.ReviewsView.as_view()),
    path("projects/<uuid:project_id>/reviews", views.ProjectReviewsView.as_view()),
    path("reviews/<uuid:id>", views.ReviewView.as_view()),
    path("reviews/<uuid:id>/entries", views.EntriesView.as_view()),
    path("reviews/<uuid:id>/columns", views.ColumnsView.as_view()),
    path("reviews/<uuid:id>/export", views.ExportView.as_view()),
    path("review-entries/<uuid:id>", views.EntryView.as_view()),
    path("review-entries/<uuid:id>/cells/<uuid:column_id>", views.CellView.as_view()),
    path("review-columns/<uuid:id>", views.ColumnView.as_view()),
]
