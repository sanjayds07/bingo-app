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
    turn_order = max((p.turn_order for p in room.players.all()), default=-1) + 1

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
    min_req = room.min_players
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


def serialize_game_room(room: GameRoom, viewer_id=None) -> dict:
    """Only the authenticated viewer receives a grid and line positions."""
    from games.models import GameResult, PlayerBoard
    from games.services.game_service import get_active_game

    game = get_active_game(room)
    if not game and room.status == GameRoom.Status.COMPLETED:
        game = room.game_sessions.order_by('-started_at').first()

    boards = {b.player_id: b for b in PlayerBoard.objects.filter(game=game)} if game else {}
    players, grids = [], {}
    host_id = ''
    for player in room.players.order_by('turn_order', 'joined_at'):
        pid = str(player.pk)
        if player.is_host:
            host_id = pid
        board = boards.get(player.pk)
        own = pid == str(viewer_id)
        lines = board.completed_lines if board else []
        players.append({
            'id': pid, 'name': player.display_name, 'isHost': player.is_host,
            'isConnected': player.is_connected, 'bingoCount': len(lines),
            'completedLines': lines if own else [],
        })
        if board:
            grid = []
            if own:
                marked = set(board.marked_numbers)
                grid = [[{'value': n, 'isMarked': n in marked} for n in row]
                        for row in board.board_data]
            grids[pid] = {'playerId': pid, 'grid': grid}

    winners = []
    if game and game.is_completed:
        winners = [str(pk) for pk in game.results.filter(result_type__in=[
            GameResult.ResultType.WINNER, GameResult.ResultType.TIED_WINNER
        ]).order_by('player__turn_order').values_list('player_id', flat=True)]
    return {
        'code': room.room_code, 'status': room.status, 'players': players,
        'minPlayers': room.min_players,
        'boards': grids, 'selectedNumbers': game.selected_numbers if game else [],
        'currentTurnPlayerId': str(game.current_turn_player_id or '') if game else host_id,
        'winnerId': winners[0] if winners else None, 'winnerIds': winners,
        'hostId': host_id, 'createdAt': int(room.created_at.timestamp() * 1000),
    }
