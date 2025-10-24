import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from app.mixins import TimeStampModelMixin
from app.utils.phone import normalize_phone_number


class InteractionType(models.TextChoices):
    CALL = 'call', 'Call'
    MESSAGE = 'message', 'Message'
    SPAM = 'spam', 'Spam Report'


class UserInteraction(TimeStampModelMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    initiator = models.ForeignKey(
        'User',
        on_delete=models.CASCADE,
        related_name='initiated_interactions',
    )
    receiver = models.ForeignKey(
        'User',
        on_delete=models.SET_NULL,
        related_name='received_interactions',
        null=True,
        blank=True,
    )
    counterparty_phone_number = models.CharField(max_length=10, blank=True)
    interaction_type = models.CharField(
        max_length=16,
        choices=InteractionType.choices,
    )
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=('initiator', 'occurred_at')),
            models.Index(fields=('receiver', 'occurred_at')),
            models.Index(fields=('counterparty_phone_number',)),
            models.Index(fields=('interaction_type', 'occurred_at')),
        ]

    def clean(self):
        if not self.receiver and not self.counterparty_phone_number:
            raise ValidationError(
                "Either receiver or counterparty_phone_number must be provided."
            )

    def save(self, *args, **kwargs):
        if self.receiver and not self.counterparty_phone_number:
            self.counterparty_phone_number = self.receiver.phone_number

        if self.counterparty_phone_number:
            self.counterparty_phone_number = normalize_phone_number(
                self.counterparty_phone_number
            )

        self.full_clean()
        super().save(*args, **kwargs)
