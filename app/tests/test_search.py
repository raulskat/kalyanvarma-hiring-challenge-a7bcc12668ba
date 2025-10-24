from rest_framework import status
from rest_framework.test import APITestCase, APIClient

from app.models.contact import Contact
from app.models.user import User


class SearchViewTests(APITestCase):
    def setUp(self):
        self.search_url = "/api/search"
        self.detail_url = "/api/search/detail/{id}"
        self.request_user = User.objects.create_user(
            phone_number="9998887776",
            password="secret",
            first_name="Requester",
        )
        self.client.force_authenticate(user=self.request_user)
        self.target_user = User.objects.create_user(
            phone_number="8887776665",
            password="hunter2",
            first_name="Alice",
            last_name="Smith",
            email="alice@example.com",
        )
        Contact.objects.create(
            first_name="Bob",
            last_name="Jones",
            phone_number="7776665554",
            created_by=self.request_user,
            updated_by=self.request_user,
        )

    def test_requires_authentication(self):
        unauthenticated_client = APIClient()
        response = unauthenticated_client.get(self.search_url, {"q": "Alice"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_phone_search_returns_registered_user(self):
        response = self.client.get(self.search_url, {"q": "+91 8887776665"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        result = response.data["results"][0]
        self.assertTrue(result["is_registered"])
        self.assertEqual(result["phone_number"], "8887776665")
        self.assertEqual(result["entity_type"], "user")
        self.assertEqual(result["match_score"], 100)

    def test_name_search_ranks_prefix_matches_first(self):
        response = self.client.get(self.search_url, {"q": "Alice"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(response.data["count"], 1)
        result = response.data["results"][0]
        self.assertEqual(result["name"], "Alice Smith")
        self.assertEqual(result["match_score"], 80)

    def test_empty_query_returns_error(self):
        response = self.client.get(self.search_url, {"q": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_detail_hides_email_when_user_not_in_contacts(self):
        response = self.client.get(self.detail_url.format(id=self.target_user.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["email"])

    def test_detail_shows_email_when_user_is_in_contacts(self):
        Contact.objects.create(
            first_name=self.target_user.first_name,
            last_name=self.target_user.last_name,
            phone_number=self.target_user.phone_number,
            created_by=self.request_user,
            updated_by=self.request_user,
        )
        response = self.client.get(self.detail_url.format(id=self.target_user.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "alice@example.com")

    def test_contact_detail_returns_contact_payload(self):
        contact = Contact.objects.create(
            first_name="Charlie",
            last_name="Day",
            phone_number="6665554443",
            created_by=self.request_user,
            updated_by=self.request_user,
        )

        response = self.client.get(self.detail_url.format(id=contact.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["phone_number"], "6665554443")
