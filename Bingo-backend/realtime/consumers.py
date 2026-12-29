"""
Django Channels WebSocket Consumer for the Bingo Game.

Endpoint: /ws/games/{room_code}/

Authentication:
    Query parameter: ?token=<guest_token>
    The token is verified on connect. Unauthenticated connections are rejected.

Presence Tracking:
    Uses Redis to count active connections per player.
    is_connected is only set False when count drops to 0.
    This handles multiple-tab scenarios gracefully.

Incoming messages (from frontend):
    { "type": "select_number", "number": 14 }
    { "type": "ping" }

Outgoing events (broadcast to room group):
    number_selected, turn_changed, progress_updated,
    game_over, player_joined, player_left, error, pong
"""

import json
import logging

from channels.db import database_sync_to_async as sync_to_async
from config.errors import BingoAPIError
from accounts.authentication import token_matches
from urllib.parse import parse_qs
from time import monotonic
from channels.generic.websocket import AsyncWebsocketConsumer

from accounts.authentication import verify_guest_token
from .events import (
    build_connection_status_event,
    build_error_event,
    build_pong_event,
)

logger = logging.getLogger('bingo')

# Redis key pattern for presence tracking
PRESENCE_KEY = 'bingo:presence:{room_code}:{player_id}'
PRESENCE_TTL = 86400  # 24 hours


class GameConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for the Bingo game room.

    One consumer instance per WebSocket connection.
    Multiple tabs from the same player → multiple consumer instances.
    """

    async def connect(self):
        """
        Handle new WebSocket connection.

        1. Extract room_code from URL
        2. Authenticate via query token
        3. Verify player belongs to room
        4. Add to channel group
        5. Increment presence counter
        6. Mark player connected
        7. Send current game state
        """
        self.room_code = self.scope['url_route']['kwargs']['room_code'].upper()
        self.group_name = f'game_{self.room_code}'
        self.player = None
        self.player_id = None

        # ── Authenticate ──────────────────────────────────────────────────────
        token = self._get_token_from_scope()
        if not token:
            logger.warning('[WS] Connection rejected: no token, room=%s', self.room_code)
            await self.close(code=4001)
            return

        player_id = verify_guest_token(token)
        if not player_id:
            logger.warning('[WS] Connection rejected: invalid token, room=%s', self.room_code)
            await self.close(code=4001)
            return

        # ── Load and validate player ──────────────────────────────────────────
        player = await self._load_player(player_id)
        if not token_matches(player, token):
            logger.warning('[WS] Connection rejected: player not found, player_id=%s', player_id)
            await self.close(code=4003)
            return

        if str(player.room.room_code) != self.room_code:
            logger.warning(
                '[WS] Connection rejected: player %s not in room %s',
                player_id, self.room_code
            )
            await self.close(code=4003)
            return

        self.token = token
        self.window = monotonic()
        self.frames = 0
        self.player = player
        self.player_id = str(player.id)

        # ── Join channel group ────────────────────────────────────────────────
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # ── Presence tracking ─────────────────────────────────────────────────
        await self._increment_presence()
        await sync_to_async(self._mark_connected)(True)

        # ── Send current game state ────────────────────────────────────────────
        await self._send_current_state()

        # ── Broadcast connection status ────────────────────────────────────────
        await self.channel_layer.group_send(
            self.group_name,
            {
                'type': 'game.event',
                'event': build_connection_status_event(self.player_id, True),
            }
        )

        logger.info(
            '[WS] Connected: player=%s room=%s channel=%s',
            player.display_name, self.room_code, self.channel_name
        )

    async def disconnect(self, close_code):
        """
        Handle WebSocket disconnection.

        Decrements presence counter.
        Only marks player as disconnected if their count hits 0.
        """
        if self.player is None:
            return

        await self.channel_layer.group_discard(self.group_name, self.channel_name)

        # ── Presence tracking ─────────────────────────────────────────────────
        count = await self._decrement_presence()

        if count <= 0:
            # No more active connections for this player
            await sync_to_async(self._mark_connected)(False)

            # Broadcast disconnection
            await self.channel_layer.group_send(
                self.group_name,
                {
                    'type': 'game.event',
                    'event': build_connection_status_event(self.player_id, False),
                }
            )

            logger.info(
                '[WS] Disconnected: player=%s room=%s (all tabs closed)',
                self.player.display_name, self.room_code
            )
        else:
            logger.debug(
                '[WS] Tab closed: player=%s room=%s remaining_tabs=%d',
                self.player.display_name, self.room_code, count
            )

    async def receive(self, text_data=None, bytes_data=None):
        """
        Handle incoming WebSocket message from client.

        Supported message types:
        - select_number: player selects a number
        - ping: keep-alive
        """
        now = monotonic()
        if now - self.window >= 1:
            self.frames = 0
            self.window = now
        self.frames += 1
        if self.frames > 20:
            await self.close(code=1008)
            return
        if not verify_guest_token(self.token):
            await self.close(code=4001)
            return
        if not text_data or len(text_data) > 2048:
            await self._send_error('INVALID_JSON', 'Send a small JSON object.')
            return
        try:
            data = json.loads(text_data)
            if not isinstance(data, dict):
                raise TypeError
        except (ValueError, TypeError, RecursionError):
            await self._send_error('INVALID_JSON', 'Invalid JSON message.')
            return

        msg_type = data.get('type')

        if msg_type == 'ping':
            if not await sync_to_async(self._heartbeat)():
                await self.close(code=4003)
                return
            await self._send_json(build_pong_event())
            return

        if msg_type == 'select_number':
            await self._handle_select_number(data)
            return

        await self._send_error('UNKNOWN_MESSAGE', f'Unknown message type: {msg_type}')

    async def _handle_select_number(self, data: dict):
        """Handle a select_number message from the client."""
        if not self.player:
            await self._send_error('UNAUTHORIZED', 'Not authenticated.')
            return

        number = data.get('number')
        if type(number) is not int or not (1 <= number <= 25):
            await self._send_error('INVALID_NUMBER', 'Number must be between 1 and 25.')
            return

        # Get the active game for this room
        game = await sync_to_async(self._get_active_game)()
        if not game:
            await self._send_error('GAME_NOT_ACTIVE', 'No active game in this room.')
            return

        # Call the service (runs in a thread pool to avoid blocking event loop)
        try:
            await sync_to_async(self._select_number_sync)(str(game.id), number)
        except BingoAPIError as exc:
            # Business logic errors → send to this player only
            error_code = getattr(exc, 'default_code', 'GAME_ERROR')
            error_msg = str(getattr(exc, 'message', exc))
            await self._send_error(error_code, error_msg)
            logger.debug(
                '[WS] select_number rejected: player=%s number=%s error=%s',
                self.player.display_name, number, error_code
            )

        except Exception:
            logger.exception('Move failed in room %s', self.room_code)
            await self._send_error('GAME_ERROR', 'Move failed. Please retry.')

    def _heartbeat(self):
        from games.services.game_service import advance_disconnected_turn
        player = self.player.__class__.objects.filter(pk=self.player_id).first()
        if not token_matches(player, self.token):
            return False
        if self.player.room.game_mode == 'VS_COMPUTER':
            # Resume a missed bot move after a server restart.
            from games.services.game_service import get_active_game
            from games.services.computer_player_service import trigger_computer_move_async
            game = get_active_game(self.player.room)
            if game and game.current_turn_player_id != player.pk:
                trigger_computer_move_async(str(game.pk))
        else:
            advance_disconnected_turn(player.room_id)
        return True

    def _select_number_sync(self, game_id: str, number: int):
        """Synchronous wrapper — runs in thread pool via sync_to_async."""
        from games.services.game_service import select_number
        # Refresh player from DB to get latest state
        player = self.player.__class__.objects.get(id=self.player_id)
        if not token_matches(player, self.token):
            raise BingoAPIError('UNAUTHORIZED', 'Your session has ended.')
        select_number(game_id, player, number)

    def _get_active_game(self):
        """Get the active game for this room."""
        from games.services.game_service import get_active_game
        from rooms.models import GameRoom
        try:
            room = GameRoom.objects.get(room_code=self.room_code)
            return get_active_game(room)
        except Exception:
            return None

    # ── Channel Layer Event Handlers ──────────────────────────────────────────

    async def room_refresh(self, event):
        await self._send_current_state()

    async def game_event(self, event):
        """
        Receive an event from the channel group and forward to WebSocket.
        All room-wide broadcasts arrive here.
        """
        await self._send_json(event['event'])

    # ── Presence Helpers ──────────────────────────────────────────────────────

    async def _increment_presence(self) -> int:
        """Increment Redis presence counter. Returns new count."""
        key = PRESENCE_KEY.format(room_code=self.room_code, player_id=self.player_id)
        try:
            from django.core.cache import cache
            await sync_to_async(cache.add)(key, 0, PRESENCE_TTL)
            count = await sync_to_async(cache.incr)(key)
            await sync_to_async(cache.touch)(key, PRESENCE_TTL)
            return count
        except Exception as exc:
            logger.warning('[WS] Presence increment failed: %s', exc)
            return 1

    async def _decrement_presence(self) -> int:
        """Decrement Redis presence counter. Returns new count (min 0)."""
        key = PRESENCE_KEY.format(room_code=self.room_code, player_id=self.player_id)
        try:
            from django.core.cache import cache
            return max(0, await sync_to_async(cache.decr)(key))
        except Exception as exc:
            logger.warning('[WS] Presence decrement failed: %s', exc)
            return 0

    def _mark_connected(self, connected: bool):
        """Update player connection status in DB."""
        from rooms.services import mark_player_connected
        # Re-fetch player to avoid stale object
        from rooms.models import Player
        try:
            player = Player.objects.get(id=self.player_id)
            mark_player_connected(player, connected)
        except Exception as exc:
            logger.warning('[WS] mark_connected failed: %s', exc)

    # ── State Restoration ─────────────────────────────────────────────────────

    async def _send_current_state(self):
        """Send the current game/lobby state to the connecting player."""
        try:
            serialized = await sync_to_async(self._snapshot)()
            if serialized is None:
                await self.close(code=4003)
                return
            await self._send_json({'type': 'ROOM_UPDATED', 'payload': {'room': serialized}})
        except Exception:
            logger.exception('Snapshot failed for room %s', self.room_code)
            await self.close(code=1011)

    def _snapshot(self):
        """Load membership and state in a single database worker call."""
        from rooms.models import Player
        from rooms.services import serialize_game_room
        player = Player.objects.select_related('room').filter(pk=self.player_id).first()
        if not verify_guest_token(self.token) or not token_matches(player, self.token):
            return None
        return serialize_game_room(player.room, self.player_id)

    def _get_token_from_scope(self) -> str | None:
        """Extract guest token from WebSocket query string."""
        query = self.scope.get('query_string', b'').decode('ascii', errors='replace')
        return parse_qs(query).get('token', [None])[0]

    async def _load_player(self, player_id: str):
        """Load player from DB asynchronously."""
        from rooms.models import Player
        try:
            return await sync_to_async(
                Player.objects.select_related('room').get
            )(id=player_id)
        except Player.DoesNotExist:
            return None

    async def _send_json(self, data: dict):
        """Send a JSON message to this WebSocket client."""
        try:
            await self.send(text_data=json.dumps(data))
        except Exception as exc:
            logger.warning('[WS] Send failed: %s', exc)

    async def _send_error(self, code: str, message: str):
        """Send an error message to this client only (not broadcast)."""
        await self._send_json(build_error_event(code, message))
