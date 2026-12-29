"""
Core Game Service — Server-Authoritative Game Logic.

This is the heart of the backend. All game operations are handled here.
Views and WebSocket consumers call these functions; they never implement
game logic themselves.

Key design decisions:
- select_number() uses transaction.atomic() + select_for_update() to prevent
  race conditions when two players attempt to select simultaneously.
- WebSocket broadcasts fire ONLY after the DB transaction commits successfully,
  using transaction.on_commit().
- Multiple winners are supported: if the same number gives BINGO to 2+ players,
  all are TIED_WINNER.
"""

import logging

from django.db import transaction
from django.utils import timezone

from config.errors import (
    GameAlreadyCompleted,
    GameNotActive,
    GameNotFound,
    InvalidNumber,
    NotYourTurn,
    NumberAlreadySelected,
    PlayerNotInRoom,
    RoomNotWaiting,
)
from rooms.models import GameRoom, Player

from ..models import GameMove, GameResult, GameSession, PlayerBoard
from .board_service import generate_bingo_board
from .bingo_service import (
    calculate_bingo_progress,
    get_completed_lines,
    has_bingo,
)
from .turn_service import get_initial_player, get_next_player

logger = logging.getLogger('bingo')


# ── Game Start ─────────────────────────────────────────────────────────────────

@transaction.atomic
def start_game(room: GameRoom) -> GameSession:
    """
    Start a new game session for the given room.

    - Changes room status to ACTIVE
    - Creates a GameSession
    - Generates a unique board for each player
    - Assigns the initial turn
    - Broadcasts game_started (via on_commit)

    Args:
        room: The GameRoom (must be in WAITING status)

    Returns:
        GameSession: The newly created active game session
    """
    from rooms.services import validate_min_players
    room = GameRoom.objects.select_for_update().get(pk=room.pk)
    if room.status != GameRoom.Status.WAITING:
        raise RoomNotWaiting()

    validate_min_players(room)
    players = list(room.players.all())

    # Create the game session
    game = GameSession.objects.create(
        room=room,
        status=GameSession.Status.ACTIVE,
        selected_numbers=[],
        turn_number=0,
    )

    # Generate a unique board per player
    for player in players:
        board_data = generate_bingo_board()
        PlayerBoard.objects.create(
            game=game,
            player=player,
            board_data=board_data,
            marked_numbers=[],
            completed_lines=[],
            bingo_progress='',
        )

    # Set initial turn
    initial_player = get_initial_player(game)
    if initial_player:
        game.current_turn_player = initial_player
        if room.game_mode == GameRoom.GameMode.VS_COMPUTER and initial_player.player_type == Player.PlayerType.COMPUTER:
            from games.services.computer_player_service import trigger_computer_move_async
            def _trigger_computer_initial():
                trigger_computer_move_async(str(game.id))
            transaction.on_commit(_trigger_computer_initial)

    game.started_at = timezone.now()
    game.save(update_fields=['current_turn_player', 'started_at', 'status'])

    # Update room status
    room.status = GameRoom.Status.ACTIVE
    room.started_at = timezone.now()
    room.save(update_fields=['status', 'started_at'])

    logger.info(
        '[Game] Started game_id=%s room=%s players=%d first_turn=%s',
        game.id, room.room_code, len(players),
        initial_player.display_name if initial_player else 'None'
    )

    return game


@transaction.atomic
def start_rematch(room: GameRoom) -> GameSession:
    """
    Start a rematch for a completed game room.

    Creates a NEW GameSession (previous history is preserved).
    Resets boards and progress but keeps players.

    Args:
        room: The GameRoom

    Returns:
        GameSession: The new game session
    """
    # Reset room to WAITING first, then re-use start_game
    from config.errors import BingoAPIError
    room = GameRoom.objects.select_for_update().get(pk=room.pk)
    if room.status != GameRoom.Status.COMPLETED:
        raise BingoAPIError('REMATCH_UNAVAILABLE', 'Finish the current game before restarting.')
    room.status = GameRoom.Status.WAITING
    room.started_at = None
    room.completed_at = None
    room.save(update_fields=['status', 'started_at', 'completed_at'])

    logger.info('[Game] Rematch requested for room=%s', room.room_code)

    return start_game(room)


@transaction.atomic
def start_guest_game(display_name: str, game_mode: str) -> dict:
    """
    Start a guest game vs computer or multiplayer.
    - Creates a room with Status.ACTIVE and game_mode
    - Creates Human player
    - Creates Computer player
    - Starts the GameSession
    - Returns the human player's board, guest_token, and serialized room
    """
    from rooms.models import GameRoom, Player
    from accounts.authentication import generate_guest_token
    import hashlib

    # 1. Create a room
    room = GameRoom.objects.create(
        status=GameRoom.Status.ACTIVE,
        game_mode=game_mode,
        min_players=1 if game_mode == 'VS_COMPUTER' else 2,
        max_players=2 if game_mode == 'VS_COMPUTER' else 10,
    )

    # 2. Create the Human Player
    human_player = Player.objects.create(
        room=room,
        display_name=display_name.strip(),
        player_type=Player.PlayerType.HUMAN,
        is_host=True,
        turn_order=0,
    )

    # Generate guest token
    guest_token = generate_guest_token(str(human_player.id))
    human_player.guest_token_hash = hashlib.sha256(guest_token.encode('utf-8')).hexdigest()
    human_player.save(update_fields=['guest_token_hash'])

    # 3. If VS_COMPUTER, create the Computer Player
    opponent_player = None
    if game_mode == 'VS_COMPUTER':
        opponent_player = Player.objects.create(
            room=room,
            display_name='Computer',
            player_type=Player.PlayerType.COMPUTER,
            is_host=False,
            turn_order=1,
            is_connected=True, # Computer is always connected!
        )

    # 4. Create the GameSession
    game = GameSession.objects.create(
        room=room,
        status=GameSession.Status.ACTIVE,
        selected_numbers=[],
        turn_number=0,
    )

    # 5. Generate player board for human
    human_board_data = generate_bingo_board()
    PlayerBoard.objects.create(
        game=game,
        player=human_player,
        board_data=human_board_data,
        marked_numbers=[],
        completed_lines=[],
        bingo_progress='',
    )

    # 6. Generate player board for computer
    if opponent_player:
        comp_board_data = generate_bingo_board()
        PlayerBoard.objects.create(
            game=game,
            player=opponent_player,
            board_data=comp_board_data,
            marked_numbers=[],
            completed_lines=[],
            bingo_progress='',
        )

    # 7. Set initial turn
    initial_player = get_initial_player(game)
    if initial_player:
        game.current_turn_player = initial_player
        
        # If computer goes first, trigger move asynchronously
        if initial_player.player_type == Player.PlayerType.COMPUTER:
            from games.services.computer_player_service import trigger_computer_move_async
            def _trigger_computer_initial():
                trigger_computer_move_async(str(game.id))
            transaction.on_commit(_trigger_computer_initial)

    game.started_at = timezone.now()
    game.save(update_fields=['current_turn_player', 'started_at', 'status'])

    # Set room started time
    room.started_at = timezone.now()
    room.save(update_fields=['started_at'])

    logger.info(
        '[Game] Started Guest vs Computer game_id=%s room=%s human=%s first_turn=%s',
        game.id, room.room_code, human_player.display_name,
        initial_player.display_name if initial_player else 'None'
    )

    return {
        'game': game,
        'player': human_player,
        'opponent': opponent_player,
        'board': human_board_data,
        'guest_token': guest_token,
        'current_turn': 'HUMAN' if game.current_turn_player_id == human_player.id else 'COMPUTER'
    }


# ── Number Selection ───────────────────────────────────────────────────────────

@transaction.atomic
def select_number(game_id: str, player: Player, number: int) -> dict:
    """
    Core game action: player selects a number.

    This is the most critical function in the backend. It:
    1. Locks the game row with select_for_update() — prevents races
    2. Performs all validations
    3. Records the move
    4. Marks the number on every player's board
    5. Detects new completed lines per player
    6. Checks for winners (supports multiple/tie)
    7. Updates game state
    8. Schedules WebSocket broadcast after commit

    Args:
        game_id:  UUID string of the GameSession
        player:   The Player making the selection
        number:   The selected number (1–25)

    Returns:
        dict with game state snapshot for broadcasting
    """
    # ── 1. Lock the game session ──────────────────────────────────────────────
    try:
        game = GameSession.objects.select_for_update(of=('self',)).select_related(
            'room', 'current_turn_player'
        ).get(id=game_id)
    except GameSession.DoesNotExist:
        raise GameNotFound()

    # ── 2. Validate game status ───────────────────────────────────────────────
    if game.status == GameSession.Status.COMPLETED:
        raise GameAlreadyCompleted()
    if game.status != GameSession.Status.ACTIVE:
        raise GameNotActive()

    # ── 3. Validate player belongs to room ────────────────────────────────────
    if player.room_id != game.room_id:
        raise PlayerNotInRoom()

    # ── 4. Validate it is this player's turn ─────────────────────────────────
    if game.current_turn_player_id != player.id:
        raise NotYourTurn()

    # ── 5. Validate number range ──────────────────────────────────────────────
    if type(number) is not int or number < 1 or number > 25:
        raise InvalidNumber()

    # ── 6. Check number not already selected ─────────────────────────────────
    if number in game.selected_numbers:
        raise NumberAlreadySelected()

    # ── 7. Create the GameMove (unique constraint prevents duplicate) ─────────
    game.turn_number += 1
    move = GameMove.objects.create(
        game=game,
        player=player,
        selected_number=number,
        turn_number=game.turn_number,
    )

    # ── 8. Update selected numbers ────────────────────────────────────────────
    game.selected_numbers = game.selected_numbers + [number]

    # ── 9–12. Process every player's board ────────────────────────────────────
    boards = list(
        PlayerBoard.objects.select_for_update().filter(game=game)
        .select_related('player')
    )

    winner_boards = []
    board_updates = []

    for board in boards:
        # Mark the selected number
        if number not in board.marked_numbers:
            board.marked_numbers = board.marked_numbers + [number]

        # Detect ALL completed lines (server recalculates from scratch)
        all_completed = get_completed_lines(board.board_data, board.marked_numbers)

        # Only newly completed lines count (deduplication)
        previously = set(board.completed_lines)
        all_completed_set = set(all_completed)
        new_lines = list(all_completed_set - previously)

        if new_lines:
            board.completed_lines = all_completed  # Store the full current list
            board.bingo_progress = calculate_bingo_progress(len(all_completed))
            logger.debug(
                '[Game] Player %s completed lines: %s (total: %d)',
                board.player.display_name, new_lines, len(all_completed)
            )
        else:
            board.bingo_progress = calculate_bingo_progress(len(board.completed_lines))

        board_updates.append(board)

        if has_bingo(len(board.completed_lines)):
            winner_boards.append(board)

    # Bulk update all boards
    PlayerBoard.objects.bulk_update(
        board_updates,
        ['marked_numbers', 'completed_lines', 'bingo_progress']
    )

    # ── 13. Determine winner(s) ───────────────────────────────────────────────
    winner_players = [b.player for b in winner_boards]
    result_type = (
        GameResult.ResultType.TIED_WINNER
        if len(winner_players) > 1
        else GameResult.ResultType.WINNER
    )

    if winner_players:
        # Complete the game
        game.status = GameSession.Status.COMPLETED
        game.ended_at = timezone.now()

        # Save winner results
        GameResult.objects.bulk_create([
            GameResult(
                game=game,
                player=p,
                result_type=result_type,
                position=1,
            )
            for p in winner_players
        ], ignore_conflicts=True)

        # Update room status
        game.room.status = GameRoom.Status.COMPLETED
        game.room.completed_at = timezone.now()
        game.room.save(update_fields=['status', 'completed_at'])

        logger.info(
            '[Game] Game %s COMPLETED. Winners: %s (result_type=%s)',
            game.id,
            [p.display_name for p in winner_players],
            result_type,
        )

    else:
        # ── 14. Advance to next player ────────────────────────────────────────
        next_player = get_next_player(game, player)
        game.current_turn_player = next_player
        if game.room.game_mode == GameRoom.GameMode.VS_COMPUTER and next_player.player_type == Player.PlayerType.COMPUTER:
            from games.services.computer_player_service import trigger_computer_move_async
            def _trigger_computer():
                trigger_computer_move_async(str(game.id))
            transaction.on_commit(_trigger_computer)

    # ── 15. Save game session ─────────────────────────────────────────────────
    game.save(update_fields=[
        'status', 'selected_numbers', 'turn_number',
        'current_turn_player', 'ended_at'
    ])

    # ── 16. Build broadcast payload ───────────────────────────────────────────
    broadcast_payload = {
        'game_id': str(game.id),
        'room_code': game.room.room_code,
        'selected_number': number,
        'selected_by': {
            'id': str(player.id),
            'display_name': player.display_name,
        },
        'selected_numbers': game.selected_numbers,
        'turn_number': game.turn_number,
        'is_completed': game.is_completed,
        'current_turn': (
            {
                'id': str(game.current_turn_player.id),
                'display_name': game.current_turn_player.display_name,
            }
            if game.current_turn_player and not game.is_completed
            else None
        ),
        'player_progress': [
            {
                'player_id': str(b.player.id),
                'display_name': b.player.display_name,
                'bingo_progress': b.bingo_progress,
                'completed_lines_count': len(b.completed_lines),
            }
            for b in board_updates
        ],
        'winners': [
            {'id': str(p.id), 'display_name': p.display_name}
            for p in winner_players
        ],
        'is_tie': len(winner_players) > 1,
    }

    # ── 17. Schedule WebSocket broadcast after commit ─────────────────────────
    def _broadcast():
        _send_game_update(game.room.room_code, broadcast_payload)

    transaction.on_commit(_broadcast)

    return broadcast_payload


# ── Game State Retrieval ───────────────────────────────────────────────────────

def get_game_state(game_id: str, player: Player) -> dict:
    """
    Return player-specific game state.

    - Returns the requesting player's full board
    - Returns other players' public info only (no boards)

    Args:
        game_id: UUID of the GameSession
        player:  The requesting Player

    Returns:
        dict: Complete game state for this player
    """
    try:
        game = GameSession.objects.select_related(
            'room', 'current_turn_player'
        ).get(id=game_id)
    except GameSession.DoesNotExist:
        raise GameNotFound()

    if player.room_id != game.room_id:
        raise PlayerNotInRoom()

    # Get the requesting player's board
    try:
        my_board = PlayerBoard.objects.get(game=game, player=player)
    except PlayerBoard.DoesNotExist:
        my_board = None

    # Get all players in the room with their progress (no boards)
    all_boards = (
        PlayerBoard.objects
        .filter(game=game)
        .select_related('player')
    )

    players_info = []
    for b in all_boards:
        players_info.append({
            'id': str(b.player.id),
            'display_name': b.player.display_name,
            'is_host': b.player.is_host,
            'is_connected': b.player.is_connected,
            'bingo_progress': b.bingo_progress,
            'completed_lines_count': len(b.completed_lines),
        })

    return {
        'game_id': str(game.id),
        'status': game.status,
        'room_code': game.room.room_code,
        'current_turn': (
            {
                'player_id': str(game.current_turn_player.id),
                'display_name': game.current_turn_player.display_name,
            }
            if game.current_turn_player else None
        ),
        'selected_numbers': game.selected_numbers,
        'turn_number': game.turn_number,
        'my_board': my_board.board_data if my_board else None,
        'my_marked_numbers': my_board.marked_numbers if my_board else [],
        'my_completed_lines': my_board.completed_lines if my_board else [],
        'my_bingo_progress': my_board.bingo_progress if my_board else '',
        'players': players_info,
        'winners': _get_winners(game),
    }


def _get_winners(game: GameSession) -> list:
    """Get winner info for a completed game."""
    if not game.is_completed:
        return []
    results = game.results.filter(
        result_type__in=[GameResult.ResultType.WINNER, GameResult.ResultType.TIED_WINNER]
    ).select_related('player')
    return [
        {'id': str(r.player.id), 'display_name': r.player.display_name, 'result_type': r.result_type}
        for r in results
    ]


def get_active_game(room: GameRoom) -> GameSession | None:
    """Get the currently active game session for a room, if any."""
    return GameSession.objects.filter(
        room=room,
        status=GameSession.Status.ACTIVE,
    ).first()


def _send_game_update(room_code: str, payload: dict):
    """Signal a refresh. Never put private boards in group messages."""
    from channels.layers import get_channel_layer
    from asgiref.sync import async_to_sync
    try:
        layer = get_channel_layer()
        if layer:
            async_to_sync(layer.group_send)(f'game_{room_code}', {'type': 'room.refresh'})
    except Exception:
        logger.exception('Failed to notify room %s', room_code)


@transaction.atomic
def advance_disconnected_turn(room_id):
    """A connected client's heartbeat can release a stalled multiplayer turn."""
    from datetime import timedelta
    from django.conf import settings

    cutoff = timezone.now() - timedelta(
        seconds=settings.BINGO_SETTINGS['DISCONNECTED_PLAYER_SKIP_SECONDS']
    )
    game = GameSession.objects.select_for_update(of=('self',)).filter(
        room_id=room_id, status=GameSession.Status.ACTIVE,
        room__game_mode=GameRoom.GameMode.MULTIPLAYER,
        current_turn_player__is_connected=False,
        current_turn_player__last_seen_at__lte=cutoff,
    ).first()
    if not game:
        return
    current = game.current_turn_player
    if current.is_connected or current.last_seen_at > cutoff:
        return
    following = get_next_player(game, current)
    if following and following.pk != current.pk:
        game.current_turn_player = following
        game.save(update_fields=['current_turn_player'])
        transaction.on_commit(lambda: _send_game_update(game.room.room_code, {}))
