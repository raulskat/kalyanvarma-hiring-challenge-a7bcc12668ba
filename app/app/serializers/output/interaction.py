from __future__ import annotations

from rest_framework import serializers

from app.models.interaction import UserInteraction
from app.models.user import User


class InteractionOutputSerializer(serializers.ModelSerializer):
    direction = serializers.SerializerMethodField()
    counterparty_name = serializers.SerializerMethodField()
    counterparty_phone_number = serializers.CharField()

    class Meta:
        model = UserInteraction
        fields = (
            'id',
            'interaction_type',
            'occurred_at',
            'direction',
            'counterparty_name',
            'counterparty_phone_number',
            'metadata',
        )

    def get_direction(self, obj: UserInteraction) -> str:
        request_user: User = self.context['request_user']
        return 'outgoing' if obj.initiator_id == request_user.id else 'incoming'

    def get_counterparty_name(self, obj: UserInteraction) -> str | None:
        request_user: User = self.context['request_user']
        counterpart = obj.receiver if obj.initiator_id == request_user.id else obj.initiator
        if counterpart:
            return counterpart.get_full_name()

        return None


class TopContactSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    interaction_count = serializers.IntegerField()
    counterparty_user_id = serializers.UUIDField(allow_null=True, required=False)
    counterparty_name = serializers.CharField(allow_null=True, required=False)
    last_interaction_at = serializers.DateTimeField(required=False, allow_null=True)


class SpamStatisticSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    total_reports = serializers.IntegerField()
    unique_reporters = serializers.IntegerField()
    first_reported_at = serializers.DateTimeField()
    last_reported_at = serializers.DateTimeField()
