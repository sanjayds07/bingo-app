import React from 'react';
import { motion } from 'motion/react';
import { Trophy, RefreshCw, LogOut, ArrowRight, Star, Award, ShieldAlert } from 'lucide-react';
import { GameRoom } from '../types';
import { sfx } from './SoundEffects';

interface WinnerViewProps {
  room: GameRoom;
  playerId: string;
  onPlayAgain: () => void;
  onLeaveRoom: () => void;
}

export default function WinnerView({
  room,
  playerId,
  onPlayAgain,
  onLeaveRoom,
}: WinnerViewProps) {
  // Sort players by BINGO progress count
  const sortedPlayers = [...room.players].sort((a, b) => b.bingoCount - a.bingoCount);
  const absoluteWinner = room.players.find((p) => p.id === room.winnerId);
  const isMeWinner = room.winnerId === playerId;
  const isHost = room.hostId === playerId;

  // Sound effects play once on load
  React.useEffect(() => {
    if (isMeWinner) {
      sfx.playVictory();
    } else {
      sfx.playLineComplete();
    }
  }, [isMeWinner]);

  return (
    <div className="w-full max-w-xl mx-auto glass rounded-3xl border border-white/15 p-6 md:p-8 text-center relative overflow-hidden shadow-2xl text-white">
      
      {/* Decorative stars behind */}
      <div className="absolute inset-0 pointer-events-none opacity-5 flex items-center justify-center">
        <Star className="w-64 h-64 text-indigo-300 animate-spin" style={{ animationDuration: '40s' }} />
      </div>

      {/* Triumphant Cup */}
      <div className="relative mb-6">
        <motion.div
          initial={{ scale: 0.3, y: 50, opacity: 0 }}
          animate={{ scale: 1, y: 0, opacity: 1 }}
          transition={{ type: 'spring', stiffness: 260, damping: 20 }}
          className="inline-flex items-center justify-center w-24 h-24 rounded-full bg-gradient-to-br from-amber-300 via-amber-400 to-amber-500 text-white shadow-lg shadow-amber-500/30"
        >
          <Trophy className="w-12 h-12 stroke-[1.5] drop-shadow-sm" />
        </motion.div>
        
        {/* Floating star particles */}
        <div className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-4 flex justify-between w-32">
          <span className="w-2 h-2 rounded-full bg-amber-400 animate-ping" />
          <span className="w-3 h-3 rounded-full bg-indigo-500 animate-pulse delay-75" />
          <span className="w-2 h-2 rounded-full bg-fuchsia-400 animate-ping delay-150" />
        </div>
      </div>

      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
      >
        <span className="text-[10px] font-bold uppercase tracking-widest text-indigo-300 bg-indigo-500/10 border border-indigo-500/20 px-3 py-1 rounded-full">
          Game Completed
        </span>
        
        <h2 className="text-3xl font-display font-black text-white mt-4 leading-tight">
          {isMeWinner ? '🎉 BINGO! YOU WON!' : `🏆 ${absoluteWinner?.name || 'Someone'} Won!`}
        </h2>
        <p className="text-sm text-slate-300 mt-2">
          Completed all 5 letters of BINGO on this session!
        </p>
      </motion.div>

      {/* Leaderboard/Standings Card */}
      <div className="bg-white/5 border border-white/10 rounded-2xl p-5 my-8 text-left">
        <h3 className="text-[10px] font-bold text-slate-300 uppercase tracking-widest mb-3.5 flex items-center gap-1.5">
          <Award className="w-4 h-4 text-indigo-400" />
          Final Standings
        </h3>

        <div className="space-y-3">
          {sortedPlayers.map((p, idx) => {
            const isWinner = p.id === room.winnerId;
            const isMe = p.id === playerId;
            
            return (
              <div
                key={p.id}
                className={`flex items-center justify-between p-3 rounded-xl border ${
                  isWinner
                    ? 'bg-amber-500/10 border-amber-500/20 text-amber-300 font-semibold'
                    : isMe
                    ? 'bg-indigo-500/10 border-indigo-500/20 text-white font-medium'
                    : 'bg-white/5 border-white/5 text-slate-200'
                }`}
              >
                <div className="flex items-center gap-3">
                  <span className="font-mono text-xs font-bold text-slate-400 w-4 text-center">
                    {idx + 1}
                  </span>
                  <span className="text-sm">
                    {p.name} {isMe && <span className="text-xs font-semibold opacity-75">(You)</span>}
                  </span>
                </div>
                
                <div className="flex items-center gap-3">
                  {isWinner && (
                    <span className="text-[9px] bg-amber-500 text-white font-extrabold px-2 py-0.5 rounded uppercase tracking-wider">
                      Winner
                    </span>
                  )}
                  <span className="font-display font-bold text-sm tracking-widest">
                    {['B', 'I', 'N', 'G', 'O'].map((letter, letterIdx) => {
                      const completed = letterIdx < p.bingoCount;
                      return (
                        <span
                          key={letter}
                          className={completed ? 'text-indigo-400 font-extrabold' : 'text-slate-600/70'}
                        >
                          {letter}
                        </span>
                      );
                    })}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Buttons */}
      <div className="flex flex-col gap-3">
        {isHost ? (
          <button
            id="btn-host-replay"
            onClick={onPlayAgain}
            className="w-full flex items-center justify-center gap-2 py-3.5 bg-indigo-600 hover:bg-indigo-700 text-white font-display font-extrabold text-sm uppercase tracking-wider rounded-xl shadow-md hover:shadow-lg hover:scale-[1.01] transition-all cursor-pointer"
          >
            <RefreshCw className="w-5 h-5" />
            Play Another Round!
          </button>
        ) : (
          <div className="bg-white/5 border border-white/10 rounded-2xl p-3.5 text-xs text-indigo-300 leading-relaxed text-center mb-1 flex items-center justify-center gap-2">
            <span className="w-1.5 h-1.5 bg-indigo-400 rounded-full animate-bounce" />
            <span>Awaiting Host to start another session...</span>
          </div>
        )}

        <button
          id="btn-exit-game"
          onClick={onLeaveRoom}
          className="w-full flex items-center justify-center gap-2 py-3 bg-white/5 hover:bg-white/10 text-slate-300 hover:text-white font-semibold text-xs uppercase tracking-wider rounded-xl border border-white/10 transition-colors cursor-pointer"
        >
          <LogOut className="w-4 h-4" />
          Exit Room
        </button>
      </div>
    </div>
  );
}
