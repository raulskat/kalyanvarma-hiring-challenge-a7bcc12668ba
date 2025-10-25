from __future__ import annotations

from django.utils import timezone
from rest_framework import serializers

from app.models.interaction import InteractionType
from app.models.user import User
from app.utils.phone import normalize_phone_number


class InteractionLogInputSerializer(serializers.Serializer):
    interaction_type = serializers.ChoiceField(choices=InteractionType.choices)
    receiver_user_id = serializers.UUIDField(required=False)
    phone_number = serializers.CharField(required=False, allow_blank=True, max_length=18)
    occurred_at = serializers.DateTimeField(required=False)
    metadata = serializers.DictField(required=False)

    def validate(self, attrs):
        receiver_id = attrs.get("receiver_user_id")
        phone = attrs.get("phone_number")

        if not receiver_id and not phone:
            raise serializers.ValidationError(
                "Provide either receiver_user_id or phone_number."
            )

        receiver = None
        if receiver_id:
            try:
                receiver = User.objects.get(id=receiver_id)
            except User.DoesNotExist as exc:
                raise serializers.ValidationError(
                    {"receiver_user_id": "Receiver user not found."}
                ) from exc

        normalized_phone = None
        if phone:
            try:
                normalized_phone = normalize_phone_number(phone)
            except ValueError as exc:
                raise serializers.ValidationError({"phone_number": str(exc)})
        elif receiver:
            normalized_phone = receiver.phone_number

        attrs["receiver"] = receiver
        attrs["phone_number"] = normalized_phone
        attrs["occurred_at"] = attrs.get("occurred_at") or timezone.now()
        attrs["metadata"] = attrs.get("metadata") or {}
        attrs.pop("receiver_user_id", None)

        return attrs
