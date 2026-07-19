import React, { useState, useEffect, useRef } from 'react';
import { GameRoom } from './types';
import LoginView, { AuthUser } from './components/LoginView';
import HomeView from './components/HomeView';
import WaitingView from './components/WaitingView';
import GameView from './components/GameView';
import WinnerView from './components/WinnerView';
import { sfx } from './components/SoundEffects';
import { WifiOff, RefreshCw } from 'lucide-react';

export default function App() {
  // ── Auth State ────────────────────────────────────────────────────────────────
  const [authUser, setAuthUser] = useState<AuthUser | null>(() => {
    try {
      const cached = localStorage.getItem('bingo_authUser');
      return cached ? JSON.parse(cached) : null;
    } catch {
      return null;
    }
  });

  // ── Game State ────────────────────────────────────────────────────────────────
  const [playerName, setPlayerName] = useState<string>(() => {
    return authUser?.username || localStorage.getItem('bingo_playerName') || '';
  });
  const [roomCodeInput, setRoomCodeInput] = useState<string>('');
  const [playerId, setPlayerId] = useState<string>(() => {
    return localStorage.getItem('bingo_playerId') || '';
  });
  const [room, setRoom] = useState<GameRoom | null>(null);
  const [connectionStatus, setConnectionStatus] = useState<'disconnected' | 'connecting' | 'connected'>('disconnected');
  const [error, setError] = useState<string | null>(null);
  const [isReconnecting, setIsReconnecting] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const pingIntervalRef = useRef<any>(null);
  const reconnectTimeoutRef = useRef<any>(null);

  // Auto-reconnect on mount if we had an active session
  useEffect(() => {
    const cachedRoom = localStorage.getItem('bingo_roomCode');
    const cachedToken = localStorage.getItem('bingo_guestToken');
    const cachedPlayerId = localStorage.getItem('bingo_playerId');

    if (cachedRoom && cachedToken && cachedPlayerId) {
      setIsReconnecting(true);
      connectAndJoin(cachedRoom, cachedToken, cachedPlayerId);
    }

    return () => { cleanupWebSocket(); };
  }, []);

  // Sync playerName when authUser changes
  useEffect(() => {
    if (authUser?.username) {
      setPlayerName(authUser.username);
    }
  }, [authUser]);

  const cleanupWebSocket = () => {
    if (pingIntervalRef.current) clearInterval(pingIntervalRef.current);
    if (reconnectTimeoutRef.current) clearTimeout(reconnectTimeoutRef.current);
    if (wsRef.current) {
      wsRef.current.onopen = null;
      wsRef.current.onmessage = null;
      wsRef.current.onclose = null;
      wsRef.current.onerror = null;
      wsRef.current.close();
      wsRef.current = null;
    }
  };

  const setupPing = (socket: WebSocket) => {
    if (pingIntervalRef.current) clearInterval(pingIntervalRef.current);
    pingIntervalRef.current = setInterval(() => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: 'ping' }));
      }
    }, 15000);
  };

  const connectAndJoin = (
    targetRoomCode: string,
    guestToken: string,
    assignedPlayerId: string
  ) => {
    cleanupWebSocket();
    setConnectionStatus('connecting');
    setError(null);

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    // Use proxy route to point directly to backend Channels routing /ws/games/{code}/
    const wsUrl = `${protocol}//${window.location.host}/ws/games/${targetRoomCode}/?token=${guestToken}`;
    const socket = new WebSocket(wsUrl);
    wsRef.current = socket;

    socket.onopen = () => {
      setConnectionStatus('connected');
      setIsReconnecting(false);
      setupPing(socket);
    };

    socket.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data);
        const { type, payload } = message;

        switch (type) {
          case 'ROOM_UPDATED': {
            const { room: updatedRoom } = payload;
            setRoom(updatedRoom);
            setError(null);
            break;
          }
          case 'error': {
            setError(message.error?.message || 'A game error occurred.');
            sfx.playError();
            setIsReconnecting(false);
            setConnectionStatus('disconnected');
            if (!room) cleanupSessionCache();
            break;
          }
          case 'pong':
            break;
        }
      } catch (err) {
        console.error('[WS] Message parse error:', err);
      }
    };

    socket.onclose = () => {
      setConnectionStatus('disconnected');
      const cachedRoom = localStorage.getItem('bingo_roomCode');
      const cachedToken = localStorage.getItem('bingo_guestToken');
      if (cachedRoom && cachedToken) {
        reconnectTimeoutRef.current = setTimeout(() => {
          connectAndJoin(cachedRoom, cachedToken, assignedPlayerId);
        }, 3000);
      }
    };

    socket.onerror = (err) => {
      console.error('[WS] Connection error:', err);
      setConnectionStatus('disconnected');
    };
  };

  const cleanupSessionCache = () => {
    localStorage.removeItem('bingo_roomCode');
    localStorage.removeItem('bingo_playerId');
    localStorage.removeItem('bingo_guestToken');
  };

  // ── Auth Handlers ─────────────────────────────────────────────────────────────
  const handleAuthSuccess = (user: AuthUser) => {
    setAuthUser(user);
    setPlayerName(user.username);
    localStorage.setItem('bingo_authUser', JSON.stringify(user));
    localStorage.setItem('bingo_playerName', user.username);
  };

  const handleGuestPlay = (nickname: string) => {
    // Guest mode — set as guest auth user
    const guestUser: AuthUser = {
      id: `guest_${Date.now()}`,
      username: nickname,
      isGuest: true,
    };
    setAuthUser(guestUser);
    setPlayerName(nickname);
    localStorage.setItem('bingo_playerName', nickname);
  };

  const handleLogout = () => {
    cleanupWebSocket();
    cleanupSessionCache();
    localStorage.removeItem('bingo_authUser');
    setAuthUser(null);
    setRoom(null);
    setRoomCodeInput('');
    setError(null);
    setConnectionStatus('disconnected');
  };

  // ── Game Action Handlers ──────────────────────────────────────────────────────
  const handleCreateRoom = async () => {
    setError(null);
    setConnectionStatus('connecting');
    try {
      const res = await fetch('/api/rooms/create/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ display_name: playerName }),
      });
      const data = await res.json();
      if (data.success) {
        const { room: newRoom, player: newPlayer, guest_token } = data;
        setRoom(newRoom);
        setPlayerId(newPlayer.id);
        localStorage.setItem('bingo_roomCode', newRoom.code);
        localStorage.setItem('bingo_playerId', newPlayer.id);
        localStorage.setItem('bingo_guestToken', guest_token);
        localStorage.setItem('bingo_playerName', playerName);
        connectAndJoin(newRoom.code, guest_token, newPlayer.id);
      } else {
        setError(data.error?.message || 'Failed to create room.');
        setConnectionStatus('disconnected');
        sfx.playError();
      }
    } catch (err) {
      setError('Connection error. Please try again.');
      setConnectionStatus('disconnected');
      sfx.playError();
    }
  };

  const handleJoinRoom = async () => {
    if (!roomCodeInput.trim()) return;
    setError(null);
    setConnectionStatus('connecting');
    try {
      const res = await fetch('/api/rooms/join/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          room_code: roomCodeInput.trim().toUpperCase(),
          display_name: playerName,
        }),
      });
      const data = await res.json();
      if (data.success) {
        const { room: joinedRoom, player: newPlayer, guest_token } = data;
        setRoom(joinedRoom);
        setPlayerId(newPlayer.id);
        localStorage.setItem('bingo_roomCode', joinedRoom.code);
        localStorage.setItem('bingo_playerId', newPlayer.id);
        localStorage.setItem('bingo_guestToken', guest_token);
        localStorage.setItem('bingo_playerName', playerName);
        connectAndJoin(joinedRoom.code, guest_token, newPlayer.id);
      } else {
        setError(data.error?.message || 'Failed to join room.');
        setConnectionStatus('disconnected');
        sfx.playError();
      }
    } catch (err) {
      setError('Connection error. Please try again.');
      setConnectionStatus('disconnected');
      sfx.playError();
    }
  };

  const handleStartVsComputer = async () => {
    setError(null);
    setConnectionStatus('connecting');
    try {
      const res = await fetch('/api/games/guest/start/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          display_name: playerName,
          game_mode: 'VS_COMPUTER',
        }),
      });
      const data = await res.json();
      if (data.success) {
        const { room: newRoom, player: newPlayer, guest_token } = data;
        setRoom(newRoom);
        setPlayerId(newPlayer.id);
        localStorage.setItem('bingo_roomCode', newRoom.code);
        localStorage.setItem('bingo_playerId', newPlayer.id);
        localStorage.setItem('bingo_guestToken', guest_token);
        localStorage.setItem('bingo_playerName', playerName);
        connectAndJoin(newRoom.code, guest_token, newPlayer.id);
      } else {
        setError(data.error?.message || 'Failed to start single-player game.');
        setConnectionStatus('disconnected');
        sfx.playError();
      }
    } catch (err) {
      setError('Connection error. Please try again.');
      setConnectionStatus('disconnected');
      sfx.playError();
    }
  };

  const handleStartGame = async () => {
    if (!room) return;
    const token = localStorage.getItem('bingo_guestToken');
    try {
      const res = await fetch(`/api/rooms/${room.code}/start/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `GuestToken ${token}`,
        },
      });
      const data = await res.json();
      if (!data.success) {
        setError(data.error?.message || 'Failed to start game.');
        sfx.playError();
      }
    } catch (err) {
      setError('Network error starting game.');
      sfx.playError();
    }
  };

  const handleSelectNumber = (num: number) => {
    if (wsRef.current?.readyState === WebSocket.OPEN && room) {
      wsRef.current.send(JSON.stringify({ type: 'select_number', number: num }));
    }
  };

  const handlePlayAgain = async () => {
    if (!room) return;
    const token = localStorage.getItem('bingo_guestToken');
    try {
      const res = await fetch(`/api/rooms/${room.code}/play-again/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `GuestToken ${token}`,
        },
      });
      const data = await res.json();
      if (!data.success) {
        setError(data.error?.message || 'Failed to restart game.');
        sfx.playError();
      }
    } catch (err) {
      setError('Network error restarting game.');
      sfx.playError();
    }
  };

  const handleLeaveRoom = () => {
    cleanupWebSocket();
    cleanupSessionCache();
    setRoom(null);
    setRoomCodeInput('');
  };

  // ── Render ────────────────────────────────────────────────────────────────────
  return (
    <div className="min-h-screen text-slate-100 font-sans flex flex-col justify-between selection:bg-indigo-500/30 selection:text-white relative overflow-x-hidden">
      {/* Animated mesh background */}
      <div className="mesh-bg" />

      {/* Network status indicators */}
      {connectionStatus === 'connecting' && (
        <div className="fixed top-4 right-4 z-50 flex items-center gap-2 bg-indigo-950/80 backdrop-blur-md text-white px-4 py-2 rounded-xl shadow-lg border border-white/10 text-xs font-semibold animate-pulse">
          <RefreshCw className="w-3.5 h-3.5 animate-spin text-indigo-400" />
          <span>Synchronizing...</span>
        </div>
      )}

      {connectionStatus === 'disconnected' && room && (
        <div className="fixed top-4 right-4 z-50 flex items-center gap-2 bg-rose-600/90 backdrop-blur-md text-white px-4 py-2 rounded-xl shadow-lg border border-white/10 text-xs font-semibold">
          <WifiOff className="w-4 h-4" />
          <span>Connection lost. Reconnecting...</span>
        </div>
      )}

      {/* Main content */}
      <main className={`flex-grow flex justify-center z-10 ${room && room.status === 'ACTIVE' ? 'items-start p-0' : 'items-start sm:items-center p-4 py-6 sm:py-12 md:p-8'}`}>
        {isReconnecting ? (
          <div className="text-center p-8 max-w-sm glass rounded-2xl border border-white/10 shadow-xl">
            <RefreshCw className="w-10 h-10 text-indigo-400 animate-spin mx-auto mb-4" />
            <h3 className="font-display font-bold text-lg text-white">Rejoining Game...</h3>
            <p className="text-xs text-slate-300 mt-1">Restoring your session board. One moment...</p>
          </div>
        ) : !authUser ? (
          // ── Login Screen ─────────────────────────────────────────────────────
          <LoginView
            onAuthSuccess={handleAuthSuccess}
            onGuestPlay={handleGuestPlay}
            error={error}
          />
        ) : !room ? (
          // ── Home / Create+Join ────────────────────────────────────────────────
          <HomeView
            playerName={playerName}
            setPlayerName={setPlayerName}
            roomCodeInput={roomCodeInput}
            setRoomCodeInput={setRoomCodeInput}
            onCreateRoom={handleCreateRoom}
            onJoinRoom={handleJoinRoom}
            onStartVsComputer={handleStartVsComputer}
            onLogout={handleLogout}
            authUser={authUser}
            error={error}
          />
        ) : room.status === 'WAITING' ? (
          <WaitingView
            room={room}
            playerId={playerId}
            onStartGame={handleStartGame}
            onLeaveRoom={handleLeaveRoom}
          />
        ) : room.status === 'ACTIVE' ? (
          <GameView
            room={room}
            playerId={playerId}
            onSelectNumber={handleSelectNumber}
            onLeaveRoom={handleLeaveRoom}
            authUser={authUser}
          />
        ) : (
          <WinnerView
            room={room}
            playerId={playerId}
            onPlayAgain={handlePlayAgain}
            onLeaveRoom={handleLeaveRoom}
          />
        )}
      </main>

      {/* Footer */}
      <footer className="py-6 border-t border-white/5 bg-black/20 text-center text-xs text-slate-400/80 font-medium tracking-tight z-10 backdrop-blur-sm">
        Multiplayer Bingo Game Engine © 2026 • Server-Authoritative Real-Time Gameplay
      </footer>
    </div>
  );
}
