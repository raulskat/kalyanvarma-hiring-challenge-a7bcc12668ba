from rest_framework import status
from rest_framework.test import APITestCase

from app.models.user import User


class AuthFlowTests(APITestCase):
    def setUp(self):
        self.signup_url = "/api/user/signup"
        self.login_url = "/api/user/login"

    def test_signup_creates_user_and_tokens(self):
        payload = {
            "first_name": "Alice",
            "last_name": "Tester",
            "email": "alice@example.com",
            "phone_number": "9998887776",
            "password": "supersafe",
        }

        response = self.client.post(self.signup_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("access_token", response.data)
        self.assertIn("refresh_token", response.data)

        user = User.objects.get(phone_number="9998887776")
        self.assertTrue(user.check_password("supersafe"))

    def test_login_existing_user(self):
        User.objects.create_user(
            phone_number="9998887775",
            password="existingpass",
            first_name="Existing",
        )

        response = self.client.post(
            self.login_url,
            {"phone_number": "9998887775", "password": "existingpass"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access_token", response.data)
        self.assertIn("refresh_token", response.data)

    def test_login_auto_provisions_new_user(self):
        response = self.client.post(
            self.login_url,
            {
                "phone_number": "9998887774",
                "password": "autocreate",
                "first_name": "Auto",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(phone_number="9998887774").exists())
