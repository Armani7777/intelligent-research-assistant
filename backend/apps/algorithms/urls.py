from django.urls import path

from . import views

urlpatterns = [
    path("algorithms", views.AlgorithmsView.as_view()),
    path("retrieval/passages", views.PassagesView.as_view()),
    path("recommendations", views.RecommendationsView.as_view()),
    path("assistant/status", views.AssistantStatusView.as_view()),
]
