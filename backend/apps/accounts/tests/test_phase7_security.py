from unittest.mock import MagicMock

from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from config.exceptions import json_not_found, safe_exception_handler


class Phase7SecurityTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_security_headers_in_dev(self):
        resp = self.client.get(reverse("health"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(resp["Referrer-Policy"], "strict-origin-when-cross-origin")
        self.assertIn("camera=()", resp["Permissions-Policy"])

    @override_settings(DEBUG=False)
    def test_csp_header_and_safe_errors_when_debug_off(self):
        resp = self.client.get(reverse("health"))
        self.assertIn("Content-Security-Policy", resp)
        self.assertIn("frame-ancestors 'none'", resp["Content-Security-Policy"])

        safe_resp = safe_exception_handler(RuntimeError("secret db password leak"), {})
        self.assertEqual(safe_resp.status_code, 500)
        self.assertNotIn("secret db password leak", str(safe_resp.data))

        not_found = json_not_found(MagicMock())
        self.assertEqual(not_found.status_code, 404)
        self.assertEqual(not_found["Content-Type"], "application/json")
