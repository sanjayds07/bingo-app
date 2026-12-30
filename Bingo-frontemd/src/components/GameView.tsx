import React, {useEffect, useRef} from 'react';
import {Check, LogOut, Radio, Users, X} from 'lucide-react';
import type {GameRoom} from '../types';
import {sfx} from './SoundEffects';

interface Props {
  room:GameRoom;
  playerId:string;
  onSelectNumber:(n:number)=>void;
  onLeaveRoom:()=>void;
  busy:boolean;
  reconnecting?:boolean;
  pendingNumber?:number|null;
}

export function Progress({count}:{count:number}) {
  return <span className="progress" aria-label={count+' completed lines'}>
    {[...'BINGO'].map((letter,i)=><b key={letter} className={i<count?'lit':''}>{letter}</b>)}
  </span>;
}

export default function GameView({room,playerId,onSelectNumber,onLeaveRoom,busy,reconnecting,pendingNumber}:Props) {
  const me = room.players.find(p=>p.id===playerId);
  const turn = room.players.find(p=>p.id===room.currentTurnPlayerId);
  const mine = turn?.id===playerId;
  const grid = room.boards[playerId]?.grid;
  const moves = room.selectedNumbers;
  const last = moves[moves.length-1];
  const lines = me?.completedLines || [];
  const previous = useRef({moves:moves.length, lines:lines.length});
  const playerList = useRef<HTMLDialogElement>(null);
  const roster = <ul>{room.players.map(p=><li key={p.id}>
          <div className="row"><strong>{p.name}{p.id===playerId?' (you)':''}</strong>
            <small className="end">{!p.isConnected?'Away':p.id===turn?.id?'Playing':''}</small></div>
          <Progress count={p.bingoCount}/>
        </li>)}</ul>;
  const confirmLeave = useRef<HTMLDialogElement>(null);
  useEffect(()=>{
    if (lines.length>previous.current.lines) sfx.playLineComplete();
    else if (moves.length>previous.current.moves) sfx.playMark();
    previous.current={moves:moves.length,lines:lines.length};
  },[moves.length,lines.length]);
  return <section className="match">
    <div className="matchBar row">
      <small>Room {room.code}</small>
      <button className="ghost mobilePlayers" onClick={()=>playerList.current?.showModal()}><Users/>Players ({room.players.length})</button>
      <button id="btn-quit-game" className="ghost end" onClick={()=>confirmLeave.current?.showModal()}><LogOut/> Leave</button>
    </div>
    <article className="board paper">
      <div className="row boardTop"><h1>Your board</h1><Progress count={lines.length}/></div>
      <div className="turnRow">
        <div role="status" className={'turn '+(mine && !busy?'mine':'')}><Radio/>
          <span>{reconnecting ? 'Reconnecting...' : pendingNumber!=null ? 'Calling '+pendingNumber+'...' : busy ? 'Syncing board...' :
            mine ? 'Your turn - tap a number' : <><b>{turn?.name||'Opponent'}</b>{turn?.isConnected?' is choosing':' is reconnecting'}</>}</span>
        </div>
        <div className="latest" aria-live="polite">Last <strong>{last??'-'}</strong></div>
      </div>
      {grid?.length===5 ? <div className="grid" role="group" aria-label="Your bingo numbers">
        {grid.map((row,r)=>row.map((cell,c)=>{
          const complete=lines.includes('ROW_'+r)||lines.includes('COL_'+c)||
            (r===c&&lines.includes('DIAG_MAIN'))||(r+c===4&&lines.includes('DIAG_ANTI'));
          return <button key={cell.value} id={'grid-cell-'+r+'-'+c}
            className={[cell.isMarked?'marked':'',complete?'complete':'',cell.value===last?'last':'',cell.value===pendingNumber?'pending':''].join(' ')}
            disabled={busy||!mine||cell.isMarked} onClick={()=>onSelectNumber(cell.value)}
            aria-label={cell.value+(cell.isMarked?', marked':'')+(complete?', completed line':'')+(cell.value===last?', last call':'')}>
            {cell.value}{cell.isMarked&&<Check/>}
          </button>;
        }))}
      </div> : <p role="alert">Board unavailable. <button onClick={()=>location.reload()}>Reconnect</button></p>}
      <div className="legend"><span>Marked</span><span>Line</span><span>Last call</span></div>
      <div className="row boardFoot"><strong>{lines.length} / 5 lines</strong><span className="end">{moves.length} / 25 called</span></div>
    </article>
    <aside>
      <article className="paper calls">
        <div className="row"><span className="ball" key={last}>{last??'–'}</span>
          <div><small>Last call</small><h3>{!last?'No calls yet':'Number '+last}</h3></div></div>
        {moves.length>1 && <details><summary>Call history ({moves.length})</summary>
          <ol>{moves.map(n=><li key={n}>{n}</li>)}</ol></details>}
      </article>
      <article className="paper players">
        <h3>Players · {room.players.length}</h3>
        {roster}
      </article>
    </aside>
    <dialog ref={playerList} className="players" aria-label="Players">
      <div className="row"><h2>Players</h2><button className="ghost end" aria-label="Close players" onClick={()=>playerList.current?.close()}><X/></button></div>
      {roster}
    </dialog>
    <dialog ref={confirmLeave} aria-label="Leave game">
      <h2>Leave this game?</h2><p>You’ll lose access to this board. Other players can keep playing.</p>
      <button className="primary" onClick={()=>confirmLeave.current?.close()}>Keep playing</button>
      <button className="ghost" onClick={onLeaveRoom}>Leave game</button>
    </dialog>
  </section>;
}
