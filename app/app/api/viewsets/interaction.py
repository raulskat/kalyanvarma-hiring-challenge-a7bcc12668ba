from __future__ import annotations

from datetime import datetime

from django.db.models import Count, Max, Min, Q
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from app.models.interaction import InteractionType, UserInteraction
from app.models.user import User
from app.serializers.input.interaction import InteractionLogInputSerializer
from app.serializers.output.interaction import (
    InteractionOutputSerializer,
    SpamStatisticSerializer,
    TopContactSerializer,
)
from app.services.interactions import log_interaction


class InteractionPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 50


class LogInteractionView(APIView):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JWTAuthentication,)
    input_serializer_class = InteractionLogInputSerializer
    output_serializer_class = InteractionOutputSerializer

    def post(self, request):
        serializer = self.input_serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        interaction = log_interaction(
            initiator=request.user,
            interaction_type=validated["interaction_type"],
            receiver=validated.get("receiver"),
            phone_number=validated.get("phone_number"),
            occurred_at=validated.get("occurred_at"),
            metadata=validated.get("metadata"),
        )
        output = self.output_serializer_class(
            interaction,
            context={"request_user": request.user},
        )
        return Response(output.data, status=status.HTTP_201_CREATED)


class RecentInteractionsView(APIView):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JWTAuthentication,)
    pagination_class = InteractionPagination
    output_serializer_class = InteractionOutputSerializer

    def get(self, request):
        user = request.user
        interaction_type = request.query_params.get("type")

        queryset = UserInteraction.objects.filter(
            Q(initiator=user) | Q(receiver=user)
        )
        if interaction_type:
            queryset = queryset.filter(interaction_type=interaction_type)

        queryset = queryset.select_related("initiator", "receiver").order_by(
            "-occurred_at"
        )

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = self.output_serializer_class(
            page,
            many=True,
            context={"request_user": user},
        )
        return paginator.get_paginated_response(serializer.data)


class TopContactsView(APIView):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JWTAuthentication,)
    output_serializer_class = TopContactSerializer

    def get(self, request):
        user = request.user
        limit = int(request.query_params.get("limit", 5))

        base_qs = UserInteraction.objects.filter(
            Q(initiator=user) | Q(receiver=user)
        ).exclude(counterparty_phone_number="")

        aggregated = (
            base_qs.values("counterparty_phone_number")
            .annotate(
                interaction_count=Count("id"),
                last_interaction_at=Max("occurred_at"),
            )
            .order_by("-interaction_count", "-last_interaction_at")[:limit]
        )

        response_payload = []
        for row in aggregated:
            phone_number = row["counterparty_phone_number"]
            counterpart_user = User.objects.filter(phone_number=phone_number).first()
            counterpart_name = None
            counterpart_user_id = None
            last_interaction_at = row.get("last_interaction_at")

            if counterpart_user:
                counterpart_name = counterpart_user.get_full_name()
                counterpart_user_id = counterpart_user.id
            else:
                contact = user.created_contacts.filter(
                    phone_number=phone_number
                ).first()
                if contact:
                    counterpart_name = contact.get_full_name()

            response_payload.append(
                {
                    "phone_number": phone_number,
                    "interaction_count": row["interaction_count"],
                    "counterparty_user_id": counterpart_user_id,
                    "counterparty_name": counterpart_name,
                    "last_interaction_at": last_interaction_at,
                }
            )

        serializer = self.output_serializer_class(response_payload, many=True)
        return Response(serializer.data)


class SpamStatisticsView(APIView):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JWTAuthentication,)
    output_serializer_class = SpamStatisticSerializer

    def get(self, request):
        qs = UserInteraction.objects.filter(interaction_type=InteractionType.SPAM)

        phone = request.query_params.get("phone_number")
        if phone:
            qs = qs.filter(counterparty_phone_number=phone)

        date_from = self._parse_datetime_param(request.query_params.get("from"))
        if isinstance(date_from, Response):
            return date_from
        if date_from:
            qs = qs.filter(occurred_at__gte=date_from)

        date_to = self._parse_datetime_param(request.query_params.get("to"))
        if isinstance(date_to, Response):
            return date_to
        if date_to:
            qs = qs.filter(occurred_at__lte=date_to)

        aggregated = (
            qs.values("counterparty_phone_number")
            .annotate(
                total_reports=Count("id"),
                unique_reporters=Count("initiator", distinct=True),
                first_reported_at=Min("occurred_at"),
                last_reported_at=Max("occurred_at"),
            )
            .order_by("-total_reports", "-last_reported_at")
        )

        serializer = self.output_serializer_class(
            [
                {
                    "phone_number": row["counterparty_phone_number"],
                    "total_reports": row["total_reports"],
                    "unique_reporters": row["unique_reporters"],
                    "first_reported_at": row["first_reported_at"],
                    "last_reported_at": row["last_reported_at"],
                }
                for row in aggregated
            ],
            many=True,
        )
        return Response(serializer.data)

    def _parse_datetime_param(self, value: str | None) -> datetime | None | Response:
        if not value:
            return None

        parsed = parse_datetime(value)
        if parsed is None:
            return Response(
                {"error": f"Invalid datetime format for value '{value}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return parsed
