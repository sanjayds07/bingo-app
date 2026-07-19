"""
Structured WebSocket event builders.

All outgoing WebSocket messages use these builders to ensure
consistent format across the entire application.
"""


def build_player_joined_event(player) -> dict:
    return {
        'type': 'player_joined',
        'player': {
            'id': str(player.id),
            'display_name': player.display_name,
            'is_host': player.is_host,
            'is_connected': player.is_connected,
        }
    }


def build_player_left_event(player_id: str, display_name: str) -> dict:
    return {
        'type': 'player_left',
        'player_id': str(player_id),
        'display_name': display_name,
    }


def build_player_reconnected_event(player) -> dict:
    return {
        'type': 'player_reconnected',
        'player': {
            'id': str(player.id),
            'display_name': player.display_name,
            'is_connected': True,
        }
    }


def build_game_started_event(game) -> dict:
    return {
        'type': 'game_started',
        'game_id': str(game.id),
        'room_code': game.room.room_code,
        'current_turn': (
            {
                'id': str(game.current_turn_player.id),
                'display_name': game.current_turn_player.display_name,
            }
            if game.current_turn_player else None
        ),
    }


def build_number_selected_event(payload: dict) -> dict:
    return {
        'type': 'number_selected',
        'number': payload['selected_number'],
        'selected_by': payload['selected_by'],
        'selected_numbers': payload['selected_numbers'],
        'turn_number': payload['turn_number'],
    }


def build_turn_changed_event(payload: dict) -> dict:
    return {
        'type': 'turn_changed',
        'current_turn': payload.get('current_turn'),
    }


def build_progress_updated_event(payload: dict) -> dict:
    return {
        'type': 'progress_updated',
        'players': payload.get('player_progress', []),
    }


def build_game_over_event(payload: dict) -> dict:
    return {
        'type': 'game_over',
        'winner_ids': [w['id'] for w in payload.get('winners', [])],
        'winners': payload.get('winners', []),
        'is_tie': payload.get('is_tie', False),
    }


def build_error_event(code: str, message: str) -> dict:
    return {
        'type': 'error',
        'error': {
            'code': code,
            'message': message,
        }
    }


def build_connection_status_event(player_id: str, is_connected: bool) -> dict:
    return {
        'type': 'connection_status',
        'player_id': str(player_id),
        'is_connected': is_connected,
    }


def build_pong_event() -> dict:
    import time
    return {
        'type': 'pong',
        'timestamp': int(time.time() * 1000),
    }
