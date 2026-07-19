"""
Unit tests for the Turn Management Service.
"""

from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from rooms.models import GameRoom, Player
from games.models import GameSession
from games.services.turn_service import (
    get_ordered_players,
    get_next_player,
    get_initial_player,
)


class TestTurnService(TestCase):
    def setUp(self):
        # Create a room
        self.room = GameRoom.objects.create(room_code='TURNTST')
        
        # Create players in specific join order
        self.p1 = Player.objects.create(
            room=self.room,
            display_name='Alice',
            is_host=True,
            is_connected=True,
            turn_order=0,
        )
        self.p2 = Player.objects.create(
            room=self.room,
            display_name='Bob',
            is_host=False,
            is_connected=True,
            turn_order=1,
        )
        self.p3 = Player.objects.create(
            room=self.room,
            display_name='Charlie',
            is_host=False,
            is_connected=True,
            turn_order=2,
        )

        # Create a game session
        self.game = GameSession.objects.create(
            room=self.room,
            status=GameSession.Status.ACTIVE,
            current_turn_player=self.p1,
        )

    def test_get_ordered_players(self):
        players = get_ordered_players(self.game)
        self.assertEqual(len(players), 3)
        self.assertEqual(players[0].id, self.p1.id)
        self.assertEqual(players[1].id, self.p2.id)
        self.assertEqual(players[2].id, self.p3.id)

    def test_get_initial_player(self):
        initial = get_initial_player(self.game)
        self.assertEqual(initial.id, self.p1.id)

    def test_get_next_player_standard_rotation(self):
        # From p1 (Alice) to p2 (Bob)
        next_p = get_next_player(self.game, self.p1)
        self.assertEqual(next_p.id, self.p2.id)

        # From p2 (Bob) to p3 (Charlie)
        next_p = get_next_player(self.game, self.p2)
        self.assertEqual(next_p.id, self.p3.id)

        # From p3 (Charlie) back to p1 (Alice) - circular rotation
        next_p = get_next_player(self.game, self.p3)
        self.assertEqual(next_p.id, self.p1.id)

    def test_get_next_player_skips_disconnected_past_timeout(self):
        # Alice is current. Bob (p2) disconnects 60 seconds ago (past 30s timeout)
        self.p2.is_connected = False
        self.p2.last_seen_at = timezone.now() - timedelta(seconds=60)
        self.p2.save()

        # Next player should skip Bob and go straight to Charlie
        next_p = get_next_player(self.game, self.p1)
        self.assertEqual(next_p.id, self.p3.id)

    def test_get_next_player_grace_period_not_skipped(self):
        # Alice is current. Bob (p2) disconnects only 5 seconds ago (within 30s grace period)
        self.p2.is_connected = False
        self.p2.last_seen_at = timezone.now() - timedelta(seconds=5)
        self.p2.save()

        # Next player should NOT skip Bob because he's still in the grace period
        next_p = get_next_player(self.game, self.p1)
        self.assertEqual(next_p.id, self.p2.id)

    def test_get_next_player_all_disconnected_fallback(self):
        # Everyone is disconnected past timeout
        self.p1.is_connected = False
        self.p1.last_seen_at = timezone.now() - timedelta(seconds=60)
        self.p1.save()

        self.p2.is_connected = False
        self.p2.last_seen_at = timezone.now() - timedelta(seconds=60)
        self.p2.save()

        self.p3.is_connected = False
        self.p3.last_seen_at = timezone.now() - timedelta(seconds=60)
        self.p3.save()

        # Next player from p1 should fallback to p1 to avoid infinite loop
        next_p = get_next_player(self.game, self.p1)
        self.assertEqual(next_p.id, self.p1.id)
