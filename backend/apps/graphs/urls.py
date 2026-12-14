from django.urls import path

from . import views

urlpatterns = [
    path("graphs/build", views.BuildView.as_view()),
    path("graphs", views.GraphsView.as_view()),
    path("graphs/<uuid:id>", views.GraphView.as_view()),
    path("projects/<uuid:project_id>/graphs", views.ProjectGraphsView.as_view()),
]
