"""
WebSocket Consumer Tests using Channels WebsocketCommunicator.
"""

import pytest
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase
from django.utils import timezone

from accounts.authentication import generate_guest_token
from rooms.models import GameRoom, Player
from games.models import GameSession, PlayerBoard
from realtime.consumers import GameConsumer
from realtime.routing import websocket_urlpatterns


class TestGameConsumer(TransactionTestCase):
    def setUp(self):
        # Create a room
        self.room = GameRoom.objects.create(room_code='COMTST')
        
        # Create a host player
        self.host = Player.objects.create(
            room=self.room,
            display_name='HostAlice',
            is_host=True,
            is_connected=True,
            turn_order=0,
        )
        self.host_token = generate_guest_token(str(self.host.id))
        # Let's save the correct guest_token_hash
        import hashlib
        self.host.guest_token_hash = hashlib.sha256(self.host_token.encode('utf-8')).hexdigest()
        self.host.save()

        # Create a second player
        self.player2 = Player.objects.create(
            room=self.room,
            display_name='Bob',
            is_host=False,
            is_connected=True,
            turn_order=1,
        )
        self.player2_token = generate_guest_token(str(self.player2.id))
        self.player2.guest_token_hash = hashlib.sha256(self.player2_token.encode('utf-8')).hexdigest()
        self.player2.save()

        # Build application router for Channels testing
        self.application = URLRouter(websocket_urlpatterns)

    @pytest.mark.asyncio
    async def test_connect_unauthenticated(self):
        # No token in query string
        communicator = WebsocketCommunicator(
            self.application,
            f'/ws/games/{self.room.room_code}/'
        )
        connected, subprotocol = await communicator.connect()
        assert not connected
        await communicator.disconnect()

    @pytest.mark.asyncio
    async def test_connect_invalid_token(self):
        # Bad token in query string
        communicator = WebsocketCommunicator(
            self.application,
            f'/ws/games/{self.room.room_code}/?token=badtoken_123456_sig'
        )
        connected, subprotocol = await communicator.connect()
        assert not connected
        await communicator.disconnect()

    @pytest.mark.asyncio
    async def test_connect_authenticated_success(self):
        # Host connects with valid token
        communicator = WebsocketCommunicator(
            self.application,
            f'/ws/games/{self.room.room_code}/?token={self.host_token}'
        )
        connected, subprotocol = await communicator.connect()
        assert connected

        # On connection, it should send the initial game state or error if no active game
        # Since no active game is created, it will not send a game_state event but standard connection works
        await communicator.disconnect()

    @pytest.mark.asyncio
    async def test_reconnect_without_trailing_slash(self):
        ws = WebsocketCommunicator(
            self.application,
            f'/ws/games/{self.room.room_code.lower()}?token={self.host_token}'
        )
        assert (await ws.connect(timeout=5))[0]
        event = await ws.receive_json_from(timeout=5)
        assert event['payload']['room']['code'] == self.room.room_code
        await ws.disconnect()

    @pytest.mark.asyncio
    async def test_ping_pong(self):
        communicator = WebsocketCommunicator(
            self.application,
            f'/ws/games/{self.room.room_code}/?token={self.host_token}'
        )
        connected, _ = await communicator.connect()
        assert connected

        # Consume the ROOM_UPDATED event first
        res_room = await communicator.receive_json_from()
        assert res_room['type'] == 'ROOM_UPDATED'

        # Consume the connection_status broadcast event
        res_conn = await communicator.receive_json_from()
        assert res_conn['type'] == 'connection_status'

        # Send ping
        await communicator.send_json_to({'type': 'ping'})
        
        # Receive pong
        response = await communicator.receive_json_from()
        assert response['type'] == 'pong'
        assert 'timestamp' in response

        await communicator.disconnect()

    @pytest.mark.asyncio
    async def test_invalid_message_type(self):
        communicator = WebsocketCommunicator(
            self.application,
            f'/ws/games/{self.room.room_code}/?token={self.host_token}'
        )
        connected, _ = await communicator.connect()
        assert connected

        # Consume the ROOM_UPDATED event first
        res_room = await communicator.receive_json_from()
        assert res_room['type'] == 'ROOM_UPDATED'

        # Consume the connection_status broadcast event
        res_conn = await communicator.receive_json_from()
        assert res_conn['type'] == 'connection_status'

        await communicator.send_json_to({'type': 'unknown_action'})
        response = await communicator.receive_json_from()
        assert response['type'] == 'error'
        assert response['error']['code'] == 'UNKNOWN_MESSAGE'

        await communicator.disconnect()

    async def test_bad_frames_do_not_break_session(self):
        ws = WebsocketCommunicator(self.application, f'/ws/games/{self.room.room_code}/?token={self.host_token}')
        self.assertTrue((await ws.connect())[0])
        await ws.receive_json_from()
        await ws.receive_json_from()
        for frame in [[], None, {'type': 'select_number', 'number': True}]:
            await ws.send_json_to(frame)
            self.assertEqual((await ws.receive_json_from())['type'], 'error')
        await ws.send_to(bytes_data=b'bad')
        self.assertEqual((await ws.receive_json_from())['type'], 'error')
        await ws.send_json_to({'type': 'ping'})
        self.assertEqual((await ws.receive_json_from())['type'], 'pong')
        await ws.disconnect()


@pytest.mark.django_db(transaction=True)
@pytest.mark.asyncio
async def test_live_move_only_delivers_own_grid():
    from channels.db import database_sync_to_async
    from rooms.services import create_room, join_room
    from games.services.game_service import start_game

    host = await database_sync_to_async(create_room)('Host')
    code = host['room'].room_code
    other = await database_sync_to_async(join_room)(code, 'Friend')
    await database_sync_to_async(start_game)(host['room'])
    sockets = []

    async def snapshot(ws, player):
        for _ in range(5):
            event = await ws.receive_json_from(timeout=5)
            if event['type'] == 'ROOM_UPDATED':
                room = event['payload']['room']
                visible = [key for key, board in room['boards'].items() if board['grid']]
                assert visible == [str(player.pk)]
                return room['selectedNumbers']
        pytest.fail('Missing room update')

    try:
        for entry in (host, other):
            ws = WebsocketCommunicator(URLRouter(websocket_urlpatterns),
                                       f"/ws/games/{code}/?token={entry['guest_token']}")
            assert (await ws.connect())[0]
            sockets.append(ws)
            assert await snapshot(ws, entry['player']) == []
        await sockets[0].send_json_to({'type': 'select_number', 'number': 12})
        for ws, entry in zip(sockets, (host, other)):
            assert await snapshot(ws, entry['player']) == [12]
    finally:
        for ws in sockets:
            await ws.disconnect()
