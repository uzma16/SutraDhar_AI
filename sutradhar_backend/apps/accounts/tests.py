from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationTests(APITestCase):
    def test_register_login_refresh_profile(self):
        response = self.client.post(
            "/api/v1/auth/register/",
            {
                "username": "new_analyst",
                "email": "new@example.invalid",
                "password": "StrongPass123",
                "role": "ANALYST",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertIn("access", response.data["tokens"])
        self.assertEqual(response.data["user"]["role"], "ANALYST")

        login = self.client.post(
            "/api/v1/auth/login/",
            {"username": "new_analyst", "password": "StrongPass123"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        access = login.data["access"]
        refresh = login.data["refresh"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        profile = self.client.get("/api/v1/auth/profile/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["user"]["username"], "new_analyst")

        self.client.credentials()
        refreshed = self.client.post(
            "/api/v1/auth/refresh/", {"refresh": refresh}, format="json"
        )
        self.assertEqual(refreshed.status_code, 200)
        self.assertIn("access", refreshed.data)

    def test_cannot_self_register_admin(self):
        response = self.client.post(
            "/api/v1/auth/register/",
            {
                "username": "rogue_admin",
                "password": "StrongPass123",
                "role": "ADMIN",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_unauthenticated_access_rejected(self):
        self.assertEqual(self.client.get("/api/v1/cities/").status_code, 401)