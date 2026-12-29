"""
Integration tests for Room and Player APIs.
Uses Django's test client with an in-memory SQLite DB.
"""

import pytest
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient


class TestCreateRoom(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_create_room_success(self):
        response = self.client.post('/api/rooms/create/', {
            'display_name': 'Sanjay'
        }, format='json')
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('room_code', data)
        self.assertIn('guest_token', data)
        self.assertEqual(data['player']['display_name'], 'Sanjay')
        self.assertTrue(data['player']['is_host'])
        # Room code should be 6 chars
        self.assertEqual(len(data['room_code']), 6)

    def test_create_room_missing_name(self):
        response = self.client.post('/api/rooms/create/', {}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_create_room_name_too_short(self):
        response = self.client.post('/api/rooms/create/', {
            'display_name': 'A'
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_room_codes_are_unique(self):
        codes = set()
        for i in range(20):
            response = self.client.post('/api/rooms/create/', {
                'display_name': f'Player{i}'
            }, format='json')
            self.assertEqual(response.status_code, 201)
            codes.add(response.json()['room_code'])
        self.assertEqual(len(codes), 20)


class TestJoinRoom(TestCase):
    def setUp(self):
        self.client = APIClient()
        # Create a room first
        resp = self.client.post('/api/rooms/create/', {
            'display_name': 'Host'
        }, format='json')
        self.room_code = resp.json()['room_code']
        self.host_token = resp.json()['guest_token']

    def test_join_room_success(self):
        response = self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'Rahul'
        }, format='json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('guest_token', data)
        self.assertFalse(data['player']['is_host'])

    def test_join_nonexistent_room(self):
        response = self.client.post('/api/rooms/join/', {
            'room_code': 'XXXXXX',
            'display_name': 'Rahul'
        }, format='json')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['error']['code'], 'ROOM_NOT_FOUND')

    def test_join_duplicate_name(self):
        self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'Rahul'
        }, format='json')
        # Try to join with same name again
        response = self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'Rahul'
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['code'], 'DUPLICATE_NAME')

    def test_join_with_case_insensitive_duplicate(self):
        self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'Rahul'
        }, format='json')
        response = self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'rahul'  # lowercase
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_join_room_after_game_started_rejected(self):
        from django.conf import settings
        # Add a second player
        self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'Player2'
        }, format='json')
        # Start game
        self.client.post(
            f'/api/rooms/{self.room_code}/start/',
            HTTP_AUTHORIZATION=f'GuestToken {self.host_token}',
            format='json'
        )
        # Try to join
        response = self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'Latecomer'
        }, format='json')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['code'], 'GAME_ALREADY_STARTED')


class TestStartGame(TestCase):
    def setUp(self):
        self.client = APIClient()
        host_resp = self.client.post('/api/rooms/create/', {
            'display_name': 'Host'
        }, format='json')
        self.room_code = host_resp.json()['room_code']
        self.host_token = host_resp.json()['guest_token']
        player_resp = self.client.post('/api/rooms/join/', {
            'room_code': self.room_code,
            'display_name': 'Player2'
        }, format='json')
        self.player_token = player_resp.json()['guest_token']

    def test_host_can_start_game(self):
        response = self.client.post(
            f'/api/rooms/{self.room_code}/start/',
            HTTP_AUTHORIZATION=f'GuestToken {self.host_token}',
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['success'])
        self.assertIn('game_id', response.json())

    def test_non_host_cannot_start_game(self):
        response = self.client.post(
            f'/api/rooms/{self.room_code}/start/',
            HTTP_AUTHORIZATION=f'GuestToken {self.player_token}',
            format='json',
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['error']['code'], 'NOT_ROOM_HOST')

    def test_start_requires_authentication(self):
        response = self.client.post(
            f'/api/rooms/{self.room_code}/start/',
            format='json',
        )
        self.assertEqual(response.status_code, 401)

    def test_cannot_start_with_one_player(self):
        # Create a room with just host
        resp = self.client.post('/api/rooms/create/', {'display_name': 'Solo'}, format='json')
        solo_token = resp.json()['guest_token']
        solo_code = resp.json()['room_code']
        response = self.client.post(
            f'/api/rooms/{solo_code}/start/',
            HTTP_AUTHORIZATION=f'GuestToken {solo_token}',
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['code'], 'INSUFFICIENT_PLAYERS')

    def test_host_leaving_transfers_lobby(self):
        url = f'/api/rooms/{self.room_code}/'
        result = self.client.post(url + 'leave/', HTTP_AUTHORIZATION=f'GuestToken {self.host_token}')
        self.assertEqual(result.status_code, 200)
        response = self.client.get(url, HTTP_AUTHORIZATION=f'GuestToken {self.player_token}')
        players = response.json()['room']['players']
        self.assertEqual(len(players), 1)
        self.assertTrue(players[0]['isHost'])
        self.assertEqual(self.client.get(url, HTTP_AUTHORIZATION=f'GuestToken {self.host_token}').status_code, 401)
