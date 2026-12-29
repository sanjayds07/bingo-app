import React, {useState} from 'react';
import {Copy, Crown, LogOut, Play} from 'lucide-react';
import type {GameRoom} from '../types';

interface Props {
  room:GameRoom;
  playerId:string;
  onStartGame:()=>void;
  onLeaveRoom:()=>void;
  busy:boolean;
}
export default function WaitingView({room,playerId,onStartGame,onLeaveRoom,busy}:Props) {
  const [copy,setCopy] = useState('Copy code');
  const host = room.hostId===playerId;
  const needed = Math.max(0,(room.minPlayers??2)-room.players.length);
  async function copyCode() {
    try {await navigator.clipboard.writeText(room.code); setCopy('Copied!');}
    catch {setCopy('Select the code to copy');}
    setTimeout(()=>setCopy('Copy code'),3000);
  }
  return <section className="paper lobby">
    <small>Waiting room</small><h1>Invite your friends</h1>
    <p>Share this code so everyone can join.</p>
    <div className="ticket"><strong>{room.code}</strong>
      <button id="btn-copy-code" className="ghost" onClick={copyCode}><Copy/>{copy}</button></div>
    <h3>Players · {room.players.length}</h3>
    <ul>{room.players.map((person,i)=><li className="row" key={person.id}>
      <span className="avatar">{i+1}</span><strong>{person.name}{playerId===person.id?' (you)':''}</strong>
      {person.isHost && <Crown aria-label="Host"/>}
      <span className="end">{person.isConnected?'Online':'Away'}</span>
    </li>)}</ul>
    <p role="status">{needed ? 'Waiting for '+needed+' more '+(needed===1?'player':'players') : host ? 'Ready when you are.' : 'Waiting for the host to start.'}</p>
    {host && <button id="btn-host-start" className="primary" disabled={busy||!!needed} onClick={onStartGame}><Play/> Start game</button>}
    <button id="btn-leave-lobby" className="ghost" onClick={onLeaveRoom}><LogOut/> Leave room</button>
  </section>;
}
