"""
WebSocket URL routing for Django Channels.
"""

from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # WebSocket endpoint: /ws/games/{room_code}/
    re_path(r'^ws/games/(?P<room_code>[A-Za-z0-9]{6})/?$', consumers.GameConsumer.as_asgi()),
]
