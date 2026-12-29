"""
Computer Player Opponent Service.

Handles number selection logic for the computer player
and triggers computer turns asynchronously via background threads.
"""

import random
import logging
import threading
from django.db import connection, transaction

from games.models import GameSession, PlayerBoard

logger = logging.getLogger('bingo')


def select_computer_move(game: GameSession) -> int | None:
    """
    Select the computer player's next move.
    
    MVP (Easy difficulty): Randomly selects an unmarked number on the computer's board.
    
    Args:
        game: Active GameSession

    Returns:
        int: Chosen number (1-25) or None
    """
    computer_board = PlayerBoard.objects.filter(
        game=game,
        player__player_type='COMPUTER'
    ).first()

    if not computer_board:
        logger.error('[Computer] Board not found for COMPUTER player in game %s', game.id)
        return None

    # Flat list of all 25 numbers on the computer's board
    board_numbers = [cell for row in computer_board.board_data for cell in row]

    # Filter out already selected numbers
    available = [n for n in board_numbers if n not in game.selected_numbers]

    if not available:
        logger.warning('[Computer] No available numbers left on board for game %s', game.id)
        return None

    return random.choice(available)


def trigger_computer_move_async(game_id: str):
    """
    Execute the computer player's move in a background thread after a delay
    to simulate a "thinking" pause. Prevents blocking request threads.
    """
    thread = threading.Thread(target=_delayed_computer_turn, args=(game_id,))
    thread.daemon = True
    thread.start()


def _delayed_computer_turn(game_id: str):
    """Wait 1.5 seconds and execute the turn."""
    import time
    time.sleep(1.5)

    # In a new background thread, reset DB connection to avoid pool pollution
    connection.close()

    try:
        _execute_computer_turn(game_id)
    except Exception as exc:
        logger.error('[Computer] Error in background computer turn for game %s: %s', game_id, exc)
    finally:
        connection.close()


def _execute_computer_turn(game_id: str):
    """Atomically load state, validate it is still computer's turn, and execute."""
    from games.services.game_service import select_number

    with transaction.atomic():
        try:
            # Lock the game session row to prevent race conditions
            game = GameSession.objects.select_for_update(of=('self',)).select_related('room', 'current_turn_player').get(id=game_id)
        except GameSession.DoesNotExist:
            logger.warning('[Computer] Game %s not found for computer turn execution', game_id)
            return

        if game.status != GameSession.Status.ACTIVE:
            logger.debug('[Computer] Game %s is not active, skipping move', game_id)
            return

        if game.room.game_mode != 'VS_COMPUTER':
            logger.warning('[Computer] Game %s is not in VS_COMPUTER mode', game_id)
            return

        computer_player = game.room.players.filter(player_type='COMPUTER').first()
        if not computer_player:
            logger.error('[Computer] COMPUTER player not found in room %s', game.room.room_code)
            return

        # Ensure turn is still current
        if game.current_turn_player_id != computer_player.id:
            logger.warning('[Computer] Skip move: not computer\'s turn (current is %s)', game.current_turn_player)
            return

        # Select unmarked number
        number = select_computer_move(game)
        if number is None:
            return

        logger.info('[Computer] Decided move: number=%d in game_id=%s', number, game_id)

        # Call select_number (it joins our database transaction and runs all calculations & WS broadcasts)
        select_number(str(game.id), computer_player, number)
