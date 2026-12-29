"""
Rooms app models.

GameRoom: The persistent room that persists between games.
Player:   A participant in a specific room session.
"""

import secrets
import uuid

from django.db import models
from django.utils import timezone


def generate_room_code() -> str:
    """Generate a 6-character alphanumeric room code (no I, O, 0, 1 to avoid confusion)."""
    chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return ''.join(secrets.choice(chars) for _ in range(6))


class GameRoom(models.Model):
    """
    A game room that can host multiple sequential game sessions.
    Players join a room; games are played within that room.
    """

    class Status(models.TextChoices):
        WAITING = 'WAITING', 'Waiting'
        ACTIVE = 'ACTIVE', 'Active'
        COMPLETED = 'COMPLETED', 'Completed'
        CLOSED = 'CLOSED', 'Closed'

    class GameMode(models.TextChoices):
        VS_COMPUTER = 'VS_COMPUTER', 'Player vs Computer'
        MULTIPLAYER = 'MULTIPLAYER', 'Multiplayer'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room_code = models.CharField(max_length=6, unique=True, db_index=True)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True,
    )
    game_mode = models.CharField(
        max_length=20,
        choices=GameMode.choices,
        default=GameMode.MULTIPLAYER,
        db_index=True,
    )
    min_players = models.PositiveSmallIntegerField(default=2)
    max_players = models.PositiveSmallIntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'bingo_rooms'
        ordering = ['-created_at']

    def __str__(self):
        return f'Room({self.room_code}, {self.status})'

    @property
    def host_player(self):
        return self.players.filter(is_host=True).first()

    @property
    def connected_players(self):
        return self.players.filter(is_connected=True)

    @property
    def player_count(self):
        return self.players.count()

    @property
    def is_full(self):
        return self.player_count >= self.max_players

    def save(self, *args, **kwargs):
        if not self.room_code:
            self.room_code = self._generate_unique_code()
        super().save(*args, **kwargs)

    @staticmethod
    def _generate_unique_code() -> str:
        """Generate a unique room code with collision handling."""
        for _ in range(20):  # Try up to 20 times
            code = generate_room_code()
            if not GameRoom.objects.filter(room_code=code).exists():
                return code
        raise RuntimeError('Failed to generate unique room code after 20 attempts.')


class Player(models.Model):
    """
    A player participating in a game room.
    One Player record per person per room session.
    """

    class PlayerType(models.TextChoices):
        HUMAN = 'HUMAN', 'Human'
        COMPUTER = 'COMPUTER', 'Computer'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room = models.ForeignKey(
        GameRoom,
        on_delete=models.CASCADE,
        related_name='players',
    )
    display_name = models.CharField(max_length=32)
    player_type = models.CharField(
        max_length=10,
        choices=PlayerType.choices,
        default=PlayerType.HUMAN,
    )
    # Hashed guest token — we store hash for verification, never the raw token
    guest_token_hash = models.CharField(max_length=64, blank=True, default='')
    is_host = models.BooleanField(default=False)
    is_connected = models.BooleanField(default=True)
    # Join order determines turn sequence
    turn_order = models.PositiveSmallIntegerField(default=0)
    joined_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'bingo_players'
        ordering = ['turn_order', 'joined_at']
        # A player's name must be unique within a room
        constraints = [
            models.UniqueConstraint(
                fields=['room', 'display_name'],
                name='unique_player_name_per_room',
            ),
        ]

    def __str__(self):
        return f'Player({self.display_name}, room={self.room.room_code})'

    def update_last_seen(self):
        self.last_seen_at = timezone.now()
        self.save(update_fields=['last_seen_at'])
