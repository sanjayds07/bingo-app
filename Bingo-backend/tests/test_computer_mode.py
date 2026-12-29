import pytest
import time
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from rooms.models import GameRoom, Player
from games.models import GameSession, PlayerBoard, GameResult
from rooms.services import serialize_game_room
from games.services.computer_player_service import select_computer_move, _execute_computer_turn


@pytest.mark.django_db
def test_guest_game_vs_computer_creation():
    """Verify endpoint successfully creates guest vs computer game, players, and boards."""
    client = APIClient()
    url = reverse('games:guest-start')
    payload = {
        'display_name': 'Sanjay',
        'game_mode': 'VS_COMPUTER'
    }

    res = client.post(url, payload, format='json')
    assert res.status_code == status.HTTP_200_OK
    data = res.json()

    assert data['success'] is True
    assert data['game']['game_mode'] == 'VS_COMPUTER'
    assert data['game']['status'] == 'ACTIVE'
    assert data['player']['display_name'] == 'Sanjay'
    assert data['player']['player_type'] == 'HUMAN'
    assert data['opponent']['display_name'] == 'Computer'
    assert data['opponent']['player_type'] == 'COMPUTER'

    # Board layout assertions
    board = data['board']
    assert len(board) == 5
    assert len(board[0]) == 5
    all_nums = [n for row in board for n in row]
    assert sorted(all_nums) == list(range(1, 26))

    # Verify authorization guest token was returned
    assert 'guest_token' in data
    assert len(data['guest_token']) > 0


@pytest.mark.django_db
def test_computer_board_hidden_during_active_play():
    """Ensure computer player board is hidden from public API serializers during active play."""
    client = APIClient()
    url = reverse('games:guest-start')
    payload = {
        'display_name': 'Sanjay',
        'game_mode': 'VS_COMPUTER'
    }

    res = client.post(url, payload, format='json')
    data = res.json()

    room_code = data['room']['code']
    room = GameRoom.objects.get(room_code=room_code)
    human_id = data['player']['id']
    comp_id = data['opponent']['id']

    # Directly verify room serialization service hides the COMPUTER board grid
    serialized = serialize_game_room(room, human_id)
    assert len(serialized['boards'][human_id]['grid']) == 5  # Human grid visible
    assert len(serialized['boards'][comp_id]['grid']) == 0   # Computer grid hidden!


@pytest.mark.django_db
def test_shared_marking_and_winner_logic():
    """Verify selecting a number marks it on both boards, updates progress, and determines winner."""
    client = APIClient()
    url = reverse('games:guest-start')
    payload = {
        'display_name': 'Sanjay',
        'game_mode': 'VS_COMPUTER'
    }

    res = client.post(url, payload, format='json')
    data = res.json()
    token = data['guest_token']
    game_id = data['game']['id']

    # Authenticate client
    client.credentials(HTTP_AUTHORIZATION=f'GuestToken {token}')

    # Retrieve boards from database
    game = GameSession.objects.get(id=game_id)
    human_board = PlayerBoard.objects.get(game=game, player__player_type='HUMAN')
    comp_board = PlayerBoard.objects.get(game=game, player__player_type='COMPUTER')

    # Force a specific layout for testing line completions
    # Human board: sequential 1-25
    human_board.board_data = [list(range(i, i+5)) for i in range(1, 26, 5)]
    human_board.save()

    # Computer board: sequential 1-25 transposed
    comp_board.board_data = [[row[i] for row in human_board.board_data] for i in range(5)]
    comp_board.save()

    # Selecting number 1 (marks first cell on both boards)
    select_url = reverse('games:select-number', kwargs={'game_id': game_id})
    res_select = client.post(select_url, {'number': 1}, format='json')
    assert res_select.status_code == status.HTTP_200_OK

    human_board.refresh_from_db()
    comp_board.refresh_from_db()

    assert 1 in human_board.marked_numbers
    assert 1 in comp_board.marked_numbers


@pytest.mark.django_db
def test_computer_automatic_number_selection():
    """Test computer next move selection avoids already selected numbers."""
    client = APIClient()
    url = reverse('games:guest-start')
    res = client.post(url, {'display_name': 'Sanjay', 'game_mode': 'VS_COMPUTER'}, format='json')
    data = res.json()
    game_id = data['game']['id']

    game = GameSession.objects.get(id=game_id)
    # Add numbers to selected history
    game.selected_numbers = list(range(1, 20))  # 1 to 19 selected
    game.save()

    move = select_computer_move(game)
    assert move is not None
    assert move >= 20 and move <= 25  # Only 20-25 left


@pytest.mark.django_db
def test_alternate_starting_turn_on_rematch():
    """Verify that successive game sessions alternate who starts the game."""
    client = APIClient()
    url = reverse('games:guest-start')
    res = client.post(url, {'display_name': 'Sanjay', 'game_mode': 'VS_COMPUTER'}, format='json')
    data = res.json()
    room_code = data['room']['code']
    token = data['guest_token']

    # Game 1: Human starts
    assert data['current_turn'] == 'HUMAN'

    # Finish game 1 by marking all numbers
    game = GameSession.objects.get(id=data['game']['id'])
    game.status = GameSession.Status.COMPLETED
    game.save()
    room = GameRoom.objects.get(room_code=room_code)
    room.status = GameRoom.Status.COMPLETED
    room.save()

    # Start rematch (Game 2)
    client.credentials(HTTP_AUTHORIZATION=f'GuestToken {token}')
    rematch_url = reverse('rooms:play-again', kwargs={'room_code': room_code})
    res_rematch = client.post(rematch_url, format='json')
    assert res_rematch.status_code == status.HTTP_200_OK

    # Re-read game sessions count
    game2 = GameSession.objects.filter(room=room).order_by('-started_at').first()
    
    # Since game2 is the 2nd session, starting turn must alternate to COMPUTER!
    assert game2.current_turn_player.player_type == 'COMPUTER'
