import React, { useState } from 'react';
import { motion } from 'motion/react';
import { Copy, Check, Users, Crown, LogOut, Play, ShieldAlert, ArrowLeft } from 'lucide-react';
import { GameRoom } from '../types';
import { sfx } from './SoundEffects';

interface WaitingViewProps {
  room: GameRoom;
  playerId: string;
  onStartGame: () => void;
  onLeaveRoom: () => void;
}

export default function WaitingView({
  room,
  playerId,
  onStartGame,
  onLeaveRoom,
}: WaitingViewProps) {
  const [copied, setCopied] = useState(false);

  const copyCode = () => {
    navigator.clipboard.writeText(room.code);
    setCopied(true);
    sfx.playMark();
    setTimeout(() => setCopied(false), 2000);
  };

  const isHost = playerId === room.hostId;
  const canStart = room.players.length >= 2;

  return (
    <div className="w-full max-w-lg mx-auto glass rounded-3xl border border-white/15 p-6 md:p-8 text-white relative overflow-hidden shadow-2xl">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-white/10 mb-6">
        <button
          id="btn-leave-lobby"
          onClick={onLeaveRoom}
          className="flex items-center gap-1.5 px-3 py-1.5 text-slate-300 hover:text-white transition-all rounded-xl hover:bg-white/5 text-sm font-semibold cursor-pointer border border-transparent hover:border-white/10"
        >
          <ArrowLeft className="w-4 h-4" />
          Leave Room
        </button>
        <span className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest text-amber-300 bg-amber-500/10 px-3 py-1 rounded-full border border-amber-500/20 animate-pulse">
          Lobby Waiting
        </span>
      </div>

      {/* Room Code Showcase */}
      <div className="bg-white/5 border border-white/10 rounded-2xl p-6 text-center mb-6">
        <p className="text-[10px] font-bold uppercase tracking-widest text-slate-300/85 mb-1.5">
          Share Room Code with Friends
        </p>
        <div className="flex items-center justify-center gap-3">
          <span className="font-mono text-3xl md:text-4xl font-black tracking-widest text-white drop-shadow">
            {room.code}
          </span>
          <button
            id="btn-copy-code"
            onClick={copyCode}
            className="w-10 h-10 flex items-center justify-center rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 shadow-sm cursor-pointer hover:shadow transition-all text-slate-300 hover:text-white"
            title="Copy Room Code"
          >
            {copied ? <Check className="w-5 h-5 text-emerald-400" /> : <Copy className="w-5 h-5" />}
          </button>
        </div>
        {copied && (
          <p className="text-xs text-emerald-400 font-semibold mt-2 animate-bounce">
            Code copied to clipboard!
          </p>
        )}
      </div>

      {/* Connected Players */}
      <div className="mb-8">
        <div className="flex items-center justify-between mb-4">
          <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-300/80">
            <Users className="w-4 h-4 text-indigo-400" />
            Joined Players ({room.players.length})
          </span>
          <span className="text-[10px] text-slate-400 font-semibold">Minimum of 2 required</span>
        </div>

        <div className="space-y-3">
          {room.players.map((player) => {
            const isMe = player.id === playerId;
            return (
              <div
                key={player.id}
                id={`lobby-player-${player.id}`}
                className={`flex items-center justify-between p-3.5 rounded-xl border transition-all ${
                  isMe
                    ? 'bg-indigo-500/10 border-indigo-500/20 shadow-sm'
                    : 'bg-white/5 border-white/5 hover:border-white/15'
                }`}
              >
                <div className="flex items-center gap-3">
                  {/* Status Indicator Dot */}
                  <span
                    className={`w-2.5 h-2.5 rounded-full ${
                      player.isConnected ? 'bg-emerald-400 ring-4 ring-emerald-400/10' : 'bg-slate-500 ring-4 ring-white/5'
                    }`}
                    title={player.isConnected ? 'Connected' : 'Disconnected'}
                  />
                  <span className="font-semibold text-white text-sm">
                    {player.name} {isMe && <span className="text-xs text-indigo-300 font-bold ml-1">(You)</span>}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  {player.isHost && (
                    <span className="flex items-center gap-1 bg-amber-500/10 border border-amber-500/20 text-amber-300 px-2 py-0.5 rounded-md text-[10px] font-extrabold uppercase tracking-widest">
                      <Crown className="w-3 h-3 text-amber-400" />
                      Host
                    </span>
                  )}
                  {!player.isConnected && (
                    <span className="text-xs text-slate-400 font-semibold italic">Offline</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Action Area */}
      <div>
        {isHost ? (
          <div className="space-y-3">
            <button
              id="btn-host-start"
              onClick={onStartGame}
              disabled={!canStart}
              className={`w-full flex items-center justify-center gap-2.5 py-4 font-display font-extrabold text-sm uppercase tracking-wider rounded-xl cursor-pointer shadow-md transition-all ${
                canStart
                  ? 'bg-indigo-600 hover:bg-indigo-700 hover:scale-[1.01] text-white hover:shadow-lg'
                  : 'bg-white/5 text-slate-500 cursor-not-allowed border border-white/5'
              }`}
            >
              <Play className="w-4 h-4 fill-current" />
              Start Game Session
            </button>
            {!canStart && (
              <div className="flex items-start gap-2.5 bg-amber-500/10 border border-amber-500/20 text-amber-300 p-3.5 rounded-2xl text-xs leading-relaxed">
                <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-400" />
                <span>
                  <strong>Waiting for more players:</strong> You need at least <strong>2 players</strong> to begin. Share the code with a friend to play!
                </span>
              </div>
            )}
          </div>
        ) : (
          <div className="text-center p-4 bg-white/5 border border-white/5 rounded-2xl">
            <div className="flex items-center justify-center gap-2.5 text-slate-300 text-xs font-semibold uppercase tracking-wider animate-pulse">
              <span className="w-2 h-2 bg-indigo-400 rounded-full" />
              <span>Waiting for the Host to start the match...</span>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
