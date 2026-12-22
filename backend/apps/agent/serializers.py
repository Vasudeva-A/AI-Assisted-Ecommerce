from django.conf import settings
from rest_framework import serializers


def get_max_message_length() -> int:
    return int(getattr(settings, "AGENT_MAX_MESSAGE_LENGTH", 1000))


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField(
        trim_whitespace=True,
        allow_blank=False,
        max_length=1000,
    )

    def validate_message(self, value: str) -> str:
        max_len = get_max_message_length()
        if len(value) > max_len:
            raise serializers.ValidationError(f"Message must be {max_len} characters or fewer.")
        return value
