from rest_framework import status
from rest_framework.test import APITestCase

from app.models.contact import Contact
from app.models.interaction import InteractionType, UserInteraction
from app.models.user import User


class ContactAndSpamAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone_number="9994443332",
            password="complexpass",
            first_name="Owner",
        )
        self.client.force_authenticate(self.user)
        self.contact_url = "/api/contact"
        self.spam_url = "/api/spam"

    def test_contact_creation_normalizes_phone_number(self):
        payload = {
            "first_name": "Alice",
            "last_name": "Walker",
            "phone_number": "+91 888-777-6665",
        }
        response = self.client.post(self.contact_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        contact = Contact.objects.get(created_by=self.user)
        self.assertEqual(contact.phone_number, "8887776665")

    def test_duplicate_contact_rejected(self):
        payload = {
            "first_name": "Bob",
            "last_name": "Jones",
            "phone_number": "7776665554",
        }
        self.client.post(self.contact_url, payload, format="json")

        response = self.client.post(self.contact_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone_number", response.data)

    def test_duplicate_spam_report_rejected(self):
        payload = {"phone_number": "7776665554", "description": "Spam caller"}
        response_first = self.client.post(self.spam_url, payload, format="json")
        self.assertEqual(response_first.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            UserInteraction.objects.filter(
                initiator=self.user,
                counterparty_phone_number="7776665554",
                interaction_type=InteractionType.SPAM,
            ).exists()
        )

        response_second = self.client.post(self.spam_url, payload, format="json")
        self.assertEqual(response_second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("phone_number", response_second.data)
