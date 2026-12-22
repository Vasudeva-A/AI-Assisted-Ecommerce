from django.urls import path

from .views import (
    AgentActionCancelView,
    AgentActionConfirmView,
    AgentChatView,
    AgentHistoryView,
    AgentStatusView,
)

urlpatterns = [
    path("status/", AgentStatusView.as_view(), name="agent-status"),
    path("history/", AgentHistoryView.as_view(), name="agent-history"),
    path("chat/", AgentChatView.as_view(), name="agent-chat"),
    path(
        "actions/<uuid:action_id>/confirm/",
        AgentActionConfirmView.as_view(),
        name="agent-action-confirm",
    ),
    path(
        "actions/<uuid:action_id>/cancel/",
        AgentActionCancelView.as_view(),
        name="agent-action-cancel",
    ),
]
