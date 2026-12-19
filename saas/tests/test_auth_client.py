import io
import json
import unittest
from urllib.error import HTTPError

from saas.auth_client import AuthClient, ApiError, NoRedirect, valid_password

TOKEN = "test.header.signature"


class FakeOpener:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return io.BytesIO(json.dumps(response).encode() if response is not None else b"")


class Tests(unittest.TestCase):
    def client(self, *responses):
        opener = FakeOpener(*responses)
        return AuthClient("https://testproject.supabase.co", "sb_publishable_example", opener), opener

    def test_no_privileged_key(self):
        for key in ("sb_secret_example", "eyJ.fake.jwt", ""):
            with self.subTest(key=key), self.assertRaises(ValueError):
                AuthClient("https://testproject.supabase.co", key)

    def test_bad_origin(self):
        for url in ("http://test.supabase.co", "https://test.supabase.co.evil.net",
                    "https://test.supabase.co@evil.net", "https://test.supabase.co:443",
                    "https://test.supabase.co/extra"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                AuthClient(url, "sb_publishable_example")

    def test_no_redirect(self):
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "https://evil.example"))

    def test_signup_does_not_return_session(self):
        c, o = self.client({"access_token": TOKEN, "refresh_token": "ignored"})
        self.assertIsNone(c.signup("tester@example.com", "long-password"))
        r, _ = o.requests[0]
        self.assertEqual(r.full_url, "https://testproject.supabase.co/auth/v1/signup")
        self.assertNotIn("Authorization", r.headers)
        self.assertEqual(json.loads(r.data)["email"], "tester@example.com")

    def test_signup_rejects_short_and_wrong_email(self):
        c, o = self.client()
        for email, pw in (("a@b.io", "short"), ("invalid", "long-password")):
            with self.assertRaises(ValueError):
                c.signup(email, pw)
        self.assertEqual(o.requests, [])

    def test_login_and_identity_verification(self):
        c, o = self.client({"access_token": TOKEN}, {"id": "id-a", "email_confirmed_at": "2026-01-01"})
        self.assertEqual(c.login("tester@example.com", "password"), TOKEN)
        self.assertEqual(c.user(TOKEN), "id-a")
        req, timeout = o.requests[1]
        self.assertEqual(req.get_header("Authorization"), "Bearer " + TOKEN)
        self.assertEqual(req.get_method(), "GET")
        self.assertEqual(timeout, 15)

    def test_unverified_identity_denied(self):
        c, _ = self.client({"id": "abc", "email_confirmed_at": None})
        with self.assertRaises(ApiError):
            c.user(TOKEN)

    def test_invalid_token_denied_before_network(self):
        c, o = self.client()
        with self.assertRaises(ApiError):
            c.user("bad\nvalue")
        self.assertFalse(o.requests)

    def test_email_confirmation_does_not_return_token(self):
        c, o = self.client({"access_token": TOKEN}, None)
        self.assertIsNone(c.verify_email("t@example.com", "123456"))
        self.assertEqual(json.loads(o.requests[0][0].data)["type"], "email")
        self.assertIn("/logout", o.requests[1][0].full_url)

    def test_recovery_only_uses_ephemeral_token(self):
        c, o = self.client(None, {"access_token": TOKEN}, {"id": "abc"}, None)
        c.send_recovery("t@example.com")
        c.recover("t@example.com", "123456", "new-password-12")
        self.assertEqual(o.requests[0][0].full_url.split("/")[-1], "recover")
        self.assertEqual(json.loads(o.requests[1][0].data)["type"], "recovery")
        self.assertEqual(o.requests[2][0].get_method(), "PUT")
        self.assertEqual(o.requests[2][0].get_header("Authorization"), "Bearer " + TOKEN)
        self.assertIn("/logout", o.requests[3][0].full_url)

    def test_recovery_failure_revokes_session(self):
        err = HTTPError("https://test.supabase.co/auth/v1/user", 400, "sensitive", {}, io.BytesIO(b"secret"))
        c, o = self.client({"access_token": TOKEN}, err, None)
        with self.assertRaises(ApiError) as caught:
            c.recover("t@example.com", "123456", "new-password-12")
        self.assertEqual(caught.exception.status, 400)
        self.assertEqual(caught.exception.phase, "recovery_update")
        self.assertNotIn("sensitive", str(caught.exception))
        self.assertIn("/logout", o.requests[2][0].full_url)

    def test_recovery_verification_error_is_safe_and_distinct(self):
        err = HTTPError("https://test.supabase.co/auth/v1/verify", 403, "private", {},
                        io.BytesIO(json.dumps({"error_code": "otp_expired", "msg": "private"}).encode()))
        c, o = self.client(err)
        with self.assertRaises(ApiError) as caught:
            c.recover("t@example.com", "123456", "new-password-12")
        self.assertEqual(caught.exception.phase, "recovery_verify")
        self.assertEqual(caught.exception.code, "otp_expired")
        self.assertNotIn("private", str(caught.exception))
        self.assertEqual(len(o.requests), 1)

    def test_recovery_password_policy_error_is_safe(self):
        err = HTTPError("https://test.supabase.co/auth/v1/user", 422, "private", {},
                        io.BytesIO(json.dumps({"error_code": "same_password", "msg": "private"}).encode()))
        c, o = self.client({"access_token": TOKEN}, err, None)
        with self.assertRaises(ApiError) as caught:
            c.recover("t@example.com", "123456", "new-password-12")
        self.assertEqual(caught.exception.phase, "recovery_update")
        self.assertEqual(caught.exception.code, "same_password")
        self.assertIn("/logout", o.requests[-1][0].full_url)

    def test_status_fails_closed_on_bad_shape(self):
        c, _ = self.client({"status": "approved", "access_granted": "true"})
        with self.assertRaises(ApiError):
            c.my_account(TOKEN)

    def test_no_unauthenticated_rpc(self):
        c, o = self.client()
        with self.assertRaises(ApiError):
            c.my_account(None)
        self.assertFalse(o.requests)

    def test_enrollment_no_user_or_role_supplied(self):
        c, o = self.client("uuid")
        c.enroll(TOKEN, "  Empresa A  ")
        self.assertEqual(json.loads(o.requests[0][0].data), {"account_name": "Empresa A"})
        self.assertTrue(o.requests[0][0].full_url.endswith("/rpc/ka_enroll"))

    def test_admin_boolean_and_invalid_transition(self):
        c, o = self.client(False, True)
        self.assertFalse(c.is_admin(TOKEN))
        with self.assertRaises(ValueError):
            c.admin_set_status(TOKEN, "uuid", "pending")
        self.assertTrue(c.admin_set_status(TOKEN, "uuid", "blocked"))
        self.assertEqual(len(o.requests), 2)

    def test_provider_errors_safe(self):
        err = HTTPError("https://test.supabase.co", 429, "provider detail", {}, io.BytesIO(b"sensitive data"))
        c, _ = self.client(err)
        with self.assertRaises(ApiError) as caught:
            c.login("tester@example.com", "password")
        self.assertEqual(caught.exception.status, 429)
        self.assertEqual(str(caught.exception), "Supabase request failed")

    def test_password_bounds(self):
        self.assertTrue(valid_password("a" * 12))
        self.assertFalse(valid_password("a" * 11))
        self.assertFalse(valid_password("a" * 129))


if __name__ == "__main__":
    unittest.main()
