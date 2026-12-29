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


def readiness(request):
    from django.conf import settings
    from django.db import connection
    from django.core.cache import cache
    from django.utils.cache import add_never_cache_headers

    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1 FROM bingo_game_sessions LIMIT 1')
        if settings.USE_REDIS:
            cache.get('bingo:health')
        response = JsonResponse({'status': 'ready'})
    except Exception:
        response = JsonResponse({'status': 'unavailable'}, status=503)
    add_never_cache_headers(response)
    return response


urlpatterns = [
    path('api/ready/', readiness, name='readiness'),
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
