from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from app.models.interaction import InteractionType
from app.models.scam import ScamRecord
from app.serializers import input, output
from app.services.interactions import log_interaction

class CreateScamRecord(APIView):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JWTAuthentication,)

    input_serializer_class = input.CreateScamRecordInputSerializer
    output_serializer_class = output.ScamRecordOutputSerializer

    def post(self, request):
        input_serializer = self.input_serializer_class(data=request.data, context={'request': request})
        input_serializer.is_valid(raise_exception=True)
        user = request.user
        with transaction.atomic():
            try:
                scam = ScamRecord.objects.create(
                    reported_by=user,
                    created_by=user,
                    updated_by=user,
                    **input_serializer.validated_data
                )
            except IntegrityError:
                return Response(
                    {'phone_number': ['You have already reported this phone number as spam.']},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        log_interaction(
            initiator=user,
            interaction_type=InteractionType.SPAM,
            phone_number=scam.phone_number,
            metadata={'scam_record_id': str(scam.id)},
        )

        scam = ScamRecord.objects.select_related('reported_by').get(pk=scam.pk)
        scam.spammed_by_count = ScamRecord.objects.filter(phone_number=scam.phone_number).count()
        output_serializer = self.output_serializer_class(scam)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)
