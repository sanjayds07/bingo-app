"""Custom application exceptions with standardized error codes."""

from rest_framework import status
from rest_framework.exceptions import APIException


class BingoAPIError(APIException):
    """Base class for all Bingo business logic errors."""
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'A game error occurred.'
    default_code = 'BINGO_ERROR'

    def __init__(self, code=None, message=None, status_code=None):
        self.code = code or self.default_code
        self.message = message or self.default_detail
        if status_code:
            self.status_code = status_code
        super().__init__(detail={'code': self.code, 'message': self.message})


# ── Room Errors ───────────────────────────────────────────────────────────────

class RoomNotFound(BingoAPIError):
    default_code = 'ROOM_NOT_FOUND'
    status_code = status.HTTP_404_NOT_FOUND

    def __init__(self):
        super().__init__(code='ROOM_NOT_FOUND', message='Room not found.')


class RoomFull(BingoAPIError):
    default_code = 'ROOM_FULL'

    def __init__(self):
        super().__init__(code='ROOM_FULL', message='This room is full.')


class RoomNotWaiting(BingoAPIError):
    default_code = 'GAME_ALREADY_STARTED'

    def __init__(self):
        super().__init__(code='GAME_ALREADY_STARTED', message='This game has already started.')


class NotRoomHost(BingoAPIError):
    default_code = 'NOT_ROOM_HOST'
    status_code = status.HTTP_403_FORBIDDEN

    def __init__(self):
        super().__init__(code='NOT_ROOM_HOST', message='Only the host can perform this action.')


class DuplicatePlayerName(BingoAPIError):
    default_code = 'DUPLICATE_NAME'

    def __init__(self):
        super().__init__(code='DUPLICATE_NAME', message='This display name is already taken in this room.')


class InsufficientPlayers(BingoAPIError):
    default_code = 'INSUFFICIENT_PLAYERS'

    def __init__(self, min_required: int):
        super().__init__(
            code='INSUFFICIENT_PLAYERS',
            message=f'At least {min_required} players are required to start.'
        )


# ── Game Errors ───────────────────────────────────────────────────────────────

class GameNotFound(BingoAPIError):
    default_code = 'GAME_NOT_FOUND'
    status_code = status.HTTP_404_NOT_FOUND

    def __init__(self):
        super().__init__(code='GAME_NOT_FOUND', message='Game session not found.')


class GameNotActive(BingoAPIError):
    default_code = 'GAME_NOT_ACTIVE'

    def __init__(self):
        super().__init__(code='GAME_NOT_ACTIVE', message='The game is not currently active.')


class GameAlreadyCompleted(BingoAPIError):
    default_code = 'GAME_ALREADY_COMPLETED'

    def __init__(self):
        super().__init__(code='GAME_ALREADY_COMPLETED', message='This game has already been completed.')


class NotYourTurn(BingoAPIError):
    default_code = 'NOT_YOUR_TURN'

    def __init__(self):
        super().__init__(code='NOT_YOUR_TURN', message='Please wait for your turn.')


class InvalidNumber(BingoAPIError):
    default_code = 'INVALID_NUMBER'

    def __init__(self):
        super().__init__(code='INVALID_NUMBER', message='Number must be between 1 and 25.')


class NumberAlreadySelected(BingoAPIError):
    default_code = 'NUMBER_ALREADY_SELECTED'

    def __init__(self):
        super().__init__(code='NUMBER_ALREADY_SELECTED', message='This number has already been called.')


class PlayerNotInRoom(BingoAPIError):
    default_code = 'PLAYER_NOT_IN_ROOM'
    status_code = status.HTTP_403_FORBIDDEN

    def __init__(self):
        super().__init__(code='PLAYER_NOT_IN_ROOM', message='You are not a member of this room.')


class Unauthorized(BingoAPIError):
    default_code = 'UNAUTHORIZED'
    status_code = status.HTTP_401_UNAUTHORIZED

    def __init__(self, message='Authentication required.'):
        super().__init__(code='UNAUTHORIZED', message=message)
