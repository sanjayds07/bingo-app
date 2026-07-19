"""
ASGI config for Bingo Backend.
Integrates Django Channels for WebSocket support.
"""

import os

import django
from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Initialize Django before importing app-level modules
django.setup()

# Import after setup to avoid AppRegistryNotReady
from realtime.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter({
    # Standard HTTP → handled by Django
    'http': get_asgi_application(),

    # WebSocket → Django Channels with JWT/Guest middleware
    'websocket': AllowedHostsOriginValidator(
        URLRouter(websocket_urlpatterns)
    ),
})
