from django.urls import path

from . import views

urlpatterns = [
    path("skills/", views.skills, name="skills"),
    path("skills/<slug:slug>/", views.skill_detail, name="skill_detail"),
    path("tools/", views.tools, name="tools"),
    path("tools/<slug:slug>/", views.tool_detail, name="tool_detail"),
    path("experience/", views.experience_list, name="experience_list"),
    path("experience/<slug:slug>/", views.experience_detail, name="experience_detail"),
    path("education/", views.education, name="education"),
    path("education/<slug:slug>/", views.education_detail, name="education_detail"),
]
