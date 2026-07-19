"""
Root URL configuration for Bingo Backend.
"""

from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path, re_path
from config.views import serve_react_app


def health_check(request):
    """Quick health check endpoint."""
    return JsonResponse({
        'status': 'ok',
        'service': 'bingo-backend',
        'version': '1.0.0',
    })


urlpatterns = [
    # Admin
    path('admin/', admin.site.urls),

    # Health
    path('api/health/', health_check, name='health-check'),
    path('health/', health_check, name='health-check-root'),

    # App APIs
    path('api/rooms/', include('rooms.urls')),
    path('api/games/', include('games.urls')),
    path('api/auth/', include('accounts.urls')),

    # Frontend SPA fallback (excluding admin, api, ws, and static)
    re_path(r'^(?!api/)(?!admin/)(?!ws/)(?!static/).*$', serve_react_app, name='react-app'),
]
