from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from app.models.interaction import InteractionType, UserInteraction
from app.models.user import User
from app.services.interactions import log_interaction


class InteractionAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            phone_number="9993332221",
            password="pass12345",
            first_name="Primary",
        )
        self.other_user = User.objects.create_user(
            phone_number="8887776665",
            password="pass12345",
            first_name="Secondary",
        )
        self.client.force_authenticate(self.user)
        self.log_url = "/api/interactions"
        self.recent_url = "/api/interactions/recent"
        self.top_contacts_url = "/api/interactions/top-contacts"
        self.spam_stats_url = "/api/interactions/spam-stats"

    def test_log_interaction_creates_record(self):
        payload = {
            "interaction_type": InteractionType.CALL,
            "phone_number": "+91 88877 76665",
            "metadata": {"duration_seconds": 45},
        }

        response = self.client.post(self.log_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["counterparty_phone_number"], "8887776665")
        self.assertEqual(response.data["direction"], "outgoing")

        self.assertTrue(
            UserInteraction.objects.filter(
                initiator=self.user, counterparty_phone_number="8887776665"
            ).exists()
        )

    def test_recent_interactions_include_incoming_and_outgoing(self):
        # Outgoing
        log_interaction(
            initiator=self.user,
            interaction_type=InteractionType.MESSAGE,
            receiver=self.other_user,
            metadata={"length": 120},
        )
        # Incoming
        log_interaction(
            initiator=self.other_user,
            interaction_type=InteractionType.MESSAGE,
            receiver=self.user,
        )

        response = self.client.get(self.recent_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        directions = {item["direction"] for item in response.data["results"]}
        self.assertEqual(directions, {"incoming", "outgoing"})

    def test_top_contacts_returns_ranked_counterparties(self):
        for _ in range(3):
            log_interaction(
                initiator=self.user,
                interaction_type=InteractionType.CALL,
                receiver=self.other_user,
            )
        for _ in range(2):
            log_interaction(
                initiator=self.user,
                interaction_type=InteractionType.MESSAGE,
                phone_number="7776665554",
            )

        response = self.client.get(self.top_contacts_url, {"limit": 2})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        self.assertEqual(response.data[0]["phone_number"], "8887776665")
        self.assertEqual(response.data[0]["interaction_count"], 3)

    def test_spam_statistics_respects_time_filters(self):
        now = timezone.now()
        earlier = now - timezone.timedelta(days=5)

        log_interaction(
            initiator=self.user,
            interaction_type=InteractionType.SPAM,
            phone_number="7776665554",
            occurred_at=earlier,
        )
        log_interaction(
            initiator=self.other_user,
            interaction_type=InteractionType.SPAM,
            phone_number="7776665554",
            occurred_at=now,
        )

        response = self.client.get(
            self.spam_stats_url,
            {"from": (now - timezone.timedelta(days=2)).isoformat()},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        stats = response.data[0]
        self.assertEqual(stats["phone_number"], "7776665554")
        self.assertEqual(stats["total_reports"], 1)
        self.assertEqual(stats["unique_reporters"], 1)
