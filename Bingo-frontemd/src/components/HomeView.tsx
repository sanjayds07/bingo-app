import React from 'react';
import {ArrowRight, Bot, LogOut, Users} from 'lucide-react';
import type {AuthUser} from './LoginView';

interface Props {
  playerName:string;
  setPlayerName:(name:string)=>void;
  roomCodeInput:string;
  setRoomCodeInput:(code:string)=>void;
  onCreateRoom:()=>void;
  onJoinRoom:()=>void;
  onStartVsComputer:()=>void;
  onLogout:()=>void;
  authUser:AuthUser;
  error:string|null;
  busy:boolean;
}

export default function HomeView(p:Props) {
  const invalid = p.playerName.trim().length < 2 || p.busy;
  return <section className="menu">
    <div className="profile row">
      <span className="avatar">{p.playerName.trim()[0]?.toUpperCase() || '?'}</span>
      <div><small>{p.authUser.isGuest?'Guest player':'Signed in'}</small>
        {p.authUser.isGuest ? <input aria-label="Player name" id="input-player-name" maxLength={32}
          value={p.playerName} disabled={p.busy} onChange={e=>p.setPlayerName(e.target.value)}/> : <strong>{p.playerName}</strong>}
      </div>
      <button className="ghost" id="btn-logout" onClick={p.onLogout} disabled={p.busy}><LogOut/> Sign out</button>
    </div>
    <h1>Choose your game</h1>
    <div className="modes">
      <button className="mode" id="btn-create-room" onClick={p.onCreateRoom} disabled={invalid}>
        <Users/><strong>Host a room</strong><span>Invite friends with a private code.</span><ArrowRight/>
      </button>
      <button className="mode" id="btn-play-computer" onClick={p.onStartVsComputer} disabled={invalid}>
        <Bot/><strong>Play computer</strong><span>Jump into a solo match.</span><ArrowRight/>
      </button>
    </div>
    <form className="paper join" onSubmit={e=>{e.preventDefault();if(!invalid && p.roomCodeInput.length===6)p.onJoinRoom();}}>
      <label>Have a room code?<input id="input-room-code" placeholder="ABC123" value={p.roomCodeInput}
        required autoComplete="off" minLength={6} disabled={p.busy}
        onChange={e=>p.setRoomCodeInput(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g,'').slice(0,6))}/></label>
      <button className="primary" id="btn-join-room" disabled={invalid||p.roomCodeInput.length!==6}>Join room <ArrowRight/></button>
    </form>
    {(p.error || p.playerName.trim().length<2) && <p role="alert">{p.error||'Use at least two characters for your name.'}</p>}
  </section>;
}
