from rest_framework import serializers

from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="user.full_name", read_only=True)
    is_owner = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            "id",
            "rating",
            "title",
            "comment",
            "author_name",
            "is_verified_purchase",
            "is_owner",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_is_owner(self, obj: Review) -> bool:
        request = self.context.get("request")
        if request is None or not request.user or not request.user.is_authenticated:
            return False
        return obj.user_id == request.user.id


class ReviewCreateUpdateSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    comment = serializers.CharField(max_length=2000)

    def validate_comment(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Review comment cannot be empty.")
        return cleaned
