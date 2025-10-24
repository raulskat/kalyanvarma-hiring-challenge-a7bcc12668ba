from __future__ import annotations

from typing import Any, Optional

from django.utils import timezone

from app.models.interaction import InteractionType, UserInteraction
from app.models.user import User
from app.utils.phone import normalize_phone_number


def log_interaction(
    *,
    initiator: User,
    interaction_type: str,
    receiver: Optional[User] = None,
    phone_number: Optional[str] = None,
    occurred_at=None,
    metadata: Optional[dict[str, Any]] = None,
) -> UserInteraction:
    """
    Persist a new UserInteraction record with phone number normalisation
    and a predictable set of defaults.
    """
    if interaction_type not in InteractionType.values:
        raise ValueError(f"Unsupported interaction type: {interaction_type}")

    normalized_phone = None
    if phone_number:
        normalized_phone = normalize_phone_number(phone_number)
    elif receiver:
        normalized_phone = receiver.phone_number

    occurred_at = occurred_at or timezone.now()

    interaction = UserInteraction.objects.create(
        initiator=initiator,
        receiver=receiver,
        counterparty_phone_number=normalized_phone or "",
        interaction_type=interaction_type,
        occurred_at=occurred_at,
        metadata=metadata or {},
    )
    return interaction
