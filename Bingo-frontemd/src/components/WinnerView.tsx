import React, {useEffect} from 'react';
import {Trophy, RotateCcw, Home} from 'lucide-react';
import {GameRoom} from '../types';
import {sfx} from './SoundEffects';
import {Progress} from './GameView';

interface Props {
  room: GameRoom;
  playerId: string;
  onPlayAgain: ()=>void;
  onLeaveRoom: ()=>void;
  busy:boolean;
}

export default function WinnerView({room,playerId,onPlayAgain,onLeaveRoom,busy}:Props) {
  const winners = room.winnerIds ?? (room.winnerId?[room.winnerId]:[]);
  const won = winners.includes(playerId);
  const tied = winners.length>1;
  const players = [...room.players].sort((a,b)=>b.bingoCount-a.bingoCount);
  const champion = players.find(p=>winners.includes(p.id));
  useEffect(()=>{if(won) sfx.playVictory();},[won]);
  return <section className="paper results">
    <div className="prize"><Trophy/></div><small>Final standings · {room.selectedNumbers.length} calls</small>
    <h1>{tied?(won?'You tied for first!':'Shared victory!'):won?'Bingo! You won!':champion?champion.name+' wins!':'Round complete'}</h1>
    <ul>{players.map(p=><li className="row" key={p.id}>
      {winners.includes(p.id)&&<Trophy aria-label="Winner"/>}
      <strong>{p.name}{p.id===playerId?' (you)':''}</strong>
      <span className="end"><Progress count={p.bingoCount}/></span>
    </li>)}</ul>
    {room.hostId===playerId ? <button className="primary" id="btn-host-replay" disabled={busy} onClick={onPlayAgain}><RotateCcw/> Play again</button>
      : <p role="status">Waiting for the host to start a rematch.</p>}
    <button id="btn-exit-game" className="ghost" onClick={onLeaveRoom}><Home/> Back to home</button>
  </section>;
}
