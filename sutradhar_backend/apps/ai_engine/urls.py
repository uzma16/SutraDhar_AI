from django.urls import path

from .views import AIResponseView, GenerateAIResponseView

urlpatterns = [
    path(
        "scenarios/<int:pk>/generate-response/",
        GenerateAIResponseView.as_view(),
        name="scenario-generate-ai-response",
    ),
    path(
        "scenarios/<int:pk>/ai-response/",
        AIResponseView.as_view(),
        name="scenario-ai-response",
    ),
]