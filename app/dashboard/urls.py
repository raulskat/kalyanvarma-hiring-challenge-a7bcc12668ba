from django.urls import path

from .views import DashboardTokenView, DashboardView

app_name = 'dashboard'

urlpatterns = [
    path('', DashboardView.as_view(), name='index'),
    path('token/', DashboardTokenView.as_view(), name='token'),
]
