from django.urls import path

from . import views

urlpatterns = [
    path("", views.study_list, name="study_list"),
    path("<slug:slug>/", views.study_detail, name="study_detail"),
]
