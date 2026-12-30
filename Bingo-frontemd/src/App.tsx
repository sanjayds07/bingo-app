import React, { useState, useEffect, useRef } from 'react';
import { GameRoom } from './types';
import LoginView, { AuthUser } from './components/LoginView';
import HomeView from './components/HomeView';
import WaitingView from './components/WaitingView';
import GameView from './components/GameView';
import WinnerView from './components/WinnerView';
import { sfx } from './components/SoundEffects';
import { CircleHelp, Volume2, VolumeX, X } from 'lucide-react';

export default function App() {
  // ── Auth State ────────────────────────────────────────────────────────────────
  const [authUser, setAuthUser] = useState<AuthUser | null>(() => {
    try {
      const cached = localStorage.getItem('bingo_authUser');
      const user = cached ? JSON.parse(cached) : null;
      return typeof user?.username === 'string' && user.username.trim() ? user : null;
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
    return sessionStorage.getItem('bingo_playerId') || '';
  });
  const [room, setRoom] = useState<GameRoom | null>(null);
  const [connectionStatus, setConnectionStatus] = useState<'disconnected' | 'connecting' | 'connected'>('disconnected');
  const [error, setError] = useState<string | null>(null);
  const [isReconnecting, setIsReconnecting] = useState(false);

  const rules = useRef<HTMLDialogElement>(null);
  const [muted,setMuted] = useState(() => localStorage.getItem('bingo_muted')==='true');
  const [pendingNumber,setPendingNumber] = useState<number|null>(null);
  const [sending,setSending] = useState(false);
  const moveTimeout = useRef<ReturnType<typeof setTimeout> | null>(null);
  const clearMove = () => {
    if (moveTimeout.current) clearTimeout(moveTimeout.current);
    moveTimeout.current = null;
    setPendingNumber(null);
    setSending(false);
  };
  const failures = useRef(0);
  const pending = useRef(false);
  const wsRef = useRef<WebSocket | null>(null);
  const lastMessage = useRef(0);
  const pingIntervalRef = useRef<any>(null);
  const reconnectTimeoutRef = useRef<any>(null);

  // Auto-reconnect on mount if we had an active session
  useEffect(() => {
    // Migrate a pre-upgrade room once, then keep independent tabs isolated.
    for (const key of ['bingo_roomCode', 'bingo_guestToken', 'bingo_playerId']) {
      const old = localStorage.getItem(key);
      if (old && !sessionStorage.getItem(key)) sessionStorage.setItem(key, old);
      localStorage.removeItem(key);
    }
    const cachedRoom = sessionStorage.getItem('bingo_roomCode');
    const cachedToken = sessionStorage.getItem('bingo_guestToken');
    const cachedPlayerId = sessionStorage.getItem('bingo_playerId');

    if (authUser && cachedRoom && cachedToken && cachedPlayerId) {
      setPlayerId(cachedPlayerId);
      setIsReconnecting(true);
      connectAndJoin(cachedRoom, cachedToken, cachedPlayerId);
    }

    const resume = () => {
      if (document.hidden) return;
      const current = wsRef.current;
      if (current?.readyState === WebSocket.OPEN && Date.now()-lastMessage.current > 30000) {
        current.close();
      } else if (current?.readyState === WebSocket.CLOSED) {
        const code = sessionStorage.getItem('bingo_roomCode');
        const token = sessionStorage.getItem('bingo_guestToken');
        const id = sessionStorage.getItem('bingo_playerId');
        if (code && token && id) connectAndJoin(code,token,id);
      }
    };
    document.addEventListener('visibilitychange',resume);
    window.addEventListener('online',resume);
    return () => {
      document.removeEventListener('visibilitychange',resume);
      window.removeEventListener('online',resume);
      cleanupWebSocket();
    };
  }, []);

  // Sync playerName when authUser changes
  useEffect(() => {
    if (authUser?.username) {
      setPlayerName(authUser.username);
    }
  }, [authUser]);

  const cleanupWebSocket = () => {
    clearMove();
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
      if (Date.now() - lastMessage.current > 45000) {
        socket.close();
      } else if (socket.readyState === WebSocket.OPEN) {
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
    const wsUrl = `${protocol}//${window.location.host}/ws/games/${targetRoomCode}/?token=${encodeURIComponent(guestToken)}`;
    const socket = new WebSocket(wsUrl);
    const initialTimeout = window.setTimeout(() => socket.close(), 15000);
    wsRef.current = socket;

    socket.onopen = () => {
      // Wait for the authoritative board before enabling input.
      lastMessage.current = Date.now();
      setupPing(socket);
    };

    socket.onmessage = (event) => {
      try {
        lastMessage.current = Date.now();
        const message = JSON.parse(event.data);
        const { type, payload } = message;

        switch (type) {
          case 'ROOM_UPDATED': {
            const { room: updatedRoom } = payload;
            clearTimeout(initialTimeout);
            clearMove();
            setConnectionStatus('connected');
            failures.current = 0;
            setIsReconnecting(false);
            setPlayerId(assignedPlayerId);
            setRoom(updatedRoom);
            setError(null);
            break;
          }
          case 'connection_status':
            setRoom(previous => previous && ({
              ...previous,
              players: previous.players.map(p => p.id === message.player_id
                ? { ...p, isConnected: message.is_connected } : p),
            }));
            break;
          case 'error': {
            clearMove();
            setError(message.error?.message || 'A game error occurred.');
            sfx.playError();
            setIsReconnecting(false);

            break;
          }
          case 'pong':
            break;
        }
      } catch (err) {
        console.error('[WS] Message parse error:', err);
      }
    };

    socket.onclose = async event => {
      clearTimeout(initialTimeout);
      clearInterval(pingIntervalRef.current);
      clearMove();
      setConnectionStatus('disconnected');
      const endSession = (message:string) => {
        cleanupWebSocket();
        cleanupSessionCache();
        setRoom(null);
        setIsReconnecting(false);
        setError(message);
      };
      if (event.code === 4001 || event.code === 4003) {
        endSession('Your session ended. Please join a new room.');
        return;
      }
      // A failed upgrade may hide the server's close code. Only discard the
      // session on a definitive response from our own authenticated room API.
      try {
        const response = await fetch('/api/rooms/'+targetRoomCode+'/', {
          headers:{Authorization:'GuestToken '+guestToken},
          cache:'no-store', signal:AbortSignal.timeout(5000),
        });
        const data = await response.json();
        if (wsRef.current !== socket) return;
        const code = data?.error?.code;
        if (response.status===404 && code==='ROOM_NOT_FOUND') {
          endSession('This room is no longer available. Join a new room to play.');
          return;
        }
        if ((response.status===401 && code==='UNAUTHORIZED') ||
            (response.status===403 && code==='PLAYER_NOT_IN_ROOM')) {
          endSession('Your session ended. Please join a new room.');
          return;
        }
        if (response.ok && data?.room?.code===targetRoomCode) {
          setRoom(data.room);
          setIsReconnecting(false);
        }
      } catch {
        // Offline, gateway HTML and timeouts are transient. Never replay a move.
      }
      if (wsRef.current !== socket) return;
      failures.current++;
      reconnectTimeoutRef.current = setTimeout(() => {
        if (wsRef.current === socket) connectAndJoin(targetRoomCode, guestToken, assignedPlayerId);
      }, Math.min(750 * 2 ** Math.min(failures.current-1,4), 10000));
    };

    socket.onerror = (err) => {
      console.error('[WS] Connection error:', err);
      setConnectionStatus('disconnected');
    };
  };

  const cleanupSessionCache = () => {
    sessionStorage.removeItem('bingo_roomCode');
    sessionStorage.removeItem('bingo_playerId');
    sessionStorage.removeItem('bingo_guestToken');
  };

  // ── Auth Handlers ─────────────────────────────────────────────────────────────
  const handleAuthSuccess = (user: AuthUser) => {
    setError(null);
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
    setError(null);
    setAuthUser(guestUser);
    localStorage.setItem('bingo_authUser', JSON.stringify(guestUser));
    setPlayerName(nickname);
    localStorage.setItem('bingo_playerName', nickname);
  };

  const handleLogout = () => {
    if (pending.current) return;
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
  const enterRoom = async (path: string, extra: Record<string, string> = {}) => {
    if (pending.current) return;
    pending.current = true;
    setError(null);
    setConnectionStatus('connecting');
    try {
      const res = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ display_name: playerName.trim(), ...extra }),
        signal: AbortSignal.timeout(15000),
      });
      if (res.status === 404) {
        const detail = await res.json().catch(()=>null);
        setError(detail?.error?.code === 'ROOM_NOT_FOUND'
          ? 'Room not found. Check the six-character code with the host.'
          : 'The game service is unavailable. Refresh the page and try again.');
        setConnectionStatus('disconnected');
        return;
      }
      const data = await res.json();
      if (!res.ok || !data.success) {
        setError(data.error?.message || 'Could not enter the room.');
        setConnectionStatus('disconnected');
        sfx.playError();
        return;
      }
      const { room: joined, player, guest_token } = data;
      if (authUser?.isGuest) {
        const guest = {...authUser, username: playerName.trim()};
        setAuthUser(guest);
        localStorage.setItem('bingo_authUser', JSON.stringify(guest));
      }
      setRoom(joined);
      setPlayerId(player.id);
      sessionStorage.setItem('bingo_roomCode', joined.code);
      sessionStorage.setItem('bingo_playerId', player.id);
      sessionStorage.setItem('bingo_guestToken', guest_token);
      localStorage.setItem('bingo_playerName', playerName.trim());
      failures.current = 0;
      connectAndJoin(joined.code, guest_token, player.id);
    } catch {
      setError('Connection error. Please try again.');
      setConnectionStatus('disconnected');
      sfx.playError();
    } finally {
      pending.current = false;
    }
  };

  const handleCreateRoom = () => enterRoom('/api/rooms/create/');
  const handleJoinRoom = () => enterRoom('/api/rooms/join/', {
    room_code: roomCodeInput.trim().toUpperCase(),
  });
  const handleStartVsComputer = () => enterRoom('/api/games/guest/start/', {
    game_mode: 'VS_COMPUTER',
  });

  const roomAction = async (action: 'start' | 'play-again') => {
    if (!room || pending.current || connectionStatus !== 'connected') return;
    pending.current = true;
    setSending(true);
    setError(null);
    try {
      const response = await fetch(`/api/rooms/${room.code}/${action}/`, {
        method:'POST',
        headers: {Authorization: 'GuestToken ' + sessionStorage.getItem('bingo_guestToken')},
        signal:AbortSignal.timeout(12000),
      });
      if (response.status === 404) {
        const detail = await response.json().catch(()=>null);
        if (detail?.error?.code === 'ROOM_NOT_FOUND') {
          cleanupWebSocket();
          cleanupSessionCache();
          setRoom(null);
          setConnectionStatus('disconnected');
          setError('This room is no longer available. Join a new room to play.');
          return;
        }
        throw new Error('Game route unavailable');
      }
      const data = await response.json();
      if (!data.success) {
        clearMove();
        setError(data.error?.message || 'Could not start the game.');
      } else {
        setSending(false);
      }
    } catch {
      clearMove();
      setError('Could not confirm the game status. Reconnecting...');
      wsRef.current?.close();
    } finally {
      pending.current = false;
    }
  };

  const handleSelectNumber = (num: number) => {
    const socket = wsRef.current;
    if (socket?.readyState !== WebSocket.OPEN || moveTimeout.current ||
        room?.currentTurnPlayerId !== playerId || room.selectedNumbers.includes(num)) return;
    setSending(true);
    setPendingNumber(num);
    moveTimeout.current = setTimeout(() => socket.close(), 10000);
    socket.send(JSON.stringify({type:'select_number',number:num}));
  };

  const handleLeaveRoom = async () => {
    if (isReconnecting) cleanupWebSocket();
    if (room?.status === 'WAITING') {
      try {
        const res = await fetch(`/api/rooms/${room.code}/leave/`, {
          method: 'POST',
          headers: { Authorization: `GuestToken ${sessionStorage.getItem('bingo_guestToken')}` },
          signal: AbortSignal.timeout(10000),
        });
        if (!res.ok && ![401, 403, 404].includes(res.status)) {
          setError('Room changed. Please try leaving again.');
          return;
        }
      } catch {
        setError('Could not leave the lobby. Check your connection and retry.');
        return;
      }
    }
    setError(null);
    setConnectionStatus('disconnected');
    setIsReconnecting(false);
    cleanupWebSocket();
    cleanupSessionCache();
    setRoom(null);
    setRoomCodeInput('');
  };

  const busy = sending || connectionStatus !== 'connected';
  const shared = {playerId, onLeaveRoom:handleLeaveRoom, busy};
  return <div className={room?.status==='ACTIVE' && !isReconnecting ? 'shell playing' : 'shell'}>
    <header className="row">
      <div className="brand" aria-label="Bingo">{[...'BINGO'].map(l=><b key={l}>{l}</b>)}</div>
      <div className="row end">
        <button className="ghost" aria-label="How to play" onClick={()=>rules.current?.showModal()}><CircleHelp/><span>How to play</span></button>
        <button id="btn-toggle-mute" className="ghost" aria-label={muted?'Enable sound':'Mute sound'}
          onClick={()=>{localStorage.setItem('bingo_muted',String(!muted));setMuted(!muted);}}>
          {muted?<VolumeX/>:<Volume2/>}
        </button>
      </div>
    </header>
    <main>
      {isReconnecting ? <section className="paper lobby" role="status">
        <h2>Rejoining your game…</h2><p>Restoring your board and the latest calls.</p>
        <button className="ghost" onClick={handleLeaveRoom}>Cancel</button>
      </section> : !authUser ?
        <LoginView onAuthSuccess={handleAuthSuccess} onGuestPlay={handleGuestPlay} error={error}/> :
      !room ? <HomeView playerName={playerName} setPlayerName={setPlayerName}
        roomCodeInput={roomCodeInput} setRoomCodeInput={setRoomCodeInput}
        onCreateRoom={handleCreateRoom} onJoinRoom={handleJoinRoom} onStartVsComputer={handleStartVsComputer}
        onLogout={handleLogout} authUser={authUser} error={error} busy={connectionStatus==='connecting'}/> :
      room.status==='WAITING' ? <WaitingView {...shared} room={room} onStartGame={()=>roomAction('start')}/> :
      room.status==='ACTIVE' ? <GameView {...shared} reconnecting={connectionStatus!=='connected'} room={room} pendingNumber={pendingNumber} onSelectNumber={handleSelectNumber}/> :
      <WinnerView {...shared} room={room} onPlayAgain={()=>roomAction('play-again')}/>}
    </main>
    {!isReconnecting && (connectionStatus==='connecting'||(room&&connectionStatus==='disconnected')) &&
      <div className="toast" role="status">{room?'Connecting to room…':'Setting up your game…'}</div>}
    {room && error && <div className="toast" role="alert">{error}
      <button onClick={()=>setError(null)} aria-label="Dismiss"><X/></button></div>}
    <dialog ref={rules} aria-labelledby="rules-title">
      <h2 id="rules-title">How to play</h2>
      <ol>
        <li>Each player gets the numbers 1–25 in a different order.</li>
        <li>On your turn, choose an unmarked number. It gets marked on every board.</li>
        <li>Finish a row, column or diagonal to earn a letter. The same square can count toward several lines.</li>
        <li>Complete five lines to win. Players who finish on the same call share first place.</li>
      </ol>
      <button className="primary" onClick={()=>rules.current?.close()}>Got it</button>
    </dialog>
  </div>;
}
