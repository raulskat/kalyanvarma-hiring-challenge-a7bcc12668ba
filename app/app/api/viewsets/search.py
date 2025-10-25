from __future__ import annotations

from collections import OrderedDict

from django.db import connection, OperationalError, ProgrammingError
from django.db.models import Q, Count
from django.db.models.functions import Greatest
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

try:
    from django.contrib.postgres.search import TrigramSimilarity  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    TrigramSimilarity = None

from app.models.contact import Contact
from app.models.scam import ScamRecord
from app.models.user import User
from app.serializers import output
from app.utils.phone import normalize_phone_number, is_probable_phone_query

PHONE_QUERY = "phone"
NAME_QUERY = "name"


def get_query_type(query: str) -> str:
    return PHONE_QUERY if is_probable_phone_query(query) else NAME_QUERY


class SearchPagination(LimitOffsetPagination):
    default_limit = 10
    max_limit = 50


class SearchView(APIView):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JWTAuthentication,)
    output_serializer_class = output.SearchOutputSerializer
    pagination_class = SearchPagination

    PHONE_EXACT_SCORE = 100
    NAME_PREFIX_SCORE = 80
    NAME_CONTAINS_SCORE = 60
    NAME_FUZZY_THRESHOLD = 0.30
    NAME_FUZZY_MIN_SCORE = 50
    NAME_FUZZY_LIMIT = 30

    def get(self, request):
        query = (request.query_params.get('q') or '').strip()
        if not query:
            return Response({'error': 'Search query is required.'}, status=status.HTTP_400_BAD_REQUEST)

        search_type = get_query_type(query)

        try:
            if search_type == PHONE_QUERY:
                results = self._search_by_phone(query)
            else:
                results = self._search_by_name(query)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(results, request, view=self)
        serializer = self.output_serializer_class(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def _search_by_phone(self, query: str) -> list[dict]:
        normalized = normalize_phone_number(query)
        results_map: dict[str, dict] = OrderedDict()

        for user in User.objects.filter(phone_number=normalized):
            self._register_result(
                results_map,
                self._build_user_result(user, match_score=self.PHONE_EXACT_SCORE),
            )

        for contact in Contact.objects.filter(phone_number=normalized):
            self._register_result(
                results_map,
                self._build_contact_result(contact, match_score=self.PHONE_EXACT_SCORE - 10),
            )

        return self._finalize_results(results_map)

    def _search_by_name(self, query: str) -> list[dict]:
        results_map: dict[str, dict] = OrderedDict()
        matched_user_ids: set = set()
        matched_contact_ids: set = set()

        user_starts = list(
            User.objects.filter(
                Q(first_name__istartswith=query) | Q(last_name__istartswith=query)
            ).only('id', 'first_name', 'last_name', 'phone_number')
        )
        for user in user_starts:
            matched_user_ids.add(user.pk)
            self._register_result(
                results_map,
                self._build_user_result(user, match_score=self.NAME_PREFIX_SCORE),
            )

        user_contains = list(
            User.objects.filter(
                Q(first_name__icontains=query) | Q(last_name__icontains=query)
            )
            .exclude(pk__in=matched_user_ids)
            .only('id', 'first_name', 'last_name', 'phone_number')
        )
        for user in user_contains:
            matched_user_ids.add(user.pk)
            self._register_result(
                results_map,
                self._build_user_result(user, match_score=self.NAME_CONTAINS_SCORE),
            )

        contact_starts = list(
            Contact.objects.filter(
                Q(first_name__istartswith=query) | Q(last_name__istartswith=query)
            ).only('id', 'first_name', 'last_name', 'phone_number')
        )
        for contact in contact_starts:
            matched_contact_ids.add(contact.pk)
            self._register_result(
                results_map,
                self._build_contact_result(contact, match_score=self.NAME_PREFIX_SCORE - 5),
            )

        contact_contains = list(
            Contact.objects.filter(
                Q(first_name__icontains=query) | Q(last_name__icontains=query)
            )
            .exclude(pk__in=matched_contact_ids)
            .only('id', 'first_name', 'last_name', 'phone_number')
        )
        for contact in contact_contains:
            matched_contact_ids.add(contact.pk)
            self._register_result(
                results_map,
                self._build_contact_result(contact, match_score=self.NAME_CONTAINS_SCORE - 5),
            )

        self._apply_fuzzy_name_search(
            query,
            results_map,
            matched_user_ids,
            matched_contact_ids,
        )

        return self._finalize_results(results_map)

    def _apply_fuzzy_name_search(
        self,
        query: str,
        results_map: dict[str, dict],
        matched_user_ids: set,
        matched_contact_ids: set,
    ) -> None:
        if not self._fuzzy_search_supported():
            return

        try:
            user_candidates = list(
                User.objects.annotate(
                    similarity=Greatest(
                        TrigramSimilarity('first_name', query),
                        TrigramSimilarity('last_name', query),
                    )
                )
                .filter(similarity__gte=self.NAME_FUZZY_THRESHOLD)
                .exclude(pk__in=matched_user_ids)
                .order_by('-similarity')
                .only('id', 'first_name', 'last_name', 'phone_number')[: self.NAME_FUZZY_LIMIT]
            )
        except (OperationalError, ProgrammingError):
            return

        for user in user_candidates:
            similarity_score = getattr(user, 'similarity', 0.0) or 0.0
            match_score = max(
                self.NAME_FUZZY_MIN_SCORE,
                int(round(similarity_score * 100)),
            )
            matched_user_ids.add(user.pk)
            self._register_result(
                results_map,
                self._build_user_result(user, match_score=match_score),
            )

        try:
            contact_candidates = list(
                Contact.objects.annotate(
                    similarity=Greatest(
                        TrigramSimilarity('first_name', query),
                        TrigramSimilarity('last_name', query),
                    )
                )
                .filter(similarity__gte=self.NAME_FUZZY_THRESHOLD)
                .exclude(pk__in=matched_contact_ids)
                .order_by('-similarity')
                .only('id', 'first_name', 'last_name', 'phone_number')[: self.NAME_FUZZY_LIMIT]
            )
        except (OperationalError, ProgrammingError):
            return

        for contact in contact_candidates:
            similarity_score = getattr(contact, 'similarity', 0.0) or 0.0
            match_score = max(
                self.NAME_FUZZY_MIN_SCORE - 5,
                int(round(similarity_score * 100)),
            )
            matched_contact_ids.add(contact.pk)
            self._register_result(
                results_map,
                self._build_contact_result(contact, match_score=match_score),
            )

    def _fuzzy_search_supported(self) -> bool:
        return connection.vendor == 'postgresql' and TrigramSimilarity is not None

    def _build_user_result(self, user: User, match_score: int) -> dict:
        return {
            'id': user.id,
            'entity_type': 'user',
            'name': user.get_full_name(),
            'phone_number': user.phone_number,
            'is_registered': True,
            'match_score': match_score,
        }

    def _build_contact_result(self, contact: Contact, match_score: int) -> dict:
        return {
            'id': contact.id,
            'entity_type': 'contact',
            'name': contact.get_full_name(),
            'phone_number': contact.phone_number,
            'is_registered': False,
            'match_score': match_score,
        }

    def _register_result(self, results_map: dict[str, dict], data: dict) -> None:
        existing = results_map.get(data['phone_number'])
        if not existing:
            results_map[data['phone_number']] = data
            return

        if data['is_registered'] and not existing['is_registered']:
            results_map[data['phone_number']] = data
        elif data['match_score'] > existing['match_score']:
            results_map[data['phone_number']] = data

    def _finalize_results(self, results_map: dict[str, dict]) -> list[dict]:
        results = list(results_map.values())
        if not results:
            return []

        results.sort(
            key=lambda item: (item['match_score'], item['is_registered'], item['name'].lower() if item['name'] else ""),
            reverse=True,
        )
        self._attach_spam_counts(results)
        return results

    def _attach_spam_counts(self, results: list[dict]) -> None:
        phone_numbers = [item['phone_number'] for item in results]
        counts = {
            row['phone_number']: row['total']
            for row in ScamRecord.objects.filter(phone_number__in=phone_numbers)
            .values('phone_number')
            .annotate(total=Count('id'))
        }
        for item in results:
            item['spammed_by_count'] = counts.get(item['phone_number'], 0)


class SearchDetailsView(APIView):
    permission_classes = (IsAuthenticated,)
    authentication_classes = (JWTAuthentication,)
    output_user_serializer_class = output.SearchDetailsUserOutputSerializer
    output_contact_serializer_class = output.ContactOutputSerializer

    def get(self, request, id):
        try:
            user = User.objects.get(id=id)
        except User.DoesNotExist:
            contact = get_object_or_404(Contact, id=id)
            contact.spammed_by_count = ScamRecord.objects.filter(phone_number=contact.phone_number).count()
            serializer = self.output_contact_serializer_class(contact)
            return Response(serializer.data)

        is_contact = Contact.objects.filter(
            created_by=request.user,
            phone_number=user.phone_number,
        ).exists()
        user.spammed_by_count = ScamRecord.objects.filter(phone_number=user.phone_number).count()
        serializer = self.output_user_serializer_class(
            user,
            context={'include_email': is_contact},
        )
        return Response(serializer.data)
