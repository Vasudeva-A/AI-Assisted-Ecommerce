import hmac
from datetime import timedelta
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Address, EmailToken, User
from .tokens import blacklist_all_user_tokens, hash_token, issue_email_token, issue_jwt_pair

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


def is_google_oauth_enabled() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def send_verification_email(user: User) -> None:
    raw_token = issue_email_token(
        user,
        EmailToken.Purpose.VERIFY_EMAIL,
        timedelta(hours=settings.EMAIL_VERIFICATION_TTL_HOURS),
    )
    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={raw_token}"
    send_mail(
        subject="Verify your email address",
        message=(
            f"Hello {user.full_name},\n\n"
            f"Verify your email address by opening this link:\n{verify_url}\n\n"
            f"This link expires in {settings.EMAIL_VERIFICATION_TTL_HOURS} hours."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def send_password_reset_email(user: User) -> None:
    raw_token = issue_email_token(
        user,
        EmailToken.Purpose.RESET_PASSWORD,
        timedelta(minutes=settings.PASSWORD_RESET_TTL_MINUTES),
    )
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
    send_mail(
        subject="Reset your password",
        message=(
            f"Hello {user.full_name},\n\n"
            f"Reset your password by opening this link:\n{reset_url}\n\n"
            f"This link expires in {settings.PASSWORD_RESET_TTL_MINUTES} minutes. "
            "If you did not request this, you can ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def register_user(email: str, full_name: str, password: str) -> tuple[User, str, str]:
    with transaction.atomic():
        user = User.objects.create_user(email=email, password=password, full_name=full_name)
    send_verification_email(user)
    access_token, refresh_token = issue_jwt_pair(user)
    return user, access_token, refresh_token


def consume_email_token(raw_token: str, purpose: str) -> User:
    token_hash = hash_token(raw_token)
    now = timezone.now()
    with transaction.atomic():
        token = (
            EmailToken.objects.select_related("user")
            .filter(token_hash=token_hash, purpose=purpose)
            .first()
        )
        if token is None:
            raise ValidationError({"token": "This link is invalid."})
        if token.used_at is not None:
            raise ValidationError({"token": "This link has already been used."})
        if token.expires_at <= now:
            raise ValidationError({"token": "This link has expired."})

        # Conditional update guarantees a token can only be consumed once under concurrency.
        updated = EmailToken.objects.filter(
            pk=token.pk,
            used_at__isnull=True,
            expires_at__gt=now,
        ).update(used_at=now)
        if updated != 1:
            raise ValidationError({"token": "This link has already been used."})
        return token.user


def verify_user_email(raw_token: str) -> User:
    user = consume_email_token(raw_token, EmailToken.Purpose.VERIFY_EMAIL)
    if not user.is_email_verified:
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified", "updated_at"])
    return user


def resend_verification_email(email: str) -> None:
    user = User.objects.filter(email=email, is_active=True, is_email_verified=False).first()
    if user is not None:
        send_verification_email(user)


def login_user(request, email: str, password: str) -> tuple[User, str, str]:
    user = authenticate(request=request, username=email, password=password)
    if user is None:
        raise AuthenticationFailed("Invalid email or password.")
    if not user.is_active:
        raise PermissionDenied("This account has been deactivated.")
    access_token, refresh_token = issue_jwt_pair(user)
    return user, access_token, refresh_token


def refresh_user_session(raw_refresh: str | None) -> tuple[str, str]:
    if not raw_refresh:
        raise AuthenticationFailed("Refresh token is missing.")
    try:
        old_token = RefreshToken(raw_refresh)
        user_id = old_token.payload.get("user_id")
        user = User.objects.filter(pk=user_id, is_active=True).first()
        if user is None:
            raise AuthenticationFailed("Account is unavailable.")
        old_token.blacklist()
    except TokenError:
        raise AuthenticationFailed("Refresh token is invalid or expired.")

    return issue_jwt_pair(user)


def logout_user(raw_refresh: str | None) -> None:
    if not raw_refresh:
        return
    try:
        RefreshToken(raw_refresh).blacklist()
    except TokenError:
        pass


def request_password_reset(email: str) -> None:
    user = User.objects.filter(email=email, is_active=True).first()
    if user is not None:
        send_password_reset_email(user)


def reset_user_password(raw_token: str, new_password: str) -> User:
    user = consume_email_token(raw_token, EmailToken.Purpose.RESET_PASSWORD)
    if not user.is_active:
        raise ValidationError({"token": "This account is deactivated."})
    validate_password(new_password, user=user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    blacklist_all_user_tokens(user)
    return user


def change_user_password(user: User, current_password: str, new_password: str) -> tuple[str, str]:
    if not user.has_usable_password():
        raise ValidationError(
            {"current_password": "This account uses Google sign-in. Use password reset to set one."}
        )
    if not user.check_password(current_password):
        raise ValidationError({"current_password": "Current password is incorrect."})
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    blacklist_all_user_tokens(user)
    return issue_jwt_pair(user)


def update_user_profile(user: User, validated_data: dict) -> User:
    update_fields = ["updated_at"]

    if "full_name" in validated_data:
        user.full_name = validated_data["full_name"]
        update_fields.append("full_name")

    if "phone" in validated_data:
        user.phone = validated_data["phone"]
        update_fields.append("phone")

    old_avatar_name = user.avatar.name if user.avatar else None
    if validated_data.get("remove_avatar") and old_avatar_name:
        user.avatar.delete(save=False)
        user.avatar = None
        update_fields.append("avatar")
    elif "avatar" in validated_data and validated_data["avatar"] is not None:
        if old_avatar_name:
            user.avatar.delete(save=False)
        user.avatar = validated_data["avatar"]
        update_fields.append("avatar")

    user.save(update_fields=update_fields)
    return user


def deactivate_user_account(user: User, password: str = "", confirm_text: str = "") -> None:
    if user.has_usable_password():
        if not password or not user.check_password(password):
            raise ValidationError({"password": "Enter your current password to deactivate."})
    elif confirm_text.strip().upper() != "DEACTIVATE":
        raise ValidationError({"confirm_text": "Type DEACTIVATE to confirm."})

    user.is_active = False
    user.save(update_fields=["is_active", "updated_at"])
    blacklist_all_user_tokens(user)


def create_user_address(user: User, validated_data: dict) -> Address:
    with transaction.atomic():
        has_existing = Address.objects.filter(user=user).exists()
        is_default = validated_data.get("is_default", False) or not has_existing
        if is_default:
            Address.objects.filter(user=user, is_default=True).update(is_default=False)
        return Address.objects.create(user=user, **{**validated_data, "is_default": is_default})


def update_user_address(user: User, address: Address, validated_data: dict) -> Address:
    with transaction.atomic():
        if validated_data.get("is_default"):
            Address.objects.filter(user=user, is_default=True).exclude(pk=address.pk).update(
                is_default=False
            )
        for field, value in validated_data.items():
            setattr(address, field, value)
        address.save()
        return address


def delete_user_address(user: User, address: Address) -> None:
    was_default = address.is_default
    with transaction.atomic():
        address.delete()
        if was_default:
            replacement = Address.objects.filter(user=user).first()
            if replacement is not None:
                replacement.is_default = True
                replacement.save(update_fields=["is_default", "updated_at"])


def set_default_user_address(user: User, address: Address) -> Address:
    with transaction.atomic():
        Address.objects.filter(user=user, is_default=True).exclude(pk=address.pk).update(
            is_default=False
        )
        address.is_default = True
        address.save(update_fields=["is_default", "updated_at"])
        return address


def build_google_authorize_url(state: str) -> str:
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def verify_oauth_state(expected_state: str | None, received_state: str | None) -> bool:
    if not expected_state or not received_state:
        return False
    return hmac.compare_digest(expected_state, received_state)


def exchange_google_code(code: str) -> dict:
    token_response = requests.post(
        GOOGLE_TOKEN_URL,
        data={
            "code": code,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "grant_type": "authorization_code",
        },
        timeout=10,
    )
    if token_response.status_code != 200:
        raise AuthenticationFailed("Failed to exchange Google authorization code.")

    access_token = token_response.json().get("access_token")
    if not access_token:
        raise AuthenticationFailed("Google response did not include an access token.")

    userinfo_response = requests.get(
        GOOGLE_USERINFO_URL,
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=10,
    )
    if userinfo_response.status_code != 200:
        raise AuthenticationFailed("Failed to fetch Google user profile.")
    return userinfo_response.json()


def authenticate_google_profile(profile: dict) -> tuple[User, str, str]:
    sub = (profile.get("sub") or "").strip()
    email = (profile.get("email") or "").strip().lower()
    email_verified = bool(profile.get("email_verified"))
    full_name = (profile.get("name") or email.split("@")[0]).strip()[:150]

    if not sub or not email or not email_verified:
        raise AuthenticationFailed("Google account email must be verified.")

    user = User.objects.filter(google_sub=sub).first()
    if user is None:
        user = User.objects.filter(email=email).first()
        if user is not None:
            if not user.is_active:
                raise PermissionDenied("This account has been deactivated.")
            user.google_sub = sub
            user.is_email_verified = True
            user.save(update_fields=["google_sub", "is_email_verified", "updated_at"])
        else:
            user = User.objects.create_user(
                email=email,
                password=None,
                full_name=full_name,
                google_sub=sub,
                is_email_verified=True,
            )
    elif not user.is_active:
        raise PermissionDenied("This account has been deactivated.")

    access_token, refresh_token = issue_jwt_pair(user)
    return user, access_token, refresh_token
