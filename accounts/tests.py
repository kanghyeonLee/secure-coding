from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class SignUpTests(TestCase):
    def test_login_page_uses_polished_auth_layout(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, "auth-shell")
        self.assertContains(response, "seller1")
        self.assertContains(response, "SecurePass123!")

    def test_signup_page_uses_polished_auth_layout(self):
        response = self.client.get(reverse("signup"))

        self.assertContains(response, "auth-shell")
        self.assertContains(response, "안전한 중고거래")
        self.assertContains(response, "password-rule")
        self.assertContains(response, "8자 이상")
        self.assertContains(response, "숫자 포함")
        self.assertContains(response, "비밀번호가 일치")

    def test_user_can_sign_up_and_password_is_hashed(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "buyer",
                "email": "buyer@example.com",
                "password1": "SecurePass123!",
                "password2": "SecurePass123!",
            },
        )

        self.assertRedirects(response, reverse("login"))
        user = get_user_model().objects.get(username="buyer")
        self.assertNotEqual(user.password, "SecurePass123!")
        self.assertTrue(user.check_password("SecurePass123!"))

    def test_duplicate_username_is_rejected(self):
        get_user_model().objects.create_user(username="buyer", password="SecurePass123!")

        response = self.client.post(
            reverse("signup"),
            {
                "username": "buyer",
                "email": "other@example.com",
                "password1": "SecurePass123!",
                "password2": "SecurePass123!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A user with that username already exists.")
        self.assertEqual(get_user_model().objects.filter(username="buyer").count(), 1)

# Create your tests here.
