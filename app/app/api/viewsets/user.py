from rest_framework.response import Response
from app.serializers import input, output
from app.models.user import User
from rest_framework.views import APIView
from rest_framework import status
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.db import transaction
from django.utils import timezone


class CreateUser(APIView):
    permission_classes = (AllowAny,)
    input_serializer_class = input.CreateUserInputSerializer
    output_serializer_class = output.UserOutputSerializer

    def post(self, request, *args, **kwargs):
        input_serializer = self.input_serializer_class(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        payload = input_serializer.validated_data.copy()
        password = payload.pop('password')
        payload['last_name'] = payload.get('last_name') or ''
        payload['email'] = payload.get('email')

        with transaction.atomic():
            user = User.objects.create_user(
                password=password,
                **payload
            )
            refresh = RefreshToken.for_user(user)
            access_token = str(refresh.access_token)
            refresh_token = str(refresh)
            
            output_serializer = self.output_serializer_class(user)
            return Response(
                {
                    'user': output_serializer.data,
                    'access_token': access_token,
                    'refresh_token': refresh_token
                }, 
                status=status.HTTP_201_CREATED
            )
        

class LoginUser(APIView):
    permission_classes = (AllowAny,)
    input_serializer_class = input.LoginUserInputSerializer
    output_serializer_class = output.UserOutputSerializer

    def post(self, request, *args, **kwargs):
        input_serializer = self.input_serializer_class(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            validated_data = input_serializer.validated_data
            user = input_serializer.existing_user
            created = False

            if not user:
                # Auto-provision an account on first login with a new phone number.
                created = True
                user = User.objects.create_user(
                    phone_number=validated_data['phone_number'],
                    password=validated_data['password'],
                    first_name=validated_data['first_name'],
                    last_name=validated_data.get('last_name') or '',
                    email=validated_data.get('email'),
                )
            elif validated_data.get('email') and validated_data.get('email') != user.email:
                user.email = validated_data['email']
                user.save(update_fields=['email'])

            refresh = RefreshToken.for_user(user)
            access_token = str(refresh.access_token)
            refresh_token = str(refresh)
            user.last_login = timezone.now()
            user.save(update_fields=['last_login'])
            
            output_serializer = self.output_serializer_class(user)
            return Response(
                {
                    'user': output_serializer.data,
                    'access_token': access_token,
                    'refresh_token': refresh_token
                }, 
                status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
            )
