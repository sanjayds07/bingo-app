"""
WebSocket Consumer Tests using Channels WebsocketCommunicator.
"""

import pytest
from channels.routing import URLRouter
from channels.testing import WebsocketCommunicator
from django.test import TestCase
from django.utils import timezone

from accounts.authentication import generate_guest_token
from rooms.models import GameRoom, Player
from games.models import GameSession, PlayerBoard
from realtime.consumers import GameConsumer
from realtime.routing import websocket_urlpatterns


class TestGameConsumer(TestCase):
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
