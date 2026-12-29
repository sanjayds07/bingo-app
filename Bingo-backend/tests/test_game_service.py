"""
Integration tests for the core game service:
number selection, turn validation, winner detection, tie handling.
"""

from django.test import TestCase
from rest_framework.test import APIClient

from rooms.models import GameRoom, Player
from games.models import GameSession, PlayerBoard, GameResult
from games.services.game_service import start_game, select_number, get_game_state


class GameServiceTestBase(TestCase):
    """Base class that sets up a 2-player room and starts a game."""

    def setUp(self):
        self.client = APIClient()
        # Create room
        host_resp = self.client.post('/api/rooms/create/', {'display_name': 'Host'}, format='json')
        self.room_code = host_resp.json()['room_code']
        self.host_token = host_resp.json()['guest_token']

        player_resp = self.client.post('/api/rooms/join/', {
            'room_code': self.room_code, 'display_name': 'Player2'
        }, format='json')
        self.player2_token = player_resp.json()['guest_token']

        # Fetch player objects
        self.room = GameRoom.objects.get(room_code=self.room_code)
        self.host_player = Player.objects.get(id=host_resp.json()['player']['id'])
        self.player2 = Player.objects.get(id=player_resp.json()['player']['id'])

        # Start game
        start_resp = self.client.post(
            f'/api/rooms/{self.room_code}/start/',
            HTTP_AUTHORIZATION=f'GuestToken {self.host_token}',
            format='json',
        )
        self.game_id = start_resp.json()['game_id']
        self.game = GameSession.objects.get(id=self.game_id)


class TestNumberSelection(GameServiceTestBase):
    def test_first_turn_player_can_select(self):
        first_player = self.game.current_turn_player
        board = PlayerBoard.objects.get(game=self.game, player=first_player)
        number = board.board_data[0][0]  # Pick any number from their board
        result = select_number(self.game_id, first_player, number)
        self.assertEqual(result['selected_number'], number)

    def test_wrong_turn_rejected(self):
        first_player = self.game.current_turn_player
        # The other player tries to go
        other = self.player2 if first_player.id == self.host_player.id else self.host_player
        board = PlayerBoard.objects.get(game=self.game, player=other)
        number = board.board_data[0][0]
        from config.errors import NotYourTurn
        with self.assertRaises(NotYourTurn):
            select_number(self.game_id, other, number)

    def test_duplicate_number_rejected(self):
        first_player = self.game.current_turn_player
        board = PlayerBoard.objects.get(game=self.game, player=first_player)
        number = board.board_data[0][0]
        select_number(self.game_id, first_player, number)

        # Second player picks same number
        self.game.refresh_from_db()
        second_player = self.game.current_turn_player
        from config.errors import NumberAlreadySelected
        with self.assertRaises(NumberAlreadySelected):
            select_number(self.game_id, second_player, number)

    def test_invalid_number_range(self):
        first_player = self.game.current_turn_player
        from config.errors import InvalidNumber
        with self.assertRaises(InvalidNumber):
            select_number(self.game_id, first_player, 0)
        with self.assertRaises(InvalidNumber):
            select_number(self.game_id, first_player, 26)

    def test_turn_advances_after_selection(self):
        first_player = self.game.current_turn_player
        board = PlayerBoard.objects.get(game=self.game, player=first_player)
        number = board.board_data[0][0]
        select_number(self.game_id, first_player, number)
        self.game.refresh_from_db()
        # Turn should have changed
        self.assertNotEqual(self.game.current_turn_player_id, first_player.id)

    def test_selected_numbers_accumulate(self):
        first = self.game.current_turn_player
        b1 = PlayerBoard.objects.get(game=self.game, player=first)
        n1 = b1.board_data[0][0]
        select_number(self.game_id, first, n1)

        self.game.refresh_from_db()
        second = self.game.current_turn_player
        b2 = PlayerBoard.objects.get(game=self.game, player=second)
        # Find a number not yet selected
        for row in b2.board_data:
            for n in row:
                if n != n1:
                    n2 = n
                    break
            else:
                continue
            break
        select_number(self.game_id, second, n2)
        self.game.refresh_from_db()
        self.assertIn(n1, self.game.selected_numbers)
        self.assertIn(n2, self.game.selected_numbers)

    def test_boards_marked_for_all_players(self):
        """When a number is selected, it marks on ALL boards."""
        first = self.game.current_turn_player
        board = PlayerBoard.objects.get(game=self.game, player=first)
        number = board.board_data[0][0]
        select_number(self.game_id, first, number)
        # Check both players' boards
        for b in PlayerBoard.objects.filter(game=self.game):
            self.assertIn(number, b.marked_numbers)


class TestWinnerDetection(GameServiceTestBase):
    def _force_win(self, winner_player):
        """
        Force a player to win by crafting a specific scenario.
        Marks 5 rows manually and calls select_number to complete the final one.
        """
        board = PlayerBoard.objects.get(game=self.game, player=winner_player)
        grid = board.board_data

        # Mark 4 rows manually (without going through game logic)
        pre_marked = []
        for row in range(4):
            pre_marked.extend(grid[row])

        board.marked_numbers = pre_marked
        board.completed_lines = [f'ROW_{i}' for i in range(4)]
        board.bingo_progress = 'BING'
        board.save()

        # Also add them to selected_numbers so validation passes
        self.game.selected_numbers = pre_marked
        # Set the last row numbers as available to select
        # We need the 5th row to complete
        last_row = grid[4]
        return last_row

    def test_winner_detected(self):
        # Force game into near-win state for host
        first_player = self.game.current_turn_player
        other = self.player2 if first_player.id == self.host_player.id else self.host_player

        board = PlayerBoard.objects.get(game=self.game, player=first_player)
        grid = board.board_data

        # Pre-mark rows 0-3
        pre_marked = [grid[r][c] for r in range(4) for c in range(5)]
        board.marked_numbers = pre_marked
        board.completed_lines = ['ROW_0', 'ROW_1', 'ROW_2', 'ROW_3']
        board.bingo_progress = 'BING'
        board.save()

        self.game.selected_numbers = pre_marked
        self.game.save()

        # Select last number in row 4 to win
        last_row_num = grid[4][0]
        result = select_number(self.game_id, first_player, last_row_num)

        self.assertTrue(result['is_completed'])
        winner_ids = [w['id'] for w in result['winners']]
        self.assertIn(str(first_player.id), winner_ids)

        # Check game status
        self.game.refresh_from_db()
        self.assertEqual(self.game.status, 'COMPLETED')

        # Check result record
        result_obj = GameResult.objects.get(game=self.game, player=first_player)
        self.assertEqual(result_obj.result_type, 'WINNER')


class TestGameState(GameServiceTestBase):
    def test_game_state_returns_own_board(self):
        state = get_game_state(self.game_id, self.host_player)
        self.assertIsNotNone(state['my_board'])
        self.assertEqual(len(state['my_board']), 5)
        self.assertEqual(len(state['my_board'][0]), 5)

    def test_game_state_hides_other_boards(self):
        state = get_game_state(self.game_id, self.host_player)
        for player_info in state['players']:
            self.assertNotIn('board_data', player_info)

    def test_game_state_shows_selected_numbers(self):
        first = self.game.current_turn_player
        board = PlayerBoard.objects.get(game=self.game, player=first)
        num = board.board_data[0][0]
        select_number(self.game_id, first, num)

        state = get_game_state(self.game_id, self.host_player)
        self.assertIn(num, state['selected_numbers'])

    def test_player_not_in_room_cannot_see_state(self):
        from config.errors import PlayerNotInRoom
        # Create an outsider player
        other_resp = self.client.post('/api/rooms/create/', {'display_name': 'Outsider'}, format='json')
        other_player = Player.objects.get(id=other_resp.json()['player']['id'])
        with self.assertRaises(PlayerNotInRoom):
            get_game_state(self.game_id, other_player)


class TestRoomIntegrity(GameServiceTestBase):
    def detail(self, token):
        return self.client.get(f'/api/rooms/{self.room_code}/',
                               HTTP_AUTHORIZATION=f'GuestToken {token}')

    def test_private_grids(self):
        for token, owner in [(self.host_token, self.host_player), (self.player2_token, self.player2)]:
            grids = self.detail(token).json()['room']['boards']
            self.assertEqual([key for key in grids if grids[key]['grid']], [str(owner.pk)])

    def test_cross_room_access_denied(self):
        from rooms.services import create_room
        self.assertEqual(self.detail(create_room('Other')['guest_token']).status_code, 403)

    def test_revoked_token(self):
        self.host_player.guest_token_hash = ''
        self.host_player.save()
        self.assertEqual(self.detail(self.host_token).status_code, 401)

    def test_no_restart_while_active(self):
        for action in ['start', 'play-again']:
            response = self.client.post(f'/api/rooms/{self.room_code}/{action}/',
                                        HTTP_AUTHORIZATION=f'GuestToken {self.host_token}')
            self.assertEqual(response.status_code, 400)
        self.assertEqual(self.room.game_sessions.count(), 1)

    def test_recover_abandoned_turn(self):
        from datetime import timedelta
        from django.utils import timezone
        from games.services.game_service import advance_disconnected_turn
        Player.objects.filter(pk=self.host_player.pk).update(
            is_connected=False, last_seen_at=timezone.now() - timedelta(hours=1))
        advance_disconnected_turn(self.room.pk)
        self.game.refresh_from_db()
        self.assertEqual(self.game.current_turn_player, self.player2)

    def test_tie_and_rematch(self):
        grid = [list(range(n, n + 5)) for n in range(1, 26, 5)]
        PlayerBoard.objects.filter(game=self.game).update(board_data=grid)
        for number in range(1, 26):
            self.game.refresh_from_db()
            result = select_number(self.game_id, self.game.current_turn_player, number)
            if result['is_completed']:
                break
        room = self.detail(self.host_token).json()['room']
        self.assertCountEqual(room['winnerIds'], [str(self.host_player.pk), str(self.player2.pk)])
        response = self.client.post(f'/api/rooms/{self.room_code}/play-again/',
                                    HTTP_AUTHORIZATION=f'GuestToken {self.host_token}')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.detail(self.host_token).json()['room']['selectedNumbers'], [])
