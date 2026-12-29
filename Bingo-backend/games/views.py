"""
Games API views.

GET  /api/games/{game_id}/state/          → Player-specific game state
POST /api/games/{game_id}/select-number/  → REST fallback for number selection
GET  /api/games/{game_id}/history/        → Game move history
"""

import logging

from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import GuestUser
from config.errors import GameNotFound, PlayerNotInRoom
from rooms.models import Player
from rooms.services import serialize_game_room

from .serializers import GameMoveSerializer, SelectNumberSerializer, StartGuestGameSerializer
from .services.game_service import get_game_state, select_number, start_guest_game
from .models import GameSession, GameMove

logger = logging.getLogger('bingo')


def _get_player(request) -> Player:
    """Extract authenticated Player from request."""
    user = request.user
    if not isinstance(user, GuestUser):
        raise PlayerNotInRoom()
    player = user.player
    if not player:
        raise PlayerNotInRoom()
    return player


class GameStateView(APIView):
    """
    GET /api/games/{game_id}/state/

    Returns player-specific game state:
    - Own board (full)
    - Other players' progress only (no boards)
    - Current turn info
    - Selected numbers history
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, game_id):
        player = _get_player(request)
        state = get_game_state(str(game_id), player)
        return Response({'success': True, **state})


class SelectNumberView(APIView):
    """
    POST /api/games/{game_id}/select-number/

    REST fallback for number selection.
    The WebSocket path is preferred for real-time play.
    Both paths call the same select_number() service.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, game_id):
        serializer = SelectNumberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        player = _get_player(request)
        number = serializer.validated_data['number']

        result = select_number(str(game_id), player, number)

        return Response({
            'success': True,
            'selected_number': number,
            'turn_number': result['turn_number'],
            'is_completed': result['is_completed'],
            'winners': result['winners'],
        })


class GameHistoryView(APIView):
    """
    GET /api/games/{game_id}/history/

    Returns all moves made in the game (move log).
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, game_id):
        player = _get_player(request)
        try:
            game = GameSession.objects.select_related('room').get(id=game_id)
        except GameSession.DoesNotExist:
            raise GameNotFound()

        if player.room_id != game.room_id:
            raise PlayerNotInRoom()

        moves = GameMove.objects.filter(game=game).select_related('player').order_by('turn_number')
        serializer = GameMoveSerializer(moves, many=True)
        return Response({'success': True, 'moves': serializer.data})


class StartGuestGameView(APIView):
    """
    POST /api/games/guest/start/

    Request:
    {
      "display_name": "Sanjay",
      "game_mode": "VS_COMPUTER"
    }
    """
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = StartGuestGameSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        display_name = serializer.validated_data['display_name']
        game_mode = serializer.validated_data['game_mode']

        result = start_guest_game(display_name, game_mode)

        game = result['game']
        player = result['player']
        opponent = result['opponent']
        board_data = result['board']
        guest_token = result['guest_token']
        current_turn = result['current_turn']

        # Format opponent response
        opponent_data = None
        if opponent:
            opponent_data = {
                'id': str(opponent.id),
                'display_name': opponent.display_name,
                'player_type': opponent.player_type,
            }

        # Also return room info so the frontend receives it
        serialized_room = serialize_game_room(game.room, player.pk)

        return Response({
            'success': True,
            'game': {
                'id': str(game.id),
                'game_mode': game.room.game_mode,
                'status': game.status,
            },
            'player': {
                'id': str(player.id),
                'display_name': player.display_name,
                'player_type': player.player_type,
            },
            'opponent': opponent_data,
            'board': board_data,
            'current_turn': current_turn,
            'guest_token': guest_token,
            'room': serialized_room,
        }, status=status.HTTP_200_OK)
