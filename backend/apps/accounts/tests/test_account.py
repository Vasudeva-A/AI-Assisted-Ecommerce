import io
import shutil
import tempfile

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import status

from apps.accounts.models import Address, User

from .test_auth import CsrfTestCase


def make_png_bytes() -> bytes:
    buf = io.BytesIO()
    image = Image.new("RGB", (16, 16), color=(120, 90, 60))
    image.save(buf, format="PNG")
    return buf.getvalue()


class ProfileAddressAndDeactivationTests(CsrfTestCase):
    def setUp(self):
        super().setUp()
        self.temp_media = tempfile.mkdtemp()
        self.media_override = override_settings(MEDIA_ROOT=self.temp_media)
        self.media_override.enable()

        self.user_a = User.objects.create_user(
            email="usera@example.com",
            full_name="User A",
            password="StrongPassword!123",
        )
        self.user_b = User.objects.create_user(
            email="userb@example.com",
            full_name="User B",
            password="StrongPassword!123",
        )

    def tearDown(self):
        self.media_override.disable()
        shutil.rmtree(self.temp_media, ignore_errors=True)

    def login_as(self, user: User, password: str = "StrongPassword!123"):
        resp = self.post_with_csrf(
            reverse("auth-login"),
            {"email": user.email, "password": password},
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        return resp

    def test_profile_update_and_csrf_protection(self):
        self.login_as(self.user_a)
        no_csrf = self.client.patch(
            reverse("account-profile"),
            {"full_name": "Blocked"},
            format="json",
        )
        self.assertEqual(no_csrf.status_code, status.HTTP_403_FORBIDDEN)

        updated = self.patch_with_csrf(
            reverse("account-profile"),
            {"full_name": "User Alpha", "phone": "9876543210"},
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["user"]["full_name"], "User Alpha")
        self.assertEqual(updated.data["user"]["phone"], "9876543210")

    def test_avatar_upload_validation_and_removal(self):
        self.login_as(self.user_a)

        fake_png = SimpleUploadedFile("fake.png", b"not-an-image", content_type="image/png")
        bad_resp = self.patch_with_csrf(
            reverse("account-profile"), {"avatar": fake_png}, "multipart"
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

        bad_ext = SimpleUploadedFile("note.txt", b"hello", content_type="text/plain")
        ext_resp = self.patch_with_csrf(
            reverse("account-profile"), {"avatar": bad_ext}, "multipart"
        )
        self.assertEqual(ext_resp.status_code, status.HTTP_400_BAD_REQUEST)

        valid_png = SimpleUploadedFile("pic.png", make_png_bytes(), content_type="image/png")
        ok_resp = self.patch_with_csrf(
            reverse("account-profile"), {"avatar": valid_png}, "multipart"
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(ok_resp.data["user"]["avatar_url"])

        removed = self.patch_with_csrf(reverse("account-profile"), {"remove_avatar": True})
        self.assertEqual(removed.status_code, status.HTTP_200_OK)
        self.assertIsNone(removed.data["user"]["avatar_url"])

    def test_address_crud_and_cross_user_isolation(self):
        self.login_as(self.user_a)
        addr1 = self.post_with_csrf(
            reverse("account-address-list"),
            {
                "label": "Home",
                "recipient_name": "User A",
                "phone": "9999999999",
                "line1": "10 Main St",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560001",
                "country": "India",
            },
        )
        self.assertEqual(addr1.status_code, status.HTTP_201_CREATED)
        self.assertTrue(addr1.data["address"]["is_default"])
        addr1_id = addr1.data["address"]["id"]

        addr2 = self.post_with_csrf(
            reverse("account-address-list"),
            {
                "label": "Work",
                "recipient_name": "User A",
                "phone": "9999999999",
                "line1": "22 MG Road",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560002",
                "country": "India",
                "is_default": True,
            },
        )
        self.assertEqual(addr2.status_code, status.HTTP_201_CREATED)
        addr2_id = addr2.data["address"]["id"]
        self.assertFalse(Address.objects.get(pk=addr1_id).is_default)
        self.assertTrue(Address.objects.get(pk=addr2_id).is_default)

        # Switch to User B and verify User A's address cannot be read, edited, or deleted.
        self.post_with_csrf(reverse("auth-logout"))
        self.login_as(self.user_b)

        list_b = self.client.get(reverse("account-address-list"))
        self.assertEqual(len(list_b.data["addresses"]), 0)

        detail_url = reverse("account-address-detail", args=[addr1_id])
        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            self.patch_with_csrf(detail_url, {"city": "Hacked"}).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.delete(detail_url, HTTP_X_CSRFTOKEN=self.csrf_token).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.post_with_csrf(reverse("account-address-default", args=[addr1_id])).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(Address.objects.get(pk=addr1_id).city, "Bengaluru")

    def test_account_deactivation_blocks_future_login_and_refresh(self):
        login_resp = self.login_as(self.user_a)
        refresh_token = login_resp.cookies[settings.AUTH_COOKIE_REFRESH].value

        wrong = self.post_with_csrf(reverse("account-deactivate"), {"password": "wrong"})
        self.assertEqual(wrong.status_code, status.HTTP_400_BAD_REQUEST)

        ok = self.post_with_csrf(reverse("account-deactivate"), {"password": "StrongPassword!123"})
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.user_a.refresh_from_db()
        self.assertFalse(self.user_a.is_active)

        self.client.cookies[settings.AUTH_COOKIE_REFRESH] = refresh_token
        self.assertEqual(
            self.post_with_csrf(reverse("auth-refresh")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        login_again = self.post_with_csrf(
            reverse("auth-login"),
            {"email": self.user_a.email, "password": "StrongPassword!123"},
        )
        self.assertEqual(login_again.status_code, status.HTTP_401_UNAUTHORIZED)
