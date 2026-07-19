# Multiplayer Bingo Game — Django Channels Backend

Production-ready, highly scalable, and secure real-time server-authoritative backend for the Multiplayer Bingo Web Application. Built with clean architecture principles using Django, Django REST Framework, Django Channels (WebSockets), Redis, and PostgreSQL.

---

## 🚀 Key Features

* **Server-Authoritative Game State**: Game board generation, line completion tracking, progress tracking, and winner decisions are executed strictly on the server side.
* **Race Condition Prevention**: Database transactions are synchronized using atomic row-level locks (`select_for_update`) during number selection to ensure perfect turn and move sequencing.
* **Simultaneous Winner Logic**: Supports tied games natively by declaring all users completing BINGO on the same number call as `TIED_WINNER`.
* **Stateless Guest Tokens**: Custom HMAC-signed tokens provide instant guest participation without database overhead on every HTTP/WebSocket authentication check.
* **Multi-Tab Resiliency**: Redis presence tracking prevents player disconnection when opening multiple browser tabs or during rapid page refresh.

---

## 🛠️ Technology Stack

* **Core**: Python 3.11, Django 4.2
* **APIs**: Django REST Framework (DRF)
* **Real-time**: Django Channels & WebSockets
* **Message Broker / Presence**: Redis
* **Database**: PostgreSQL
* **Tests**: pytest-django & Channels Testing tools
* **Production ASGI Server**: Daphne

---

## 📦 Directory Structure

```
Bingo-backend/
├── config/             # Settings, main URLs, ASGI routing, exceptions
├── accounts/           # HMAC-signed guest authentication & current player check
├── rooms/              # Room creation, joining, & host validation APIs
├── games/              # Core game sessions, boards, moves, & business logic services
├── realtime/           # WebSocket consumer (GameConsumer) & event definitions
├── tests/              # End-to-end and unit test suites
├── Dockerfile          # Production Docker container build
├── docker-compose.yml  # Local multi-container development configuration
├── pytest.ini          # Pytest setup configuration
└── requirements.txt    # Application dependencies
```

---

## 🚦 REST API Endpoints

| Method | Endpoint | Authentication | Description |
| :--- | :--- | :--- | :--- |
| **POST** | `/api/rooms/create/` | None | Create a new private room and become Host |
| **POST** | `/api/rooms/join/` | None | Join an existing room using a code |
| **GET** | `/api/rooms/{code}/` | GuestToken | Fetch players list and status of a room |
| **POST** | `/api/rooms/{code}/start/` | GuestToken (Host) | Launch the game session (generates boards) |
| **GET** | `/api/games/{id}/state/` | GuestToken | Fetch player-specific board and turn status |
| **POST** | `/api/games/{id}/select-number/`| GuestToken | Fallback REST endpoint for number selection |
| **POST** | `/api/rooms/{code}/play-again/` | GuestToken (Host) | Reset the room for a rematch session |
| **GET** | `/api/health/` | None | Quick API health check |

---

## 📡 WebSocket API

### Endpoint
```
ws://localhost:8000/ws/games/{room_code}/?token={guest_token}
```

### Outgoing Messages (Client to Server)
1. **Ping**: `{"type": "ping"}`
2. **Select Number**: `{"type": "select_number", "number": 14}`

### Incoming Broadcasts (Server to Client group)
* `player_joined`: Sent when a new player joins the room lobby.
* `connection_status`: Dispatched when a player connects or disconnects (all tabs closed).
* `game_started`: Broadcasted when the host starts the game.
* `number_selected`: Broadcasted when a valid turn selection is made.
* `turn_changed`: Dispatched to define who makes the next turn.
* `progress_updated`: Synchronizes the BINGO letter sequence (e.g. `"B"`, `"BI"`, `"BIN"`) of all players.
* `game_over`: Broadcasted when one or more winners complete 5 lines.

---

## ⚙️ Quick Start Setup

### Option A: Run via Docker (Recommended)

1. Make sure you have **Docker** and **Docker Compose** installed.
2. Copy the template configuration file:
   ```bash
   cp .env.example .env
   ```
3. Boot the environment (PostgreSQL + Redis + Daphne Backend):
   ```bash
   docker-compose up --build
   ```
4. The service will be accessible at:
   * REST APIs: `http://localhost:8000`
   * WebSockets: `ws://localhost:8000/ws/games/{room_code}/`

### Option B: Local Python Development

1. Create a virtual environment and install packages:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use: venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Set up local PostgreSQL and Redis servers and modify your `.env` settings.
3. Apply database migrations:
   ```bash
   python manage.py migrate
   ```
4. Start the development ASGI server:
   ```bash
   python manage.py runserver
   ```

---

## 🧪 Running Automated Tests

Run the complete test suite (unit + integration + Channels testing) using `pytest`:
```bash
pytest
```
To run specific tests with verbose logs:
```bash
pytest tests/test_game_service.py -v
```
