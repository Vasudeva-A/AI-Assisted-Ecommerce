import secrets

from django.conf import settings
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.cart.services import CART_COOKIE_NAME, clear_cart_cookie, merge_guest_cart_into_user

from .authentication import enforce_csrf
from .models import Address
from .serializers import (
    AddressSerializer,
    ChangePasswordSerializer,
    DeactivateAccountSerializer,
    EmailSerializer,
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    TokenSerializer,
    UserSerializer,
)
from .services import (
    authenticate_google_profile,
    build_google_authorize_url,
    change_user_password,
    create_user_address,
    deactivate_user_account,
    delete_user_address,
    exchange_google_code,
    is_google_oauth_enabled,
    login_user,
    logout_user,
    refresh_user_session,
    register_user,
    request_password_reset,
    resend_verification_email,
    reset_user_password,
    set_default_user_address,
    update_user_address,
    update_user_profile,
    verify_oauth_state,
    verify_user_email,
)
from .tokens import clear_auth_cookies, set_auth_cookies


class CsrfCookieView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        token = get_token(request)
        return Response({"csrfToken": token})


class AuthConfigView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, _request):
        enabled = is_google_oauth_enabled()
        start_url = ""
        if enabled:
            callback_base = settings.GOOGLE_REDIRECT_URI.rsplit("/callback/", 1)[0]
            start_url = f"{callback_base}/"
        return Response({"googleOAuthEnabled": enabled, "googleOAuthStartUrl": start_url})


class RegisterView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "register"

    def post(self, request):
        enforce_csrf(request)
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, access_token, refresh_token = register_user(
            email=serializer.validated_data["email"],
            full_name=serializer.validated_data["full_name"],
            password=serializer.validated_data["password"],
        )
        guest_token = request.COOKIES.get(CART_COOKIE_NAME)
        merge_guest_cart_into_user(guest_token, user)
        response = Response(
            {
                "user": UserSerializer(user, context={"request": request}).data,
                "message": "Account created. Check the email console for your verification link.",
            },
            status=status.HTTP_201_CREATED,
        )
        set_auth_cookies(response, access_token, refresh_token)
        if guest_token:
            clear_cart_cookie(response)
        return response


class VerifyEmailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        enforce_csrf(request)
        serializer = TokenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = verify_user_email(serializer.validated_data["token"])
        return Response(
            {
                "message": "Email verified successfully.",
                "user": UserSerializer(user, context={"request": request}).data,
            }
        )


class ResendVerificationView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "resend_verification"

    def post(self, request):
        enforce_csrf(request)
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resend_verification_email(serializer.validated_data["email"])
        return Response(
            {"message": "If an unverified account exists for that email, a link has been sent."}
        )


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "login"

    def post(self, request):
        enforce_csrf(request)
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user, access_token, refresh_token = login_user(
                request=request,
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
            )
        except AuthenticationFailed as exc:
            return Response({"detail": str(exc.detail)}, status=status.HTTP_401_UNAUTHORIZED)
        guest_token = request.COOKIES.get(CART_COOKIE_NAME)
        merge_guest_cart_into_user(guest_token, user)
        response = Response({"user": UserSerializer(user, context={"request": request}).data})
        set_auth_cookies(response, access_token, refresh_token)
        if guest_token:
            clear_cart_cookie(response)
        return response


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        enforce_csrf(request)
        logout_user(request.COOKIES.get(settings.AUTH_COOKIE_REFRESH))
        response = Response({"message": "Logged out."})
        clear_auth_cookies(response)
        return response


class RefreshTokenView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        enforce_csrf(request)
        raw_refresh = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        try:
            access_token, refresh_token = refresh_user_session(raw_refresh)
        except AuthenticationFailed as exc:
            response = Response({"detail": str(exc.detail)}, status=status.HTTP_401_UNAUTHORIZED)
            clear_auth_cookies(response)
            return response
        response = Response({"message": "Session refreshed."})
        set_auth_cookies(response, access_token, refresh_token)
        return response


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_scope = "password_reset"

    def post(self, request):
        enforce_csrf(request)
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_password_reset(serializer.validated_data["email"])
        return Response(
            {"message": "If an active account exists for that email, a reset link has been sent."}
        )


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        enforce_csrf(request)
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reset_user_password(
            raw_token=serializer.validated_data["token"],
            new_password=serializer.validated_data["new_password"],
        )
        response = Response({"message": "Password reset successfully. Please sign in."})
        clear_auth_cookies(response)
        return response


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        access_token, refresh_token = change_user_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
        )
        response = Response({"message": "Password updated successfully."})
        set_auth_cookies(response, access_token, refresh_token)
        return response


class GoogleOAuthStartView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, _request):
        if not is_google_oauth_enabled():
            return Response(
                {"detail": "Google sign-in is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        state = secrets.token_urlsafe(32)
        response = redirect(build_google_authorize_url(state))
        response.set_cookie(
            key=settings.OAUTH_STATE_COOKIE,
            value=state,
            max_age=600,
            httponly=True,
            secure=settings.AUTH_COOKIE_SECURE,
            samesite="Lax",
            path="/api/v1/auth/google/",
        )
        return response


class GoogleOAuthCallbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        error_redirect = f"{settings.FRONTEND_URL}/login?oauth=failed"
        if not is_google_oauth_enabled():
            return redirect(error_redirect)

        expected_state = request.COOKIES.get(settings.OAUTH_STATE_COOKIE)
        received_state = request.query_params.get("state")
        code = request.query_params.get("code")

        if not code or not verify_oauth_state(expected_state, received_state):
            response = redirect(error_redirect)
            response.delete_cookie(settings.OAUTH_STATE_COOKIE, path="/api/v1/auth/google/")
            return response

        try:
            profile = exchange_google_code(code)
            user, access_token, refresh_token = authenticate_google_profile(profile)
        except (AuthenticationFailed, PermissionDenied):
            response = redirect(error_redirect)
            response.delete_cookie(settings.OAUTH_STATE_COOKIE, path="/api/v1/auth/google/")
            return response

        guest_token = request.COOKIES.get(CART_COOKIE_NAME)
        merge_guest_cart_into_user(guest_token, user)
        response = redirect(f"{settings.FRONTEND_URL}/account")
        response.delete_cookie(settings.OAUTH_STATE_COOKIE, path="/api/v1/auth/google/")
        set_auth_cookies(response, access_token, refresh_token)
        if guest_token:
            clear_cart_cookie(response)
        return response


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        return Response({"user": UserSerializer(request.user, context={"request": request}).data})

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = update_user_profile(request.user, serializer.validated_data)
        return Response(
            {
                "message": "Profile updated.",
                "user": UserSerializer(user, context={"request": request}).data,
            }
        )


class DeactivateAccountView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DeactivateAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        deactivate_user_account(
            user=request.user,
            password=serializer.validated_data.get("password", ""),
            confirm_text=serializer.validated_data.get("confirm_text", ""),
        )
        response = Response({"message": "Your account has been deactivated."})
        clear_auth_cookies(response)
        return response


class AddressListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        addresses = Address.objects.filter(user=request.user)
        return Response({"addresses": AddressSerializer(addresses, many=True).data})

    def post(self, request):
        serializer = AddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = create_user_address(request.user, serializer.validated_data)
        return Response(
            {"address": AddressSerializer(address).data},
            status=status.HTTP_201_CREATED,
        )


class AddressDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_object(self, request, address_id):
        return get_object_or_404(Address, pk=address_id, user=request.user)

    def get(self, request, address_id):
        address = self.get_object(request, address_id)
        return Response({"address": AddressSerializer(address).data})

    def patch(self, request, address_id):
        address = self.get_object(request, address_id)
        serializer = AddressSerializer(address, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_user_address(request.user, address, serializer.validated_data)
        return Response({"address": AddressSerializer(updated).data})

    def delete(self, request, address_id):
        address = self.get_object(request, address_id)
        delete_user_address(request.user, address)
        return Response(status=status.HTTP_204_NO_CONTENT)


class AddressSetDefaultView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, address_id):
        address = get_object_or_404(Address, pk=address_id, user=request.user)
        updated = set_default_user_address(request.user, address)
        return Response({"address": AddressSerializer(updated).data})
