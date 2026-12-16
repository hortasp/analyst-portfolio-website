from django.urls import path

from . import views

urlpatterns = [
    path("", views.agent_page, name="agent"),
    path("ask/", views.ask, name="agent_ask"),
    path("history/", views.history, name="agent_history"),
    path("reset/", views.reset, name="agent_reset"),
]
