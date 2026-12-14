from django.urls import path

from . import views

urlpatterns = [
    path("assistant/status", views.StatusView.as_view()),
    path("assistant/consent", views.ConsentView.as_view()),
    path("assistant/conversations", views.ConversationsView.as_view()),
    path("assistant/conversations/<uuid:id>", views.ConversationView.as_view()),
    path("assistant/conversations/<uuid:id>/messages", views.MessagesView.as_view()),
]
