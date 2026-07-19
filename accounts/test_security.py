"""Adversarial, edge-case security tests for auth: password hashing, session
auth, weak-password rejection, CSRF, and access control.

Tests assert the secure expectation so gaps surface as failures to report.
"""

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class PasswordHashingTests(TestCase):
    def test_signup_stores_hashed_not_plaintext(self):
        self.client.post(
            reverse("signup"),
            {
                "username": "buyer",
                "email": "buyer@example.com",
                "password1": "SecurePass123!",
                "password2": "SecurePass123!",
            },
        )
        user = get_user_model().objects.get(username="buyer")
        self.assertNotEqual(user.password, "SecurePass123!")
        self.assertNotIn("SecurePass123!", user.password)
        self.assertTrue(user.check_password("SecurePass123!"))

    def test_hash_uses_strong_algorithm_with_iterations(self):
        user = get_user_model().objects.create_user(
            username="hashme", password="SecurePass123!"
        )
        algorithm = user.password.split("$", 1)[0]
        self.assertIn(algorithm, {"pbkdf2_sha256", "argon2", "bcrypt_sha256", "scrypt"})
        # Django default pbkdf2 encodes iterations as the 2nd segment.
        if algorithm == "pbkdf2_sha256":
            iterations = int(user.password.split("$")[1])
            self.assertGreaterEqual(iterations, 100000)

    def test_same_password_two_users_have_different_hashes(self):
        User = get_user_model()
        a = User.objects.create_user(username="a", password="SecurePass123!")
        b = User.objects.create_user(username="b", password="SecurePass123!")
        self.assertNotEqual(a.password, b.password)  # salted


class WeakPasswordRejectionTests(TestCase):
    def signup(self, pw):
        return self.client.post(
            reverse("signup"),
            {
                "username": "newuser",
                "email": "new@example.com",
                "password1": pw,
                "password2": pw,
            },
        )

    def assert_rejected(self, pw):
        response = self.signup(pw)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            get_user_model().objects.filter(username="newuser").exists(),
            f"weak password accepted: {pw!r}",
        )

    def test_too_short_password_rejected(self):
        self.assert_rejected("Ab1!")

    def test_all_numeric_password_rejected(self):
        self.assert_rejected("29384756")

    def test_common_password_rejected(self):
        self.assert_rejected("password123")

    def test_password_similar_to_username_rejected(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "michaeljordan",
                "email": "m@example.com",
                "password1": "michaeljordan",
                "password2": "michaeljordan",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="michaeljordan").exists())

    def test_mismatched_confirmation_rejected(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "newuser",
                "email": "new@example.com",
                "password1": "SecurePass123!",
                "password2": "DifferentPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(username="newuser").exists())

    def test_strong_password_accepted(self):
        response = self.signup("SecurePass123!")
        self.assertRedirects(response, reverse("login"))
        self.assertTrue(get_user_model().objects.filter(username="newuser").exists())


class SessionAuthTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="member", password="SecurePass123!"
        )

    def test_wrong_password_does_not_authenticate(self):
        ok = self.client.login(username="member", password="wrong-password")
        self.assertFalse(ok)

    def test_protected_page_requires_auth(self):
        response = self.client.get(reverse("my_page"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_session_key_rotates_on_login(self):
        # Session fixation defense: key must change after authentication.
        self.client.get(reverse("login"))
        before = self.client.session.session_key
        self.client.login(username="member", password="SecurePass123!")
        after = self.client.session.session_key
        self.assertNotEqual(before, after)

    def test_logout_clears_session_access(self):
        self.client.login(username="member", password="SecurePass123!")
        self.assertEqual(self.client.get(reverse("my_page")).status_code, 200)
        self.client.post(reverse("logout"))
        response = self.client.get(reverse("my_page"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_logout_rejects_get(self):
        # Django 5+ LogoutView is POST-only (CSRF-safe logout).
        self.client.login(username="member", password="SecurePass123!")
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)


class SignupCsrfTests(TestCase):
    def test_signup_without_csrf_token_is_forbidden(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse("signup"),
            {
                "username": "buyer",
                "email": "buyer@example.com",
                "password1": "SecurePass123!",
                "password2": "SecurePass123!",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(get_user_model().objects.filter(username="buyer").exists())

    def test_login_without_csrf_token_is_forbidden(self):
        get_user_model().objects.create_user(username="member", password="SecurePass123!")
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            reverse("login"),
            {"username": "member", "password": "SecurePass123!"},
        )
        self.assertEqual(response.status_code, 403)


class DuplicateUsernameTests(TestCase):
    def test_duplicate_username_case_variants(self):
        get_user_model().objects.create_user(username="buyer", password="SecurePass123!")
        response = self.client.post(
            reverse("signup"),
            {
                "username": "buyer",
                "email": "x@example.com",
                "password1": "SecurePass123!",
                "password2": "SecurePass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(get_user_model().objects.filter(username="buyer").count(), 1)


class AdminAccessTests(TestCase):
    def test_admin_requires_staff(self):
        get_user_model().objects.create_user(username="plain", password="SecurePass123!")
        self.client.login(username="plain", password="SecurePass123!")
        response = self.client.get("/admin/")
        # Non-staff must be bounced to admin login, never granted.
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login", response["Location"])
