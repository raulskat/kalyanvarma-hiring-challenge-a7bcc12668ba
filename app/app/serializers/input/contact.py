from rest_framework import serializers

from app.models.contact import Contact
from app.utils.phone import normalize_phone_number


class CreateContactInputSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=True, max_length=30)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=30)
    phone_number = serializers.CharField(required=True, max_length=18)

    def validate_phone_number(self, value):
        try:
            normalized = normalize_phone_number(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

        request = self.context.get('request')
        if request and Contact.objects.filter(created_by=request.user, phone_number=normalized).exists():
            raise serializers.ValidationError("Contact with this phone number already exists.")
        return normalized
