from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views import View
from django.views.generic import TemplateView
from rest_framework_simplejwt.tokens import RefreshToken


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'dashboard/index.html'
    login_url = 'login'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                'api_endpoints': {
                    'recent_interactions': '/api/interactions/recent?limit=10',
                    'top_contacts': '/api/interactions/top-contacts?limit=5',
                    'spam_stats': '/api/interactions/spam-stats?from=2024-01-01T00:00:00Z',
                    'contact_create': '/api/contact',
                    'spam_create': '/api/spam',
                    'search': '/api/search',
                    'interaction_log': '/api/interactions',
                },
                'user_display_name': self.request.user.get_full_name()
                or self.request.user.phone_number,
            }
        )
        return context


class DashboardTokenView(LoginRequiredMixin, View):
    login_url = 'login'

    def get(self, request, *args, **kwargs):
        refresh = RefreshToken.for_user(request.user)
        access_token = str(refresh.access_token)
        return JsonResponse(
            {
                'access_token': access_token,
                'refresh_token': str(refresh),
                'expires_in_seconds': refresh.access_token.lifetime.total_seconds(),
            }
        )
