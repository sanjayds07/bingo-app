"""
Turn Management Service.

Determines which player goes next based on:
- Deterministic join order (turn_order field)
- Circular rotation
- Skipping disconnected players (configurable timeout)
"""

import logging
from typing import Optional

from django.conf import settings
from django.utils import timezone

from rooms.models import Player

logger = logging.getLogger('bingo')


def get_ordered_players(game_session) -> list:
    """
    Return players ordered by their turn_order (join sequence).
    Only returns players belonging to this game's room.
    """
    return list(
        game_session.room.players.order_by('turn_order', 'joined_at')
    )


def get_next_player(
    game_session,
    current_player: Player,
) -> Optional[Player]:
    """
    Return the next eligible player after the current player.

    Eligibility:
    - Player belongs to the room
    - Player is connected OR disconnection_timeout not exceeded yet

    If ALL players are disconnected (edge case), returns the current player
    to avoid blocking the game.

    Args:
        game_session:    Active GameSession
        current_player:  Player whose turn just ended

    Returns:
        Next Player, or current_player if no other eligible player found
    """
    skip_timeout = settings.BINGO_SETTINGS.get('DISCONNECTED_PLAYER_SKIP_SECONDS', 30)
    players = get_ordered_players(game_session)

    if not players:
        return None

    # Find index of current player in ordered list
    current_idx = None
    for i, p in enumerate(players):
        if p.id == current_player.id:
            current_idx = i
            break

    if current_idx is None:
        # Current player not found — start from beginning
        current_idx = -1

    n = len(players)
    for offset in range(1, n + 1):
        idx = (current_idx + offset) % n
        candidate = players[idx]

        if game_session.room.game_mode == 'VS_COMPUTER' or candidate.is_connected:
            return candidate

        # If disconnected, check if they're within skip timeout
        if skip_timeout > 0:
            seconds_since_seen = (
                timezone.now() - candidate.last_seen_at
            ).total_seconds()
            if seconds_since_seen <= skip_timeout:
                # Still within grace period — include them
                return candidate

        # Disconnected and past timeout — skip them
        logger.debug(
            '[Turn] Skipping disconnected player %s (last_seen %.0fs ago)',
            candidate.display_name,
            (timezone.now() - candidate.last_seen_at).total_seconds()
        )

    # All players are disconnected beyond timeout — fallback to current
    logger.warning('[Turn] All players disconnected, keeping current turn=%s', current_player.display_name)
    return current_player


def get_initial_player(game_session) -> Optional[Player]:
    """
    Return the first player who should start the game.
    For VS_COMPUTER mode, alternates who starts based on the game count.
    """
    players = get_ordered_players(game_session)
    if not players:
        return None

    room = game_session.room
    if room.game_mode == 'VS_COMPUTER' and len(players) > 1:
        # Alternates starting player based on number of game sessions created
        session_count = room.game_sessions.count()
        if session_count % 2 == 0:
            # Game 2, 4, 6... -> Opponent (Computer) starts
            return players[1]
        else:
            # Game 1, 3, 5... -> Human starts
            return players[0]

    return players[0]
