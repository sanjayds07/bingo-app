"""Run against a disposable local Bingo instance with python tests/live_game.py."""
import json
import re
import sys
from contextlib import ExitStack
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from websockets.sync.client import connect

BASE = 'http://127.0.0.1:' + (sys.argv[1] if len(sys.argv) > 1 else '8000')


def api(path, data=None, player=None, expected=200):
    headers = {'Content-Type': 'application/json'}
    if player:
        headers['Authorization'] = 'GuestToken ' + player['guest_token']
    body = json.dumps(data).encode() if data is not None else None
    try:
        result = urlopen(Request(BASE + '/api/' + path, body, headers), timeout=15)
    except HTTPError as exc:
        result = exc
    with result:
        assert result.status == expected, (path, result.status, result.read()[:250])
        return json.load(result)


def update(socket, player, count):
    while True:
        event = json.loads(socket.recv(timeout=15))
        assert event['type'] != 'error', event
        if event['type'] != 'ROOM_UPDATED':
            continue
        room = event['payload']['room']
        numbers = room['selectedNumbers']
        if room['status'] == 'WAITING' or len(numbers) < count:
            continue
        assert len(numbers) == len(set(numbers)) == count
        visible = {k for k, b in room['boards'].items() if b['grid']}
        assert visible == {player['player']['id']}
        cells = [c for row in room['boards'][player['player']['id']]['grid'] for c in row]
        assert sorted(c['value'] for c in cells) == list(range(1, 26))
        assert {c['value'] for c in cells if c['isMarked']} == set(numbers)
        return room


def play(computer):
    if computer:
        host = api('games/guest/start/', dict(display_name='Solo', game_mode='VS_COMPUTER'))
        players = [host]
    else:
        host = api('rooms/create/', dict(display_name='Alpha'), expected=201)
        players = [host, api('rooms/join/', dict(room_code=host['room_code'], display_name='Beta'))]
    code = host['room']['code']
    path = f'rooms/{code}/'
    with ExitStack() as stack:
        def open_socket(player):
            url = BASE.replace('http:', 'ws:') + f'/ws/games/{code}/?token=' + player['guest_token']
            return stack.enter_context(connect(url, origin=BASE, proxy=None, open_timeout=10))

        sockets = [open_socket(p) for p in players]
        if not computer:
            api(path + 'start/', {}, players[1], 403)
            game = api(path + 'start/', {}, host)['game_id']
        else:
            game = host['game']['id']
        ids = [p['player']['id'] for p in players]
        for count in range(26):
            rooms = [update(ws, p, count) for ws, p in zip(sockets, players)]
            room = rooms[0]
            for other in rooms:
                for field in ['selectedNumbers', 'currentTurnPlayerId', 'winnerIds', 'status']:
                    assert room[field] == other[field]
            if room['status'] == 'COMPLETED':
                assert set(room['winnerIds']) == {p['id'] for p in room['players'] if p['bingoCount'] >= 5}
                assert room['winnerIds']
                break
            if count == 4:
                sockets[0].close()
                snapshot = api(path, player=host)['room']
                assert snapshot['selectedNumbers'] == room['selectedNumbers']
                assert snapshot['boards'][ids[0]] == room['boards'][ids[0]]
                sockets[0] = open_socket(host)
                assert update(sockets[0], host, count)['selectedNumbers'] == room['selectedNumbers']
            turn = room['currentTurnPlayerId']
            if turn in ids:
                number = next(n for n in range(1, 26) if n not in room['selectedNumbers'])
                sockets[ids.index(turn)].send(json.dumps(dict(type='select_number', number=number)))
            else:
                assert computer and turn == host['opponent']['id']
        else:
            raise AssertionError('No winner')
        history = api(f'games/{game}/history/', player=host)['moves']
        assert [m['selected_number'] for m in history] == room['selectedNumbers']
        api(path + 'play-again/', {}, host)
        for ws, p in zip(sockets, players):
            fresh = update(ws, p, 0)
            assert fresh['status'] == 'ACTIVE' and not fresh['winnerIds']
        if computer:
            assert update(sockets[0], host, 1)['currentTurnPlayerId'] == ids[0]
        print('Computer' if computer else 'Multiplayer', count, 'moves, reconnect, history, result and rematch passed', flush=True)


if __name__ == '__main__':
    with urlopen(BASE, timeout=10) as page:
        assets = re.findall(r'"/static/[^"]+"', page.read().decode())
        assert len(assets) >= 2
        for asset in assets:
            with urlopen(BASE + asset.strip('"'), timeout=10) as response:
                assert response.status == 200 and response.read()
    play(False)
    play(True)
