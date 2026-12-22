from django.contrib import admin

from .models import ChatMessage, ChatSession, PendingAction


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "is_active", "updated_at")
    list_filter = ("is_active",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "session", "role", "created_at")
    list_filter = ("role",)
    readonly_fields = ("created_at",)


@admin.register(PendingAction)
class PendingActionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "action_type", "status", "expires_at", "executed_at")
    list_filter = ("action_type", "status")
    readonly_fields = ("created_at", "updated_at", "executed_at")
