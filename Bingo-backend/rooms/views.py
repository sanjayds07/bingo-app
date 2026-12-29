"""
Rooms API views.

POST /api/rooms/create/       → Create room + get guest_token
POST /api/rooms/join/         → Join room + get guest_token
GET  /api/rooms/{code}/       → Room info (auth required)
POST /api/rooms/{code}/start/ → Host starts the game
POST /api/rooms/{code}/play-again/ → Host starts a rematch
"""

import logging

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import GuestUser
from config.errors import PlayerNotInRoom
from games.services.game_service import start_game, start_rematch

from . import services
from .serializers import (
    CreateRoomSerializer,
    JoinRoomSerializer,
)

logger = logging.getLogger('bingo')


def _get_player_from_request(request, room):
    """Extract and validate the Player for the authenticated user."""
    user = request.user
    if not isinstance(user, GuestUser):
        raise PlayerNotInRoom()
    try:
        return room.players.get(id=user.player_id)
    except Exception:
        raise PlayerNotInRoom()


class CreateRoomView(APIView):
    """
    POST /api/rooms/create/

    Creates a new room and returns the host's guest_token.
    No authentication required — this is the entry point.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CreateRoomSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = services.create_room(
            display_name=serializer.validated_data['display_name']
        )

        room = result['room']
        player = result['player']
        guest_token = result['guest_token']

        return Response({
            'success': True,
            'room_code': room.room_code,
            'room': services.serialize_game_room(room, player.pk),
            'player': {
                'id': str(player.id),
                'display_name': player.display_name,
                'is_host': player.is_host,
            },
            'guest_token': guest_token,
        }, status=status.HTTP_201_CREATED)


class JoinRoomView(APIView):
    """
    POST /api/rooms/join/

    Joins a WAITING room. Returns the player's guest_token.
    No authentication required.
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = JoinRoomSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = services.join_room(
            room_code=serializer.validated_data['room_code'],
            display_name=serializer.validated_data['display_name'],
        )

        room = result['room']
        player = result['player']
        guest_token = result['guest_token']

        # Broadcast player_joined to existing WebSocket clients
        _broadcast_room_updated(room)

        return Response({
            'success': True,
            'room_code': room.room_code,
            'room': services.serialize_game_room(room, player.pk),
            'player': {
                'id': str(player.id),
                'display_name': player.display_name,
                'is_host': player.is_host,
            },
            'guest_token': guest_token,
        }, status=status.HTTP_200_OK)


class RoomDetailView(APIView):
    """
    GET /api/rooms/{room_code}/

    Returns room info. Requires guest token auth.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, room_code):
        room = services.get_room(room_code)
        player = _get_player_from_request(request, room)
        return Response({
            'success': True,
            'room': services.serialize_game_room(room, player.pk),
        })


class LeaveRoomView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, room_code):
        from django.db import transaction
        from .models import GameRoom
        from config.errors import RoomNotWaiting

        with transaction.atomic():
            room = GameRoom.objects.select_for_update().get(pk=services.get_room(room_code).pk)
            player = _get_player_from_request(request, room)
            if room.status != GameRoom.Status.WAITING:
                raise RoomNotWaiting()
            was_host = player.is_host
            player.delete()
            if was_host:
                successor = room.players.first()
                if successor:
                    successor.is_host = True
                    successor.save(update_fields=['is_host'])
                else:
                    room.status = GameRoom.Status.CLOSED
                    room.save(update_fields=['status'])
            transaction.on_commit(lambda: _broadcast_room_updated(room))
        return Response({'success': True})


class StartGameView(APIView):
    """
    POST /api/rooms/{room_code}/start/

    Host-only: starts the game session.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, room_code):
        room = services.get_room(room_code)
        player = _get_player_from_request(request, room)

        services.validate_host(room, player)
        services.validate_min_players(room)

        game = start_game(room)

        # Broadcast game_started to all WebSocket clients
        _broadcast_room_updated(room)

        return Response({
            'success': True,
            'message': 'Game started!',
            'game_id': str(game.id),
        })


class PlayAgainView(APIView):
    """
    POST /api/rooms/{room_code}/play-again/

    Host-only: starts a rematch session.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, room_code):
        room = services.get_room(room_code)
        player = _get_player_from_request(request, room)

        services.validate_host(room, player)

        game = start_rematch(room)
        _broadcast_room_updated(room)

        return Response({
            'success': True,
            'message': 'Rematch started!',
            'game_id': str(game.id),
        })


def _broadcast_room_updated(room):
    from games.services.game_service import _send_game_update
    _send_game_update(room.room_code, {})
