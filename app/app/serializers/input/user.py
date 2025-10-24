from rest_framework import serializers
from app.models.user import User


def normalize_phone_number(raw: str) -> str:
    """Normalise incoming phone numbers to a 10 digit canonical string."""
    digits = "".join(filter(str.isdigit, raw or ""))
    if len(digits) != 10:
        raise serializers.ValidationError("Phone number must contain exactly 10 digits.")
    return digits


class CreateUserInputSerializer(serializers.Serializer):
    first_name = serializers.CharField(required=True, max_length=30)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=30)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone_number = serializers.CharField(required=True, max_length=15)
    password = serializers.CharField(write_only=True, required=True, min_length=5)
    
    def validate_email(self, value):
        if not value:
            return None
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_phone_number(self, value):
        normalized = normalize_phone_number(value)
        if User.objects.filter(phone_number=normalized).exists():
            raise serializers.ValidationError("A user with this phone number already exists.")
        return normalized


class LoginUserInputSerializer(serializers.Serializer):
    phone_number = serializers.CharField(required=True, max_length=15)
    password = serializers.CharField(write_only=True, required=True, min_length=5)
    first_name = serializers.CharField(required=False, allow_blank=False, max_length=30)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=30)
    email = serializers.EmailField(required=False, allow_blank=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.existing_user = None

    def validate_phone_number(self, value):
        return normalize_phone_number(value)

    def validate_email(self, value):
        return value or None

    def validate(self, attrs):
        phone_number = attrs["phone_number"]
        user = User.objects.filter(phone_number=phone_number).first()
        self.existing_user = user
        email = attrs.get("email")

        if user:
            if not user.check_password(attrs["password"]):
                raise serializers.ValidationError({"password": "Invalid password."})
            if email and email != user.email:
                if User.objects.filter(email=email).exclude(pk=user.pk).exists():
                    raise serializers.ValidationError({"email": "A user with this email already exists."})
        else:
            if not attrs.get("first_name"):
                raise serializers.ValidationError({"first_name": "First name is required for new accounts."})
            if email and User.objects.filter(email=email).exists():
                raise serializers.ValidationError({"email": "A user with this email already exists."})

        return attrs
