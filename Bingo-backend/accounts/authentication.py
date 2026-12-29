"""
Guest Token Authentication for the Bingo Backend.

Guest tokens are HMAC-SHA256 signed strings with the format:
    {player_id}:{timestamp}:{base64_hmac_signature}

After signature verification, authentication checks the stored token hash.
The player's identity is embedded in the token and cryptographically verified.
"""

import base64
import hashlib
import hmac
import logging
import time

from django.conf import settings
from rest_framework.authentication import BaseAuthentication

logger = logging.getLogger('bingo')

SEPARATOR = ':'


def _get_secret() -> bytes:
    secret = settings.BINGO_SETTINGS.get('GUEST_TOKEN_SECRET', settings.SECRET_KEY)
    return secret.encode('utf-8')


def generate_guest_token(player_id: str) -> str:
    """
    Generate a signed guest token for the given player_id.

    Format: {player_id}:{timestamp}:{signature_b64}
    """
    timestamp = str(int(time.time()))
    payload = f'{player_id}{SEPARATOR}{timestamp}'
    signature = hmac.new(_get_secret(), payload.encode('utf-8'), hashlib.sha256).digest()
    signature_b64 = base64.urlsafe_b64encode(signature).decode('utf-8')
    return f'{payload}{SEPARATOR}{signature_b64}'


def verify_guest_token(token: str) -> str | None:
    """
    Verify a guest token and return the player_id if valid, else None.

    Checks:
    - Correct structure (3 parts)
    - Valid HMAC signature
    - Token not expired
    """
    try:
        parts = token.split(SEPARATOR, 2)
        if len(parts) != 3:
            return None

        player_id, timestamp_str, signature_b64 = parts

        # Rebuild and verify HMAC
        payload = f'{player_id}{SEPARATOR}{timestamp_str}'
        expected_sig = hmac.new(_get_secret(), payload.encode('utf-8'), hashlib.sha256).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode('utf-8')

        if not hmac.compare_digest(signature_b64, expected_b64):
            logger.warning('[Auth] Guest token signature mismatch for player_id=%s', player_id)
            return None

        # Check expiry
        expiry = settings.BINGO_SETTINGS.get('GUEST_TOKEN_EXPIRY_SECONDS', 604800)
        token_age = int(time.time()) - int(timestamp_str)
        if not 0 <= token_age <= expiry:
            logger.warning('[Auth] Expired guest token for player_id=%s, age=%ds', player_id, token_age)
            return None

        return player_id

    except Exception as exc:
        logger.warning('[Auth] Token verification error: %s', exc)
        return None


def token_matches(player, token):
    return bool(player and player.guest_token_hash and hmac.compare_digest(
        player.guest_token_hash, hashlib.sha256(token.encode()).hexdigest()
    ))


class GuestUser:
    """
    Lightweight user object attached to request.user for guest players.
    Implements the minimum interface required by DRF.
    """

    def __init__(self, player_id: str, player=None):
        self.player_id = player_id
        self._player = player
        self.is_authenticated = True
        self.is_anonymous = False
        self.is_staff = False
        self.is_superuser = False

    @property
    def pk(self):
        return self.player_id

    @property
    def id(self):
        return self.player_id

    @property
    def player(self):
        """Lazy-loaded Player model instance."""
        if self._player is None:
            from rooms.models import Player
            try:
                self._player = Player.objects.get(id=self.player_id)
            except Player.DoesNotExist:
                self._player = None
        return self._player

    def __str__(self):
        return f'GuestUser({self.player_id})'


class GuestTokenAuthentication(BaseAuthentication):
    """
    DRF authentication class for guest tokens.

    Reads the 'Authorization: GuestToken <token>' header.
    Also supports 'Authorization: Bearer <jwt>' — falls through to JWT auth.
    """

    KEYWORD = 'GuestToken'

    def authenticate(self, request):
        auth_header = request.META.get('HTTP_AUTHORIZATION', '')

        if not auth_header.startswith(self.KEYWORD + ' '):
            return None  # Not a guest token — let JWT auth try next

        token = auth_header[len(self.KEYWORD) + 1:].strip()
        if not token:
            return None

        player_id = verify_guest_token(token)
        if not player_id:
            return None

        user = GuestUser(player_id=player_id)
        if not token_matches(user.player, token):
            return None
        return (user, token)

    def authenticate_header(self, request):
        return f'{self.KEYWORD} realm="bingo"'
