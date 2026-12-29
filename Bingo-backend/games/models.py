"""
Games app models.

GameSession:  One game instance within a room (rematch = new session).
PlayerBoard:  Each player's unique 5×5 board for one game.
GameMove:     Immutable record of each number selected.
GameResult:   Winner/loser result per player per game.
"""

import uuid

from django.db import models

from rooms.models import GameRoom, Player


class GameSession(models.Model):
    """
    One game session within a room.
    A room can have multiple sequential sessions (rematches).
    """

    class Status(models.TextChoices):
        WAITING = 'WAITING', 'Waiting'
        ACTIVE = 'ACTIVE', 'Active'
        COMPLETED = 'COMPLETED', 'Completed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room = models.ForeignKey(
        GameRoom,
        on_delete=models.CASCADE,
        related_name='game_sessions',
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True,
    )
    current_turn_player = models.ForeignKey(
        Player,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='current_turn_games',
    )
    turn_number = models.PositiveIntegerField(default=0)
    # Ordered list of selected numbers as they were called
    selected_numbers = models.JSONField(default=list)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'bingo_game_sessions'
        constraints = [
            models.UniqueConstraint(fields=['room'], condition=models.Q(status='ACTIVE'),
                                    name='one_active_game_per_room'),
        ]
        ordering = ['-started_at']

    def __str__(self):
        return f'GameSession({self.room.room_code}, {self.status}, turn={self.turn_number})'

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    @property
    def is_completed(self):
        return self.status == self.Status.COMPLETED


class PlayerBoard(models.Model):
    """
    A player's unique randomized 5×5 Bingo board for one game session.
    """

    # All 12 valid line identifiers
    VALID_LINES = [
        'ROW_0', 'ROW_1', 'ROW_2', 'ROW_3', 'ROW_4',
        'COL_0', 'COL_1', 'COL_2', 'COL_3', 'COL_4',
        'DIAG_MAIN', 'DIAG_ANTI',
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    game = models.ForeignKey(
        GameSession,
        on_delete=models.CASCADE,
        related_name='player_boards',
    )
    player = models.ForeignKey(
        Player,
        on_delete=models.CASCADE,
        related_name='boards',
    )
    # 5×5 matrix stored as [[int, ...], ...]
    board_data = models.JSONField()
    # Numbers marked on this board
    marked_numbers = models.JSONField(default=list)
    # Completed line identifiers e.g. ["ROW_0", "DIAG_MAIN"]
    completed_lines = models.JSONField(default=list)
    # "B", "BI", "BIN", "BING", "BINGO" or ""
    bingo_progress = models.CharField(max_length=5, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'bingo_player_boards'
        constraints = [
            models.UniqueConstraint(
                fields=['game', 'player'],
                name='unique_board_per_player_per_game',
            )
        ]

    def __str__(self):
        return f'Board({self.player.display_name}, game={self.game.id})'

    @property
    def bingo_count(self):
        return len(self.completed_lines)

    @property
    def has_bingo(self):
        return self.bingo_count >= 5


class GameMove(models.Model):
    """
    Immutable record of each number selection event in a game.
    Provides full audit trail and prevents duplicate selections.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    game = models.ForeignKey(
        GameSession,
        on_delete=models.CASCADE,
        related_name='moves',
    )
    player = models.ForeignKey(
        Player,
        on_delete=models.CASCADE,
        related_name='moves',
    )
    selected_number = models.PositiveSmallIntegerField()
    turn_number = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'bingo_game_moves'
        ordering = ['turn_number']
        constraints = [
            # Each number can only be selected once per game
            models.UniqueConstraint(
                fields=['game', 'selected_number'],
                name='unique_number_per_game',
            ),
            # Each turn number is unique per game
            models.UniqueConstraint(
                fields=['game', 'turn_number'],
                name='unique_turn_per_game',
            ),
        ]

    def __str__(self):
        return f'Move(game={self.game.id}, num={self.selected_number}, turn={self.turn_number})'


class GameResult(models.Model):
    """
    Result record per player per game.
    Supports multiple winners (tie scenario).
    """

    class ResultType(models.TextChoices):
        WINNER = 'WINNER', 'Winner'
        TIED_WINNER = 'TIED_WINNER', 'Tied Winner'
        LOSER = 'LOSER', 'Loser'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    game = models.ForeignKey(
        GameSession,
        on_delete=models.CASCADE,
        related_name='results',
    )
    player = models.ForeignKey(
        Player,
        on_delete=models.CASCADE,
        related_name='game_results',
    )
    result_type = models.CharField(
        max_length=12,
        choices=ResultType.choices,
    )
    position = models.PositiveSmallIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'bingo_game_results'
        constraints = [
            models.UniqueConstraint(
                fields=['game', 'player'],
                name='unique_result_per_player_per_game',
            )
        ]

    def __str__(self):
        return f'Result({self.player.display_name}, {self.result_type}, game={self.game.id})'
