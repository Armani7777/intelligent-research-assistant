from django.urls import re_path

from . import views

urlpatterns = [
    re_path(r"^papers/search$", views.PaperSearchView.as_view()),
    re_path(rf"^papers/(?P<id>{views.UUID_RX})$", views.PaperDetailView.as_view()),
]
