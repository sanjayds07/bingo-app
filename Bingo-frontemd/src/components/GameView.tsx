import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import { Crown, Wifi, WifiOff, Volume2, VolumeX, History, Send, ArrowRight, UserCheck, ShieldAlert, BadgeCheck, RefreshCw } from 'lucide-react';
import { GameRoom, PlayerBoard, BoardCell } from '../types';
import { sfx } from './SoundEffects';
import { AuthUser } from './LoginView';

interface GameViewProps {
  room: GameRoom;
  playerId: string;
  onSelectNumber: (num: number) => void;
  onLeaveRoom: () => void;
  authUser?: AuthUser;
}

export default function GameView({
  room,
  playerId,
  onSelectNumber,
  onLeaveRoom,
  authUser,
}: GameViewProps) {
  const [isMuted, setIsMuted] = useState(false);

  const myBoard: PlayerBoard | undefined = room.boards[playerId];
  const myPlayer = room.players.find((p) => p.id === playerId);
  const isMyTurn = room.currentTurnPlayerId === playerId;
  const currentTurnPlayer = room.players.find((p) => p.id === room.currentTurnPlayerId);

  // Sound play guard helper
  const handleMarkNumber = (cell: BoardCell) => {
    if (!isMyTurn) return;
    if (cell.isMarked) return;
    if (room.selectedNumbers.includes(cell.value)) return;

    if (!isMuted) sfx.playMark();
    onSelectNumber(cell.value);
  };

  const toggleMute = () => {
    setIsMuted(!isMuted);
  };

  // Letters of BINGO to highlight based on my bingoCount (max 5)
  const letters = ['B', 'I', 'N', 'G', 'O'];
  const bingoCount = myPlayer?.bingoCount || 0;

  // Last selected number
  const lastSelectedNum = room.selectedNumbers.length > 0
    ? room.selectedNumbers[room.selectedNumbers.length - 1]
    : null;

  return (
    <div className="w-full flex flex-col gap-4 min-h-screen">
      {/* HUD Header */}
      <div className="w-full bg-slate-950/60 backdrop-blur-md border-b border-white/10 shadow-md p-2 px-3 md:px-8 flex items-center justify-between gap-1.5 md:gap-4 text-white sticky top-0 z-30">
        <div className="flex items-center gap-2">
          <div className="px-2 py-0.5 bg-white/5 border border-white/10 rounded-lg text-[10px] sm:text-xs font-mono font-bold text-slate-200 tracking-wider">
            ROOM: {room.code}
          </div>
          <div className="flex items-center gap-1">
            <span className={`w-1.5 h-1.5 rounded-full ${myPlayer?.isConnected ? 'bg-emerald-400 animate-pulse' : 'bg-rose-500'}`} />
            <span className="text-[9px] text-slate-300 font-medium hidden sm:inline">
              {myPlayer?.isConnected ? 'Sync Active' : 'Disconnected'}
            </span>
          </div>
          {/* Registered user badge */}
          {authUser && !authUser.isGuest && (
            <div className="hidden xs:flex items-center gap-1 px-1.5 py-0.5 bg-indigo-500/10 border border-indigo-500/20 rounded-lg text-[9px] font-bold text-indigo-300 uppercase tracking-wider">
              <BadgeCheck className="w-2.5 h-2.5 text-indigo-400" />
              <span>{authUser.username}</span>
            </div>
          )}
        </div>

        {/* Dynamic Turn Announcement Banner */}
        <div className="flex items-center gap-1">
          {isMyTurn ? (
            <div className="flex items-center gap-1 bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 px-2 py-0.5 rounded-lg text-[9px] sm:text-[10px] font-bold tracking-wider animate-pulse uppercase">
              <UserCheck className="w-3 h-3 text-emerald-400" />
              <span>Your Turn<span className="hidden sm:inline">! Choose a number</span></span>
            </div>
          ) : currentTurnPlayer?.name === 'Computer' ? (
            <div className="flex items-center gap-1 bg-violet-500/10 border border-violet-500/20 text-violet-300 px-2 py-0.5 rounded-lg text-[9px] sm:text-[10px] font-bold tracking-wider animate-pulse uppercase">
              <RefreshCw className="w-3 h-3 animate-spin text-violet-400" />
              <span>Comp's Turn<span className="hidden sm:inline"> (Thinking)</span></span>
            </div>
          ) : (
            <div className="flex items-center gap-1 bg-white/5 border border-white/10 text-slate-300 px-2 py-0.5 rounded-lg text-[9px] sm:text-[10px] font-semibold tracking-wide">
              <span className="w-1 h-1 bg-indigo-400 rounded-full animate-bounce" />
              <span>Turn: <strong>{currentTurnPlayer?.name || 'Player'}</strong></span>
            </div>
          )}
        </div>

        {/* Audio controls + Leave button */}
        <div className="flex items-center gap-1.5">
          <button
            id="btn-toggle-mute"
            onClick={toggleMute}
            className="w-7 h-7 flex items-center justify-center rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-slate-300 hover:text-white cursor-pointer transition-colors"
            title={isMuted ? 'Unmute Sounds' : 'Mute Sounds'}
          >
            {isMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
          </button>
          <button
            id="btn-quit-game"
            onClick={onLeaveRoom}
            className="px-2 py-1 rounded-lg text-[9px] sm:text-[10px] font-bold bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-300 hover:text-white cursor-pointer transition-all"
          >
            Quit<span className="hidden sm:inline"> Match</span>
          </button>
        </div>
      </div>

      {/* Main Grid + Sidebar Layout Wrapper */}
      <div className="w-full max-w-6xl mx-auto px-2 sm:px-4 py-3 md:py-6">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-10 items-stretch">
        {/* LEFT COLUMN: BINGO CARD */}
        <div className="lg:col-span-7 flex flex-row gap-2 md:gap-4 lg:gap-5 max-w-xs sm:max-w-md lg:max-w-xl mx-auto w-full items-stretch justify-center">
          {/* Card 1: 5x5 Interactive Board Grid */}
          <div className="flex-grow bg-white/5 backdrop-blur-md border border-white/10 shadow-xl rounded-3xl p-3 md:p-5 lg:p-6 relative overflow-hidden text-white">
            {myBoard ? (
              <div className="grid grid-cols-5 gap-1 md:gap-2 lg:gap-3">
                {myBoard.grid.map((row, rIdx) =>
                  row.map((cell, cIdx) => {
                    const isSelectedJustNow = cell.value === lastSelectedNum;
                    const canClick = isMyTurn && !cell.isMarked && !room.selectedNumbers.includes(cell.value);
                    
                    return (
                      <button
                        key={`${rIdx}-${cIdx}`}
                        id={`grid-cell-${rIdx}-${cIdx}`}
                        disabled={!canClick}
                        onClick={() => handleMarkNumber(cell)}
                        className={`aspect-square w-full rounded-lg md:rounded-xl font-display text-sm md:text-base lg:text-xl font-bold flex flex-col items-center justify-center relative transition-all duration-300 border shadow-sm ${
                          cell.isMarked
                            ? isSelectedJustNow
                              ? 'bg-gradient-to-br from-amber-500 to-amber-600 border border-amber-400 text-white scale-95 ring-4 ring-amber-500/30'
                              : 'bg-gradient-to-br from-indigo-600 to-indigo-700 border border-indigo-500 text-white shadow-lg scale-95'
                            : canClick
                            ? 'bg-white/5 hover:bg-white/15 border border-white/10 hover:border-indigo-500/50 text-white cursor-pointer hover:shadow-lg active:scale-95'
                            : 'bg-white/5 border border-white/5 text-slate-500/60 cursor-not-allowed'
                        }`}
                      >
                        {cell.value}

                        {/* Tiny checkmark if marked */}
                        {cell.isMarked && (
                          <span className="absolute bottom-1 right-1 text-[7px] md:text-[9px] lg:text-xs text-white/85 font-bold">
                            ✓
                          </span>
                        )}
                        {/* Display indicator if selected on this turn */}
                        {isSelectedJustNow && (
                          <span className="absolute top-1 left-1 bg-white text-amber-600 text-[5px] md:text-[7px] lg:text-[10px] px-0.5 py-0.5 rounded font-extrabold shadow-sm uppercase scale-90">
                            Last
                          </span>
                        )}
                      </button>
                    );
                  })
                )}
              </div>
            ) : (
              <div className="py-20 text-center text-slate-400">
                Board generator error. Attempting to reload state...
              </div>
            )}
          </div>

          {/* Card 2: Vertical Column Letters B-I-N-G-O as separate card */}
          <div className="w-8 md:w-14 lg:w-18 bg-white/5 backdrop-blur-md border border-white/10 shadow-xl rounded-2xl md:rounded-3xl p-1 md:p-2 lg:p-3 flex flex-col justify-between gap-1.5 md:gap-2 lg:gap-3 text-center text-white">
            {letters.map((letter, idx) => {
              const isLit = idx < bingoCount;
              const letterColors = [
                isLit ? 'bg-indigo-600 text-white shadow-indigo-500/20 shadow-lg border border-white/15 scale-105' : 'bg-white/5 text-slate-400/80 border border-white/5',
                isLit ? 'bg-violet-600 text-white shadow-violet-500/20 shadow-lg border border-white/15 scale-105' : 'bg-white/5 text-slate-400/80 border border-white/5',
                isLit ? 'bg-fuchsia-600 text-white shadow-fuchsia-500/20 shadow-lg border border-white/15 scale-105' : 'bg-white/5 text-slate-400/80 border border-white/5',
                isLit ? 'bg-pink-600 text-white shadow-pink-500/20 shadow-lg border border-white/15 scale-105' : 'bg-white/5 text-slate-400/80 border border-white/5',
                isLit ? 'bg-rose-600 text-white shadow-rose-500/20 shadow-lg border border-white/15 scale-105' : 'bg-white/5 text-slate-400/80 border border-white/5',
              ];
              return (
                <motion.div
                  key={letter}
                  id={`bingo-letter-header-${letter}`}
                  animate={{ scale: isLit ? 1.08 : 1 }}
                  className={`flex-grow flex items-center justify-center rounded-lg md:rounded-xl font-display text-sm md:text-lg lg:text-2xl font-black transition-all duration-300 ${letterColors[idx]}`}
                >
                  {letter}
                </motion.div>
              );
            })}
          </div>
        </div>

        {/* RIGHT COLUMN: LEADERS & GAME PROGRESS SIDEBAR */}
        <div className="lg:col-span-5 flex flex-col gap-3 lg:gap-4 w-full">
          
          {/* Active Callout Number Bubble */}
          <div className="bg-white/5 backdrop-blur-md border border-white/10 rounded-2xl p-3 lg:p-4 shadow-md relative overflow-hidden text-white">
            <div className="absolute top-0 right-0 w-24 h-24 bg-indigo-500/10 rounded-full blur-xl pointer-events-none" />
            
            <p className="text-[9px] lg:text-[10px] font-bold uppercase tracking-widest text-indigo-300/80 mb-1 lg:mb-1.5">
              Current Drawn Ball
            </p>
            <div className="flex items-center gap-3">
              <div className="w-10 lg:w-14 lg:h-14 rounded-full bg-white/10 border border-white/15 flex items-center justify-center text-white text-lg lg:text-2xl font-display font-black shadow-md">
                {lastSelectedNum !== null ? lastSelectedNum : '—'}
              </div>
              <div>
                <p className="text-xs lg:text-sm font-bold text-white leading-snug">
                  {lastSelectedNum !== null
                    ? `Number ${lastSelectedNum} selected!`
                    : 'Awaiting first number...'}
                </p>
                <p className="text-[9px] lg:text-[11px] text-indigo-300/50 mt-0.5 font-medium">
                  {isMyTurn ? 'Your turn to draw!' : `Wait for ${currentTurnPlayer?.name || 'player'}`}
                </p>
              </div>
            </div>
          </div>

          {/* Leaders Board Scorecard */}
          <div className="bg-white/5 backdrop-blur-md border border-white/10 shadow-md rounded-2xl p-3 lg:p-4 text-white">
            <h3 className="text-[9px] lg:text-[10px] font-bold uppercase tracking-widest text-slate-300/80 mb-2 lg:mb-3 pb-1 border-b border-white/10">
              Player Standings
            </h3>

            <div className="space-y-2 lg:space-y-3">
              {room.players.map((p) => {
                const isMe = p.id === playerId;
                const progressPercentage = Math.min((p.bingoCount / 5) * 100, 100);
                
                return (
                  <div key={p.id} className="flex flex-col gap-0.5 p-0.5">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-1.5">
                        {/* Dot Presence indicator */}
                        <span className={`w-1.5 h-1.5 lg:w-2 lg:h-2 rounded-full ${p.isConnected ? 'bg-emerald-400' : 'bg-slate-500'}`} />
                        <span className={`text-[11px] lg:text-sm font-semibold ${isMe ? 'text-indigo-300 font-bold' : 'text-slate-200'}`}>
                          {p.name} {isMe && '(You)'}
                        </span>
                        {p.isHost && <Crown className="w-3 h-3 text-amber-400" />}
                      </div>

                      {/* Display Letters B I N G O filled up */}
                      <div className="flex items-center gap-0.5 font-display text-[9px] lg:text-[10px] font-bold tracking-widest bg-white/5 px-1.5 py-0.5 rounded border border-white/5">
                        {letters.map((letter, idx) => {
                          const active = idx < p.bingoCount;
                          return (
                            <span
                              key={idx}
                              className={active ? 'text-indigo-400 font-black' : 'text-slate-600/70'}
                            >
                              {letter}
                            </span>
                          );
                        })}
                      </div>
                    </div>

                    {/* Progress Bar visual indicator */}
                    <div className="w-full h-0.5 lg:h-1 bg-white/5 rounded-full overflow-hidden border border-white/5">
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${progressPercentage}%` }}
                        className={`h-full ${
                          p.bingoCount >= 5
                            ? 'bg-gradient-to-r from-emerald-400 to-teal-400'
                            : p.bingoCount >= 3
                            ? 'bg-gradient-to-r from-indigo-500 to-violet-500'
                            : 'bg-indigo-500'
                        }`}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* LAST NUMBER CALL OUTS / BEAD HISTORY BANNER */}
          <div className="bg-white/5 border border-white/10 rounded-2xl p-3 lg:p-4 flex flex-col gap-2">
            <div className="flex items-center gap-1.5 text-[9px] lg:text-[10px] font-bold uppercase tracking-widest text-slate-300/80">
              <History className="w-3 h-3 text-indigo-400" />
              <span>Drawn Numbers History ({room.selectedNumbers.length})</span>
            </div>
            
            <div className="flex flex-wrap gap-1.5 lg:gap-2 items-center">
              {room.selectedNumbers.length === 0 ? (
                <span className="text-[10px] lg:text-xs text-slate-400 italic">No numbers drawn yet. Pick any unmarked cell to start!</span>
              ) : (
                room.selectedNumbers.map((num, idx) => {
                  const isLatest = idx === room.selectedNumbers.length - 1;
                  return (
                    <motion.span
                      key={num}
                      initial={{ scale: 0, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      className={`w-6 lg:w-8 h-6 lg:h-8 flex items-center justify-center rounded-full font-display text-[10px] lg:text-xs font-bold shadow-sm border ${
                        isLatest
                          ? 'bg-amber-500 text-white border-amber-400 ring-2 ring-amber-500/30 font-extrabold'
                          : 'bg-white/5 border-white/10 text-slate-200'
                      }`}
                    >
                      {num}
                    </motion.span>
                  );
                })
              )}
            </div>
          </div>

        </div>
      </div>
    </div>
    </div>
  );
}
