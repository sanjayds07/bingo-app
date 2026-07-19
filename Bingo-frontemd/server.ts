import 'dotenv/config';
import express from 'express';
import http from 'http';
import path from 'path';
import { WebSocketServer, WebSocket } from 'ws';
import { createServer as createViteServer } from 'vite';
import jwt from 'jsonwebtoken';
import bcrypt from 'bcryptjs';
import { GameRoom, Player, PlayerBoard, BoardCell, ClientMessage } from './src/types';

// ─── Configuration from .env ───────────────────────────────────────────────────
const PORT = parseInt(process.env.PORT || '3000', 10);
const JWT_SECRET = process.env.JWT_SECRET || 'bingo-dev-secret-key-change-in-production';
const JWT_EXPIRES_IN = process.env.JWT_EXPIRES_IN || '7d';
const BCRYPT_ROUNDS = parseInt(process.env.BCRYPT_ROUNDS || '10', 10);
const MAX_PLAYERS_PER_ROOM = parseInt(process.env.MAX_PLAYERS_PER_ROOM || '10', 10);
const MIN_PLAYERS_TO_START = parseInt(process.env.MIN_PLAYERS_TO_START || '2', 10);
const PING_INTERVAL_MS = parseInt(process.env.PING_INTERVAL_MS || '15000', 10);
const ROOM_CLEANUP_MINUTES = parseInt(process.env.ROOM_CLEANUP_MINUTES || '60', 10);
const RATE_LIMIT_RPM = parseInt(process.env.RATE_LIMIT_REQUESTS_PER_MINUTE || '60', 10);
const ALLOWED_ORIGINS = (process.env.ALLOWED_ORIGINS || 'http://localhost:3000,http://localhost:5173').split(',').map(o => o.trim());

// ─── In-Memory Stores ──────────────────────────────────────────────────────────
const rooms: { [code: string]: GameRoom } = {};
const activeConnections: { [playerId: string]: WebSocket } = {};

// Simple in-memory user store (replace with DB in production)
interface UserRecord {
  id: string;
  username: string;
  email: string;
  passwordHash: string;
  createdAt: number;
}
const users: { [email: string]: UserRecord } = {};

// Simple in-memory rate limiter: { ip -> { count, resetAt } }
const rateLimitStore: { [ip: string]: { count: number; resetAt: number } } = {};

// ─── Helpers ───────────────────────────────────────────────────────────────────
function generateRoomCode(): string {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
  let code = '';
  do {
    code = '';
    for (let i = 0; i < 6; i++) {
      code += chars.charAt(Math.floor(Math.random() * chars.length));
    }
  } while (rooms[code]);
  return code;
}

function generateId(prefix = 'id'): string {
  return `${prefix}_${Math.random().toString(36).substring(2, 11)}_${Date.now().toString(36)}`;
}

function generateBingoBoard(): BoardCell[][] {
  const numbers = Array.from({ length: 25 }, (_, i) => i + 1);
  for (let i = numbers.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [numbers[i], numbers[j]] = [numbers[j], numbers[i]];
  }
  const grid: BoardCell[][] = [];
  for (let r = 0; r < 5; r++) {
    const row: BoardCell[] = [];
    for (let c = 0; c < 5; c++) {
      row.push({ value: numbers[r * 5 + c], isMarked: false });
    }
    grid.push(row);
  }
  return grid;
}

function checkCompletedLines(grid: BoardCell[][]): string[] {
  const completed: string[] = [];
  for (let r = 0; r < 5; r++) {
    if (grid[r].every((cell) => cell.isMarked)) completed.push(`row-${r}`);
  }
  for (let c = 0; c < 5; c++) {
    if (grid.every((row) => row[c].isMarked)) completed.push(`col-${c}`);
  }
  if ([0,1,2,3,4].every((i) => grid[i][i].isMarked)) completed.push('diag-main');
  if ([0,1,2,3,4].every((i) => grid[i][4 - i].isMarked)) completed.push('diag-anti');
  return completed;
}

function broadcastToRoom(roomCode: string, type: string, payload: any) {
  const room = rooms[roomCode];
  if (!room) return;
  const msgStr = JSON.stringify({ type, payload });
  room.players.forEach((player) => {
    const socket = activeConnections[player.id];
    if (socket && socket.readyState === WebSocket.OPEN) socket.send(msgStr);
  });
}

function sendTo(ws: WebSocket, type: string, payload: any) {
  if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ type, payload }));
}

function advanceTurn(room: GameRoom) {
  const connected = room.players.filter((p) => p.isConnected);
  if (connected.length === 0) return;
  const currentIndex = room.players.findIndex((p) => p.id === room.currentTurnPlayerId);
  let nextIndex = (currentIndex + 1) % room.players.length;
  for (let i = 0; i < room.players.length; i++) {
    if (room.players[nextIndex].isConnected) {
      room.currentTurnPlayerId = room.players[nextIndex].id;
      return;
    }
    nextIndex = (nextIndex + 1) % room.players.length;
  }
}

// JWT helpers
function signToken(payload: object): string {
  return jwt.sign(payload, JWT_SECRET, { expiresIn: JWT_EXPIRES_IN } as jwt.SignOptions);
}

function verifyToken(token: string): any {
  try {
    return jwt.verify(token, JWT_SECRET);
  } catch {
    return null;
  }
}

// Rate limiting helper
function isRateLimited(ip: string): boolean {
  const now = Date.now();
  const entry = rateLimitStore[ip];
  if (!entry || now > entry.resetAt) {
    rateLimitStore[ip] = { count: 1, resetAt: now + 60_000 };
    return false;
  }
  entry.count++;
  return entry.count > RATE_LIMIT_RPM;
}

// Room cleanup timer — runs every 5 minutes
setInterval(() => {
  const cutoff = Date.now() - ROOM_CLEANUP_MINUTES * 60_000;
  for (const code of Object.keys(rooms)) {
    const room = rooms[code];
    const allDisconnected = room.players.every((p) => !p.isConnected);
    if (room.createdAt < cutoff || (allDisconnected && room.players.length === 0)) {
      delete rooms[code];
      console.log(`[Cleanup] Removed stale room ${code}`);
    }
  }
}, 5 * 60_000);

// ─── Server Bootstrap ──────────────────────────────────────────────────────────
async function startServer() {
  const app = express();
  const server = http.createServer(app);
  const wss = new WebSocketServer({ noServer: true });

  // Middleware
  app.use(express.json());
  app.use(express.urlencoded({ extended: true }));

  // CORS Middleware
  app.use((req, res, next) => {
    const origin = req.headers.origin || '';
    if (ALLOWED_ORIGINS.includes(origin) || process.env.NODE_ENV !== 'production') {
      res.setHeader('Access-Control-Allow-Origin', origin || '*');
    }
    res.setHeader('Access-Control-Allow-Methods', 'GET,POST,PUT,DELETE,OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type,Authorization');
    res.setHeader('Access-Control-Allow-Credentials', 'true');
    if (req.method === 'OPTIONS') { res.sendStatus(204); return; }
    next();
  });

  // Rate Limiting Middleware for /api routes
  app.use('/api', (req, res, next) => {
    const ip = req.ip || req.socket.remoteAddress || 'unknown';
    if (isRateLimited(ip)) {
      res.status(429).json({ message: 'Too many requests. Please slow down.' });
      return;
    }
    next();
  });

  // ─── REST API Routes ──────────────────────────────────────────────────────────

  // Health check
  app.get('/api/health', (req, res) => {
    res.json({
      status: 'ok',
      activeRooms: Object.keys(rooms).length,
      activeConnections: Object.keys(activeConnections).length,
      registeredUsers: Object.keys(users).length,
      uptime: process.uptime(),
      timestamp: new Date().toISOString(),
    });
  });

  // ── Auth: Register ──────────────────────────────────────────────────────────
  app.post('/api/auth/register', async (req, res) => {
    try {
      const { username, email, password } = req.body;

      // Validation
      if (!username || !email || !password) {
        res.status(400).json({ message: 'Username, email, and password are required.' });
        return;
      }
      if (typeof username !== 'string' || username.trim().length < 3) {
        res.status(400).json({ message: 'Username must be at least 3 characters.' });
        return;
      }
      if (typeof password !== 'string' || password.length < 6) {
        res.status(400).json({ message: 'Password must be at least 6 characters.' });
        return;
      }
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
      if (!emailRegex.test(email.trim())) {
        res.status(400).json({ message: 'Please provide a valid email address.' });
        return;
      }

      const normalizedEmail = email.trim().toLowerCase();

      // Check duplicate email
      if (users[normalizedEmail]) {
        res.status(409).json({ message: 'An account with this email already exists.' });
        return;
      }

      // Check duplicate username (case-insensitive)
      const usernameTaken = Object.values(users).some(
        (u) => u.username.toLowerCase() === username.trim().toLowerCase()
      );
      if (usernameTaken) {
        res.status(409).json({ message: 'This username is already taken. Please choose another.' });
        return;
      }

      // Hash password and create user
      const passwordHash = await bcrypt.hash(password, BCRYPT_ROUNDS);
      const userId = generateId('usr');
      const newUser: UserRecord = {
        id: userId,
        username: username.trim(),
        email: normalizedEmail,
        passwordHash,
        createdAt: Date.now(),
      };
      users[normalizedEmail] = newUser;

      // Generate JWT
      const token = signToken({ id: userId, username: newUser.username, email: normalizedEmail });

      console.log(`[Auth] New user registered: ${newUser.username} (${normalizedEmail})`);

      res.status(201).json({
        message: 'Account created successfully!',
        token,
        user: { id: userId, username: newUser.username, email: normalizedEmail },
      });
    } catch (err) {
      console.error('[Auth] Register error:', err);
      res.status(500).json({ message: 'An internal error occurred. Please try again.' });
    }
  });

  // ── Auth: Login ─────────────────────────────────────────────────────────────
  app.post('/api/auth/login', async (req, res) => {
    try {
      const { email, password } = req.body;

      if (!email || !password) {
        res.status(400).json({ message: 'Email and password are required.' });
        return;
      }

      const normalizedEmail = email.trim().toLowerCase();
      const user = users[normalizedEmail];

      if (!user) {
        res.status(401).json({ message: 'Invalid email or password.' });
        return;
      }

      const isValid = await bcrypt.compare(password, user.passwordHash);
      if (!isValid) {
        res.status(401).json({ message: 'Invalid email or password.' });
        return;
      }

      const token = signToken({ id: user.id, username: user.username, email: normalizedEmail });

      console.log(`[Auth] User logged in: ${user.username} (${normalizedEmail})`);

      res.json({
        message: 'Login successful!',
        token,
        user: { id: user.id, username: user.username, email: normalizedEmail },
      });
    } catch (err) {
      console.error('[Auth] Login error:', err);
      res.status(500).json({ message: 'An internal error occurred. Please try again.' });
    }
  });

  // ── Auth: Verify Token ──────────────────────────────────────────────────────
  app.get('/api/auth/me', (req, res) => {
    const authHeader = req.headers.authorization;
    if (!authHeader?.startsWith('Bearer ')) {
      res.status(401).json({ message: 'No authentication token provided.' });
      return;
    }
    const token = authHeader.slice(7);
    const decoded = verifyToken(token);
    if (!decoded) {
      res.status(401).json({ message: 'Invalid or expired token.' });
      return;
    }
    res.json({ user: { id: decoded.id, username: decoded.username, email: decoded.email } });
  });

  // ── Rooms: List Active ──────────────────────────────────────────────────────
  app.get('/api/rooms', (req, res) => {
    const publicRooms = Object.values(rooms)
      .filter((r) => r.status === 'WAITING')
      .map((r) => ({
        code: r.code,
        status: r.status,
        playerCount: r.players.length,
        maxPlayers: MAX_PLAYERS_PER_ROOM,
        hostName: r.players.find((p) => p.id === r.hostId)?.name || 'Unknown',
        createdAt: r.createdAt,
      }));
    res.json({ rooms: publicRooms });
  });

  // ── Rooms: Get Single Room Info ─────────────────────────────────────────────
  app.get('/api/rooms/:code', (req, res) => {
    const code = req.params.code.toUpperCase();
    const room = rooms[code];
    if (!room) {
      res.status(404).json({ message: `Room ${code} not found.` });
      return;
    }
    res.json({
      code: room.code,
      status: room.status,
      playerCount: room.players.length,
      maxPlayers: MAX_PLAYERS_PER_ROOM,
      hostName: room.players.find((p) => p.id === room.hostId)?.name || 'Unknown',
      players: room.players.map((p) => ({
        name: p.name,
        isHost: p.isHost,
        isConnected: p.isConnected,
        bingoCount: p.bingoCount,
      })),
    });
  });

  // WebSocket Upgrade Handler
  server.on('upgrade', (request, socket, head) => {
    wss.handleUpgrade(request, socket, head, (ws) => {
      wss.emit('connection', ws, request);
    });
  });

  // ─── WebSocket Connection Handler ─────────────────────────────────────────────
  wss.on('connection', (ws: WebSocket) => {
    let currentRoomCode: string | null = null;
    let currentPlayerId: string | null = null;

    ws.on('message', (message: string) => {
      try {
        const parsed: ClientMessage = JSON.parse(message.toString());
        const { type, payload } = parsed;

        if (type === 'PING') {
          sendTo(ws, 'PONG', { timestamp: Date.now() });
          return;
        }

        switch (type) {
          case 'CREATE_ROOM': {
            const { playerName, playerId, authToken } = payload;
            if (!playerName?.trim()) {
              sendTo(ws, 'ERROR', { message: 'Player name is required.' });
              return;
            }

            // Optionally extract registered user info from token
            let registeredUser: any = null;
            if (authToken) registeredUser = verifyToken(authToken);

            const rId = playerId || generateId('p');
            const displayName = registeredUser ? registeredUser.username : playerName.trim();

            const roomCode = generateRoomCode();
            const hostPlayer: Player = {
              id: rId,
              name: displayName,
              isHost: true,
              isConnected: true,
              completedLines: [],
              bingoCount: 0,
            };

            const newRoom: GameRoom = {
              code: roomCode,
              status: 'WAITING',
              players: [hostPlayer],
              boards: {},
              selectedNumbers: [],
              currentTurnPlayerId: rId,
              winnerId: null,
              hostId: rId,
              createdAt: Date.now(),
            };

            rooms[roomCode] = newRoom;
            activeConnections[rId] = ws;
            currentRoomCode = roomCode;
            currentPlayerId = rId;
            (ws as any).roomId = roomCode;
            (ws as any).playerId = rId;

            sendTo(ws, 'JOINED_SUCCESS', { room: newRoom, playerId: rId });
            console.log(`[Room] Created room ${roomCode} by ${displayName}`);
            break;
          }

          case 'JOIN_ROOM': {
            const { roomCode, playerName, playerId, authToken } = payload;
            const code = (roomCode || '').trim().toUpperCase();

            if (!code || !playerName?.trim()) {
              sendTo(ws, 'ERROR', { message: 'Room code and player name are required.' });
              return;
            }

            const room = rooms[code];
            if (!room) {
              sendTo(ws, 'ERROR', { message: `Room ${code} not found. Double-check the code.` });
              return;
            }

            // Optionally extract registered user info from token
            let registeredUser: any = null;
            if (authToken) registeredUser = verifyToken(authToken);

            // Handle Reconnection
            if (playerId) {
              const existingPlayer = room.players.find((p) => p.id === playerId);
              if (existingPlayer) {
                existingPlayer.isConnected = true;
                activeConnections[playerId] = ws;
                currentRoomCode = code;
                currentPlayerId = playerId;
                (ws as any).roomId = code;
                (ws as any).playerId = playerId;
                sendTo(ws, 'JOINED_SUCCESS', { room, playerId });
                broadcastToRoom(code, 'ROOM_UPDATED', { room });
                console.log(`[Room] Player ${existingPlayer.name} reconnected to ${code}`);
                return;
              }
            }

            // Standard Join Validations
            if (room.status !== 'WAITING') {
              sendTo(ws, 'ERROR', { message: 'This game has already started. Wait for the next round.' });
              return;
            }
            if (room.players.length >= MAX_PLAYERS_PER_ROOM) {
              sendTo(ws, 'ERROR', { message: `This room is full (max ${MAX_PLAYERS_PER_ROOM} players).` });
              return;
            }

            const displayName = registeredUser ? registeredUser.username : playerName.trim();

            // Check duplicate name
            if (room.players.some((p) => p.name.toLowerCase() === displayName.toLowerCase())) {
              sendTo(ws, 'ERROR', { message: 'This nickname is already taken in this room. Try another.' });
              return;
            }

            const rId = playerId || generateId('p');
            const newPlayer: Player = {
              id: rId,
              name: displayName,
              isHost: false,
              isConnected: true,
              completedLines: [],
              bingoCount: 0,
            };

            room.players.push(newPlayer);
            activeConnections[rId] = ws;
            currentRoomCode = code;
            currentPlayerId = rId;
            (ws as any).roomId = code;
            (ws as any).playerId = rId;

            sendTo(ws, 'JOINED_SUCCESS', { room, playerId: rId });
            broadcastToRoom(code, 'ROOM_UPDATED', { room });
            console.log(`[Room] ${displayName} joined room ${code} (${room.players.length} players)`);
            break;
          }

          case 'START_GAME': {
            const { roomCode } = payload;
            const room = rooms[roomCode];

            if (!room) { sendTo(ws, 'ERROR', { message: 'Room not found.' }); return; }
            if (currentPlayerId !== room.hostId) {
              sendTo(ws, 'ERROR', { message: 'Only the host can start the game.' }); return;
            }
            if (room.players.length < MIN_PLAYERS_TO_START) {
              sendTo(ws, 'ERROR', { message: `At least ${MIN_PLAYERS_TO_START} players are required to start.` }); return;
            }

            // Generate unique boards
            room.boards = {};
            room.players.forEach((player) => {
              room.boards[player.id] = { playerId: player.id, grid: generateBingoBoard() };
              player.completedLines = [];
              player.bingoCount = 0;
            });

            room.selectedNumbers = [];
            room.status = 'ACTIVE';
            room.winnerId = null;
            // Random first turn
            room.currentTurnPlayerId = room.players[Math.floor(Math.random() * room.players.length)].id;

            broadcastToRoom(roomCode, 'ROOM_UPDATED', { room });
            console.log(`[Game] Game started in room ${roomCode} with ${room.players.length} players`);
            break;
          }

          case 'SELECT_NUMBER': {
            const { roomCode, number } = payload;
            const room = rooms[roomCode];

            if (!room || room.status !== 'ACTIVE') {
              sendTo(ws, 'ERROR', { message: 'Game is not active.' }); return;
            }
            if (currentPlayerId !== room.currentTurnPlayerId) {
              sendTo(ws, 'ERROR', { message: "It's not your turn!" }); return;
            }

            const selectedNum = parseInt(number, 10);
            if (isNaN(selectedNum) || selectedNum < 1 || selectedNum > 25) {
              sendTo(ws, 'ERROR', { message: 'Invalid number. Must be between 1 and 25.' }); return;
            }
            if (room.selectedNumbers.includes(selectedNum)) {
              sendTo(ws, 'ERROR', { message: 'This number has already been called.' }); return;
            }

            room.selectedNumbers.push(selectedNum);
            let roundWinners: Player[] = [];

            room.players.forEach((player) => {
              const board = room.boards[player.id];
              if (!board) return;

              // Mark number on board
              for (let r = 0; r < 5; r++) {
                for (let c = 0; c < 5; c++) {
                  if (board.grid[r][c].value === selectedNum) {
                    board.grid[r][c].isMarked = true;
                  }
                }
              }

              // Recalculate completed lines
              const newlyCompleted = checkCompletedLines(board.grid);
              player.completedLines = newlyCompleted;
              player.bingoCount = Math.min(newlyCompleted.length, 5);

              if (player.bingoCount >= 5) roundWinners.push(player);
            });

            if (roundWinners.length > 0) {
              room.status = 'COMPLETED';
              roundWinners.sort((a, b) => b.bingoCount - a.bingoCount);
              room.winnerId = roundWinners[0].id;
              console.log(`[Game] Winner in room ${roomCode}: ${roundWinners[0].name}`);
            } else {
              advanceTurn(room);
            }

            broadcastToRoom(roomCode, 'ROOM_UPDATED', { room });
            break;
          }

          case 'PLAY_AGAIN': {
            const { roomCode } = payload;
            const room = rooms[roomCode];
            if (!room) { sendTo(ws, 'ERROR', { message: 'Room not found.' }); return; }
            if (currentPlayerId !== room.hostId) {
              sendTo(ws, 'ERROR', { message: 'Only the host can restart the game.' }); return;
            }

            room.status = 'WAITING';
            room.selectedNumbers = [];
            room.winnerId = null;
            room.boards = {};
            room.players.forEach((p) => { p.completedLines = []; p.bingoCount = 0; });
            room.currentTurnPlayerId = room.hostId;

            broadcastToRoom(roomCode, 'ROOM_UPDATED', { room });
            console.log(`[Game] Room ${roomCode} reset to WAITING by host`);
            break;
          }

          case 'LEAVE_ROOM': {
            const { roomCode } = payload;
            if (roomCode && currentPlayerId) {
              handlePlayerDeparture(roomCode, currentPlayerId);
              currentRoomCode = null;
              currentPlayerId = null;
            }
            break;
          }
        }
      } catch (err) {
        console.error('[WS] Message processing error:', err);
      }
    });

    ws.on('close', () => {
      if (currentRoomCode && currentPlayerId) {
        const room = rooms[currentRoomCode];
        if (room) {
          const player = room.players.find((p) => p.id === currentPlayerId);
          if (player) {
            player.isConnected = false;
            delete activeConnections[currentPlayerId];
            if (room.status === 'ACTIVE' && room.currentTurnPlayerId === currentPlayerId) {
              advanceTurn(room);
            }
            broadcastToRoom(currentRoomCode, 'ROOM_UPDATED', { room });
            console.log(`[WS] Player ${player.name} disconnected from room ${currentRoomCode}`);
          }
        }
      }
    });

    ws.on('error', (err) => {
      console.error('[WS] Socket error:', err.message);
    });
  });

  function handlePlayerDeparture(roomCode: string, pId: string) {
    const room = rooms[roomCode];
    if (!room) return;

    const leavingPlayer = room.players.find((p) => p.id === pId);
    room.players = room.players.filter((p) => p.id !== pId);
    delete activeConnections[pId];

    if (room.players.length === 0) {
      delete rooms[roomCode];
      console.log(`[Room] Room ${roomCode} closed — no players left`);
    } else {
      if (room.hostId === pId) {
        const newHost = room.players[0];
        room.hostId = newHost.id;
        newHost.isHost = true;
        console.log(`[Room] Host left ${roomCode} — new host: ${newHost.name}`);
      }
      if (room.status === 'ACTIVE' && room.currentTurnPlayerId === pId) {
        advanceTurn(room);
      }
      broadcastToRoom(roomCode, 'ROOM_UPDATED', { room });
    }

    if (leavingPlayer) {
      console.log(`[Room] ${leavingPlayer.name} left room ${roomCode}`);
    }
  }

  // Vite Dev or Production Static Serving
  if (process.env.NODE_ENV !== 'production') {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.join(process.cwd(), 'dist');
    app.use(express.static(distPath));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distPath, 'index.html'));
    });
  }

  // Graceful Shutdown
  process.on('SIGTERM', () => {
    console.log('[Server] SIGTERM received. Shutting down gracefully...');
    server.close(() => {
      console.log('[Server] HTTP server closed.');
      process.exit(0);
    });
  });

  server.listen(PORT, '0.0.0.0', () => {
    console.log(`
╔══════════════════════════════════════════════════════════╗
║        🎯 Multiplayer Bingo — Server Running              ║
╠══════════════════════════════════════════════════════════╣
║  URL:        http://localhost:${PORT}                       ║
║  Mode:       ${(process.env.NODE_ENV || 'development').padEnd(14)}                        ║
║  WebSocket:  ws://localhost:${PORT}                         ║
║  API Health: http://localhost:${PORT}/api/health            ║
╚══════════════════════════════════════════════════════════╝
    `);
  });
}

startServer().catch((err) => {
  console.error('[Fatal] Server startup error:', err);
  process.exit(1);
});
