import os
import re
import subprocess
import sys
from datetime import timedelta
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import EmailToken, User


def extract_token_from_email(body: str) -> str:
    match = re.search(r"token=([A-Za-z0-9\-_]+)", body)
    assert match is not None, f"Token not found in email body: {body}"
    return match.group(1)


class CsrfTestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        csrf_response = self.client.get(reverse("auth-csrf"))
        self.csrf_token = csrf_response.data["csrfToken"]

    def post_with_csrf(self, url, data=None):
        return self.client.post(
            url,
            data or {},
            format="json",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )

    def patch_with_csrf(self, url, data=None, fmt="json"):
        return self.client.patch(
            url,
            data or {},
            format=fmt,
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )


class AuthFlowTests(CsrfTestCase):
    def test_health_endpoint(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["database"], "connected")

    def test_register_requires_csrf_token(self):
        response = self.client.post(
            reverse("auth-register"),
            {
                "email": "nocsrf@example.com",
                "full_name": "No Csrf",
                "password": "StrongPassword!123",
                "password_confirm": "StrongPassword!123",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_register_sets_httponly_cookies_and_sends_verification_email(self):
        response = self.post_with_csrf(
            reverse("auth-register"),
            {
                "email": "Alice@Example.com",
                "full_name": "Alice Shopper",
                "password": "StrongPassword!123",
                "password_confirm": "StrongPassword!123",
            },
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["user"]["email"], "alice@example.com")
        self.assertFalse(response.data["user"]["is_email_verified"])
        self.assertTrue(response.cookies[settings.AUTH_COOKIE_ACCESS]["httponly"])
        self.assertTrue(response.cookies[settings.AUTH_COOKIE_REFRESH]["httponly"])
        self.assertEqual(len(mail.outbox), 1)
        token = extract_token_from_email(mail.outbox[0].body)
        self.assertTrue(len(token) > 20)

    def test_register_validation_failures(self):
        User.objects.create_user(
            email="taken@example.com",
            full_name="Taken",
            password="StrongPassword!123",
        )
        dup = self.post_with_csrf(
            reverse("auth-register"),
            {
                "email": "taken@example.com",
                "full_name": "Dup",
                "password": "StrongPassword!123",
                "password_confirm": "StrongPassword!123",
            },
        )
        self.assertEqual(dup.status_code, status.HTTP_400_BAD_REQUEST)

        mismatch = self.post_with_csrf(
            reverse("auth-register"),
            {
                "email": "new@example.com",
                "full_name": "New",
                "password": "StrongPassword!123",
                "password_confirm": "DifferentPassword!123",
            },
        )
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)

        weak = self.post_with_csrf(
            reverse("auth-register"),
            {
                "email": "weak@example.com",
                "full_name": "Weak",
                "password": "password",
                "password_confirm": "password",
            },
        )
        self.assertEqual(weak.status_code, status.HTTP_400_BAD_REQUEST)

    def test_verify_email_success_and_reject_reuse_and_expiry(self):
        self.post_with_csrf(
            reverse("auth-register"),
            {
                "email": "verify@example.com",
                "full_name": "Verify User",
                "password": "StrongPassword!123",
                "password_confirm": "StrongPassword!123",
            },
        )
        raw_token = extract_token_from_email(mail.outbox[0].body)

        ok = self.post_with_csrf(reverse("auth-verify-email"), {"token": raw_token})
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertTrue(User.objects.get(email="verify@example.com").is_email_verified)

        reused = self.post_with_csrf(reverse("auth-verify-email"), {"token": raw_token})
        self.assertEqual(reused.status_code, status.HTTP_400_BAD_REQUEST)

        # Resend invalidates previous token and expired token fails.
        user2 = User.objects.create_user(
            email="exp@example.com",
            full_name="Expired User",
            password="StrongPassword!123",
        )
        mail.outbox.clear()
        self.post_with_csrf(reverse("auth-resend"), {"email": user2.email})
        first_token = extract_token_from_email(mail.outbox[0].body)
        self.post_with_csrf(reverse("auth-resend"), {"email": user2.email})
        second_token = extract_token_from_email(mail.outbox[1].body)

        superseded = self.post_with_csrf(reverse("auth-verify-email"), {"token": first_token})
        self.assertEqual(superseded.status_code, status.HTTP_400_BAD_REQUEST)

        EmailToken.objects.filter(user=user2, used_at__isnull=True).update(
            expires_at=timezone.now() - timedelta(minutes=1)
        )
        expired = self.post_with_csrf(reverse("auth-verify-email"), {"token": second_token})
        self.assertEqual(expired.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_success_failure_and_csrf(self):
        User.objects.create_user(
            email="bob@example.com",
            full_name="Bob",
            password="StrongPassword!123",
        )
        no_csrf = self.client.post(
            reverse("auth-login"),
            {"email": "bob@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        self.assertEqual(no_csrf.status_code, status.HTTP_403_FORBIDDEN)

        bad_pw = self.post_with_csrf(
            reverse("auth-login"),
            {"email": "bob@example.com", "password": "WrongPassword!"},
        )
        self.assertEqual(bad_pw.status_code, status.HTTP_401_UNAUTHORIZED)

        good = self.post_with_csrf(
            reverse("auth-login"),
            {"email": "bob@example.com", "password": "StrongPassword!123"},
        )
        self.assertEqual(good.status_code, status.HTTP_200_OK)
        self.assertIn(settings.AUTH_COOKIE_ACCESS, good.cookies)
        self.assertIn(settings.AUTH_COOKIE_REFRESH, good.cookies)

    def test_login_rate_limiting(self):
        for _ in range(10):
            resp = self.post_with_csrf(
                reverse("auth-login"),
                {"email": "missing@example.com", "password": "WrongPassword!"},
            )
            self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)
        limited = self.post_with_csrf(
            reverse("auth-login"),
            {"email": "missing@example.com", "password": "WrongPassword!"},
        )
        self.assertEqual(limited.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_refresh_rotation_and_reuse_rejection_and_logout(self):
        user = User.objects.create_user(
            email="rot@example.com",
            full_name="Rot User",
            password="StrongPassword!123",
        )
        login_resp = self.post_with_csrf(
            reverse("auth-login"),
            {"email": user.email, "password": "StrongPassword!123"},
        )
        old_refresh = login_resp.cookies[settings.AUTH_COOKIE_REFRESH].value

        rotate_resp = self.post_with_csrf(reverse("auth-refresh"))
        self.assertEqual(rotate_resp.status_code, status.HTTP_200_OK)
        new_refresh = rotate_resp.cookies[settings.AUTH_COOKIE_REFRESH].value
        self.assertNotEqual(old_refresh, new_refresh)

        # Reusing the rotated refresh token must fail.
        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = old_refresh
        reuse_resp = self.post_with_csrf(reverse("auth-refresh"))
        self.assertEqual(reuse_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Expired refresh token must fail.
        expired_refresh = RefreshToken.for_user(user)
        expired_refresh["exp"] = int((timezone.now() - timedelta(days=1)).timestamp())
        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = str(expired_refresh)
        expired_resp = self.post_with_csrf(reverse("auth-refresh"))
        self.assertEqual(expired_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Valid refresh is blacklisted on logout.
        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = new_refresh
        logout_resp = self.post_with_csrf(reverse("auth-logout"))
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)
        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = new_refresh
        after_logout = self.post_with_csrf(reverse("auth-refresh"))
        self.assertEqual(after_logout.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_forgot_reset_and_change_password(self):
        user = User.objects.create_user(
            email="pw@example.com",
            full_name="Password User",
            password="OldPassword!123",
        )
        login_resp = self.post_with_csrf(
            reverse("auth-login"),
            {"email": user.email, "password": "OldPassword!123"},
        )
        old_refresh = login_resp.cookies[settings.AUTH_COOKIE_REFRESH].value

        # Unknown email returns same 200 message without leaking existence.
        unknown = self.post_with_csrf(
            reverse("auth-password-forgot"), {"email": "nobody@example.com"}
        )
        self.assertEqual(unknown.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

        forgot = self.post_with_csrf(reverse("auth-password-forgot"), {"email": user.email})
        self.assertEqual(forgot.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)
        reset_token = extract_token_from_email(mail.outbox[0].body)

        reset_ok = self.post_with_csrf(
            reverse("auth-password-reset"),
            {
                "token": reset_token,
                "new_password": "NewPassword!456",
                "new_password_confirm": "NewPassword!456",
            },
        )
        self.assertEqual(reset_ok.status_code, status.HTTP_200_OK)

        # Reused reset token fails.
        reset_reuse = self.post_with_csrf(
            reverse("auth-password-reset"),
            {
                "token": reset_token,
                "new_password": "ThirdPassword!789",
                "new_password_confirm": "ThirdPassword!789",
            },
        )
        self.assertEqual(reset_reuse.status_code, status.HTTP_400_BAD_REQUEST)

        # Old refresh token was blacklisted during reset.
        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = old_refresh
        self.assertEqual(
            self.post_with_csrf(reverse("auth-refresh")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Log in with new password and change password.
        self.post_with_csrf(
            reverse("auth-login"),
            {"email": user.email, "password": "NewPassword!456"},
        )
        wrong_current = self.post_with_csrf(
            reverse("auth-password-change"),
            {
                "current_password": "OldPassword!123",
                "new_password": "FinalPassword!999",
                "new_password_confirm": "FinalPassword!999",
            },
        )
        self.assertEqual(wrong_current.status_code, status.HTTP_400_BAD_REQUEST)

        changed = self.post_with_csrf(
            reverse("auth-password-change"),
            {
                "current_password": "NewPassword!456",
                "new_password": "FinalPassword!999",
                "new_password_confirm": "FinalPassword!999",
            },
        )
        self.assertEqual(changed.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertTrue(user.check_password("FinalPassword!999"))


class GoogleOAuthTests(APITestCase):
    @override_settings(GOOGLE_CLIENT_ID="", GOOGLE_CLIENT_SECRET="")
    def test_google_disabled_when_env_empty(self):
        cfg = self.client.get(reverse("auth-config"))
        self.assertEqual(cfg.status_code, status.HTTP_200_OK)
        self.assertFalse(cfg.data["googleOAuthEnabled"])

        start = self.client.get(reverse("auth-google-start"))
        self.assertEqual(start.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)

    @override_settings(GOOGLE_CLIENT_ID="cid", GOOGLE_CLIENT_SECRET="csecret")
    def test_google_oauth_state_mismatch_rejected(self):
        cfg = self.client.get(reverse("auth-config"))
        self.assertTrue(cfg.data["googleOAuthEnabled"])

        start = self.client.get(reverse("auth-google-start"))
        self.assertEqual(start.status_code, status.HTTP_302_FOUND)
        self.assertIn("accounts.google.com", start["Location"])
        self.assertIn(settings.OAUTH_STATE_COOKIE, start.cookies)

        bad_cb = self.client.get(reverse("auth-google-callback"), {"code": "abc", "state": "wrong"})
        self.assertEqual(bad_cb.status_code, status.HTTP_302_FOUND)
        self.assertIn("oauth=failed", bad_cb["Location"])

    @override_settings(GOOGLE_CLIENT_ID="cid", GOOGLE_CLIENT_SECRET="csecret")
    @patch("apps.accounts.services.requests.get")
    @patch("apps.accounts.services.requests.post")
    def test_google_oauth_callback_creates_verified_user(self, mock_post, mock_get):
        token_resp = MagicMock(status_code=200)
        token_resp.json.return_value = {"access_token": "google-access"}
        mock_post.return_value = token_resp

        userinfo_resp = MagicMock(status_code=200)
        userinfo_resp.json.return_value = {
            "sub": "google-sub-123",
            "email": "guser@example.com",
            "email_verified": True,
            "name": "Google Shopper",
        }
        mock_get.return_value = userinfo_resp

        start = self.client.get(reverse("auth-google-start"))
        state = start.cookies[settings.OAUTH_STATE_COOKIE].value
        callback = self.client.get(
            reverse("auth-google-callback"),
            {"code": "valid-code", "state": state},
        )
        self.assertEqual(callback.status_code, status.HTTP_302_FOUND)
        self.assertTrue(callback["Location"].endswith("/account"))
        self.assertIn(settings.AUTH_COOKIE_ACCESS, callback.cookies)

        user = User.objects.get(email="guser@example.com")
        self.assertTrue(user.is_email_verified)
        self.assertEqual(user.google_sub, "google-sub-123")
        self.assertFalse(user.has_usable_password())

    @override_settings(
        FRONTEND_URL="http://localhost:5173",
        GOOGLE_CLIENT_ID="cid",
        GOOGLE_CLIENT_SECRET="csecret",
        GOOGLE_REDIRECT_URI="http://localhost:5173/api/v1/auth/google/callback/",
    )
    def test_google_redirect_uri_and_email_links_use_frontend_url(self):
        cfg = self.client.get(reverse("auth-config"))
        self.assertEqual(
            cfg.data["googleOAuthStartUrl"],
            "http://localhost:5173/api/v1/auth/google/",
        )

        start = self.client.get(reverse("auth-google-start"))
        redirect_uri = parse_qs(urlparse(start["Location"]).query)["redirect_uri"][0]
        self.assertEqual(
            redirect_uri,
            f"{settings.FRONTEND_URL}/api/v1/auth/google/callback/",
        )

        csrf = self.client.get(reverse("auth-csrf")).data["csrfToken"]
        user = User.objects.create_user(
            email="links@example.com",
            full_name="Links User",
            password="StrongPassword!123",
        )
        mail.outbox.clear()
        self.client.post(
            reverse("auth-resend"),
            {"email": user.email},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.client.post(
            reverse("auth-password-forgot"),
            {"email": user.email},
            format="json",
            HTTP_X_CSRFTOKEN=csrf,
        )
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn(f"{settings.FRONTEND_URL}/verify-email?token=", mail.outbox[0].body)
        self.assertIn(f"{settings.FRONTEND_URL}/reset-password?token=", mail.outbox[1].body)

    def test_prod_settings_disable_console_email_backend(self):
        env = os.environ.copy()
        env["SECRET_KEY"] = "test-prod-secret-key"
        env["EMAIL_BACKEND"] = "django.core.mail.backends.console.EmailBackend"
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from config.settings import prod; print(prod.DEBUG, prod.EMAIL_BACKEND)",
            ],
            cwd=str(settings.BASE_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        output = result.stdout.strip()
        self.assertEqual(output, "False django.core.mail.backends.smtp.EmailBackend")
