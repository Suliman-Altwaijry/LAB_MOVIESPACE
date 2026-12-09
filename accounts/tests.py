from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class AccountTests(TestCase):
    def test_signup_creates_user_and_logs_in(self):
        response = self.client.post(reverse("accounts:signup"), {
            "username": "newfan", "email": "", "password1": "Strong-pass-123", "password2": "Strong-pass-123",
            "next": "/movies/",
        })
        self.assertRedirects(response, "/movies/")
        user = User.objects.get(username="newfan")
        self.assertFalse(user.is_staff)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)
        self.assertContains(self.client.get(reverse("home")), "newfan")

    def test_signup_ignores_unsafe_next(self):
        response = self.client.post(reverse("accounts:signup"), {
            "username": "fan2", "password1": "Strong-pass-123", "password2": "Strong-pass-123",
            "next": "https://evil.example/",
        })
        self.assertRedirects(response, reverse("home"))

    def test_login_and_logout(self):
        User.objects.create_user("sam", password="Strong-pass-123")
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Log in")
        self.assertContains(home, "Sign up")
        response = self.client.post(reverse("accounts:login"), {"username": "sam", "password": "Strong-pass-123"}, follow=True)
        self.assertRedirects(response, reverse("home"))
        self.assertContains(response, "Welcome back, sam!")
        self.assertContains(response, "Log out")

        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        response = self.client.post(reverse("accounts:logout"), follow=True)
        self.assertRedirects(response, reverse("home"))
        self.assertContains(response, "You have been logged out.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_bad_login_shows_error(self):
        response = self.client.post(reverse("accounts:login"), {"username": "x", "password": "y"})
        self.assertContains(response, "Please enter a correct username and password")
