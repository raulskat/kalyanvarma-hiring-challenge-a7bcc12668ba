from django.urls import path

from app.api.viewsets.interaction import (
    LogInteractionView,
    RecentInteractionsView,
    SpamStatisticsView,
    TopContactsView,
)

urlpatterns = [
    path('interactions', LogInteractionView.as_view(), name='interaction-log'),
    path('interactions/recent', RecentInteractionsView.as_view(), name='interaction-recent'),
    path('interactions/top-contacts', TopContactsView.as_view(), name='interaction-top-contacts'),
    path('interactions/spam-stats', SpamStatisticsView.as_view(), name='interaction-spam-stats'),
]
