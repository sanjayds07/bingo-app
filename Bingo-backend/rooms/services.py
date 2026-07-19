"""
Room business logic service layer.
All room operations go through here — views just call services.
"""

import hashlib
import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from accounts.authentication import generate_guest_token
from config.errors import (
    DuplicatePlayerName,
    InsufficientPlayers,
    NotRoomHost,
    RoomFull,
    RoomNotFound,
    RoomNotWaiting,
)

from .models import GameRoom, Player

logger = logging.getLogger('bingo')


def _hash_token(token: str) -> str:
    """SHA-256 hash a guest token for safe storage."""
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


@transaction.atomic
def create_room(display_name: str) -> dict:
    """
    Create a new game room and register the creator as the host.

    Returns:
        {
            'room': GameRoom,
            'player': Player,
            'guest_token': str  (raw token, returned ONCE only)
        }
    """
    min_p = settings.BINGO_SETTINGS['MIN_PLAYERS_PER_ROOM']
    max_p = settings.BINGO_SETTINGS['MAX_PLAYERS_PER_ROOM']

    room = GameRoom.objects.create(
        min_players=min_p,
        max_players=max_p,
    )

    # Create host player
    player = Player.objects.create(
        room=room,
        display_name=display_name.strip(),
        is_host=True,
        turn_order=0,
    )

    # Generate signed guest token
    guest_token = generate_guest_token(str(player.id))
    player.guest_token_hash = _hash_token(guest_token)
    player.save(update_fields=['guest_token_hash'])

    logger.info(
        '[Room] Created room_code=%s host=%s player_id=%s',
        room.room_code, display_name, player.id
    )

    return {'room': room, 'player': player, 'guest_token': guest_token}


@transaction.atomic
def join_room(room_code: str, display_name: str) -> dict:
    """
    Join an existing WAITING room.

    Validates:
    - Room exists and is WAITING
    - Room not full
    - Name not taken

    Returns:
        {
            'room': GameRoom,
            'player': Player,
            'guest_token': str
        }
    """
    try:
        room = GameRoom.objects.select_for_update().get(room_code=room_code.strip().upper())
    except GameRoom.DoesNotExist:
        raise RoomNotFound()

    if room.status != GameRoom.Status.WAITING:
        raise RoomNotWaiting()

    if room.is_full:
        raise RoomFull()

    display_name = display_name.strip()

    # Check duplicate name (case-insensitive)
    if room.players.filter(display_name__iexact=display_name).exists():
        raise DuplicatePlayerName()

    # Assign next turn order
    turn_order = room.players.count()

    player = Player.objects.create(
        room=room,
        display_name=display_name,
        is_host=False,
        turn_order=turn_order,
    )

    guest_token = generate_guest_token(str(player.id))
    player.guest_token_hash = _hash_token(guest_token)
    player.save(update_fields=['guest_token_hash'])

    logger.info(
        '[Room] Player joined room_code=%s player=%s player_id=%s',
        room_code, display_name, player.id
    )

    return {'room': room, 'player': player, 'guest_token': guest_token}


def get_room(room_code: str) -> GameRoom:
    """Get a room by code. Raises RoomNotFound if missing."""
    try:
        return GameRoom.objects.prefetch_related('players').get(
            room_code=room_code.strip().upper()
        )
    except GameRoom.DoesNotExist:
        raise RoomNotFound()


def validate_host(room: GameRoom, player: Player):
    """Raise NotRoomHost if player is not the host."""
    if not player.is_host or player.room_id != room.id:
        raise NotRoomHost()


def validate_min_players(room: GameRoom):
    """Raise InsufficientPlayers if not enough players."""
    min_req = settings.BINGO_SETTINGS['MIN_PLAYERS_PER_ROOM']
    if room.player_count < min_req:
        raise InsufficientPlayers(min_req)


def mark_player_connected(player: Player, connected: bool):
    """Update connection status of a player."""
    player.is_connected = connected
    player.last_seen_at = timezone.now()
    player.save(update_fields=['is_connected', 'last_seen_at'])
    logger.debug(
        '[Room] Player %s connected=%s in room %s',
        player.display_name, connected, player.room.room_code
    )


def serialize_game_room(room: GameRoom) -> dict:
    """
    Serialize the complete GameRoom representation matching the React frontend client expectations.
    """
    from games.services.game_service import get_active_game
    from games.models import PlayerBoard, GameResult

    game_session = get_active_game(room)
    if not game_session and room.status == GameRoom.Status.COMPLETED:
        game_session = room.game_sessions.order_by('-started_at').first()

    # Players list serialization
    players_list = []
    for p in room.players.all().order_by('turn_order', 'joined_at'):
        completed_lines = []
        bingo_count = 0
        if game_session:
            try:
                board = PlayerBoard.objects.get(game=game_session, player=p)
                completed_lines = board.completed_lines
                bingo_count = len(completed_lines)
            except PlayerBoard.DoesNotExist:
                pass

        players_list.append({
            'id': str(p.id),
            'name': p.display_name,
            'isHost': p.is_host,
            'isConnected': p.is_connected,
            'completedLines': completed_lines,
            'bingoCount': bingo_count
        })

    # Boards serialization
    boards_data = {}
    if game_session:
        boards = PlayerBoard.objects.filter(game=game_session).select_related('player')
        for b in boards:
            if b.player.player_type == Player.PlayerType.COMPUTER and room.status == GameRoom.Status.ACTIVE:
                grid = []
            else:
                marked_set = set(b.marked_numbers)
                grid = []
                for row in b.board_data:
                    grid_row = []
                    for val in row:
                        grid_row.append({
                            'value': val,
                            'isMarked': val in marked_set
                        })
                    grid.append(grid_row)

            boards_data[str(b.player_id)] = {
                'playerId': str(b.player_id),
                'grid': grid
            }

    # Game details
    selected_numbers = []
    current_turn_player_id = ""
    winner_id = None
    if game_session:
        selected_numbers = game_session.selected_numbers
        if game_session.current_turn_player_id:
            current_turn_player_id = str(game_session.current_turn_player_id)
        
        winners = game_session.results.filter(
            result_type__in=[GameResult.ResultType.WINNER, GameResult.ResultType.TIED_WINNER]
        )
        if winners.exists():
            winner_id = str(winners.first().player_id)
    else:
        host = room.host_player
        if host:
            current_turn_player_id = str(host.id)

    host = room.host_player
    host_id = str(host.id) if host else ""

    return {
        'code': room.room_code,
        'status': room.status,
        'players': players_list,
        'boards': boards_data,
        'selectedNumbers': selected_numbers,
        'currentTurnPlayerId': current_turn_player_id,
        'winnerId': winner_id,
        'hostId': host_id,
        'createdAt': int(room.created_at.timestamp() * 1000)
    }
