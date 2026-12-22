from django.http import StreamingHttpResponse
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .actions import cancel_pending_action, confirm_pending_action, serialize_pending_action
from .ollama_client import check_ollama_health
from .serializers import ChatRequestSerializer, get_max_message_length
from .services import (
    clear_session_history,
    get_session_for_request,
    serialize_session_history,
    set_guest_cookie,
    stream_agent_reply,
)


class AgentStatusView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        health = check_ollama_health(use_cache=True)
        return Response(
            {
                **health,
                "max_message_length": get_max_message_length(),
                "is_authenticated": bool(request.user and request.user.is_authenticated),
            }
        )


@method_decorator(csrf_protect, name="dispatch")
class AgentHistoryView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(serialize_session_history(request))

    def delete(self, request):
        clear_session_history(request)
        return Response({"detail": "Chat history cleared."})


@method_decorator(csrf_protect, name="dispatch")
class AgentChatView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "agent_chat"

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message_text = serializer.validated_data["message"]

        session, new_guest_token = get_session_for_request(request, create=True)
        response = StreamingHttpResponse(
            stream_agent_reply(request, session, message_text),
            content_type="text/event-stream; charset=utf-8",
        )
        response["Cache-Control"] = "no-cache"
        response["X-Accel-Buffering"] = "no"
        if new_guest_token:
            set_guest_cookie(response, new_guest_token)
        return response


@method_decorator(csrf_protect, name="dispatch")
class AgentActionConfirmView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "agent_action"

    def post(self, request, action_id):
        action = confirm_pending_action(request.user, action_id)
        return Response(
            {"action": serialize_pending_action(action)},
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_protect, name="dispatch")
class AgentActionCancelView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "agent_action"

    def post(self, request, action_id):
        action = cancel_pending_action(request.user, action_id)
        return Response(
            {"action": serialize_pending_action(action)},
            status=status.HTTP_200_OK,
        )
