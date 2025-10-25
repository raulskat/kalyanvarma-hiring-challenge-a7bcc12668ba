from rest_framework import serializers

from app.models.scam import ScamRecord
from app.utils.phone import normalize_phone_number


class CreateScamRecordInputSerializer(serializers.Serializer):
    phone_number = serializers.CharField(required=True, max_length=18)
    description = serializers.CharField(required=False, allow_blank=True, max_length=512)

    def validate_phone_number(self, value):
        try:
            normalized = normalize_phone_number(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

        request = self.context.get('request')
        if request and ScamRecord.objects.filter(reported_by=request.user, phone_number=normalized).exists():
            raise serializers.ValidationError("You have already reported this phone number as spam.")
        return normalized
