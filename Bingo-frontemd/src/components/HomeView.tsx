import React, { useState } from 'react';
import { motion } from 'motion/react';
import { Play, Plus, UserPlus, Info, CheckCircle2, LogOut, User, BadgeCheck } from 'lucide-react';
import { sfx } from './SoundEffects';
import { AuthUser } from './LoginView';

interface HomeViewProps {
  playerName: string;
  setPlayerName: (name: string) => void;
  roomCodeInput: string;
  setRoomCodeInput: (code: string) => void;
  onCreateRoom: () => void;
  onJoinRoom: () => void;
  onStartVsComputer: () => void;
  onLogout: () => void;
  authUser: AuthUser;
  error: string | null;
}

export default function HomeView({
  playerName,
  setPlayerName,
  roomCodeInput,
  setRoomCodeInput,
  onCreateRoom,
  onJoinRoom,
  onStartVsComputer,
  onLogout,
  authUser,
  error,
}: HomeViewProps) {
  const [showHowToPlay, setShowHowToPlay] = useState(false);

  const handleCreate = () => {
    if (!playerName.trim()) { sfx.playError(); return; }
    sfx.playMark();
    onCreateRoom();
  };

  const handleJoin = () => {
    if (!playerName.trim() || !roomCodeInput.trim()) { sfx.playError(); return; }
    sfx.playMark();
    onJoinRoom();
  };

  const handleStartVsComputer = () => {
    if (!playerName.trim()) { sfx.playError(); return; }
    sfx.playMark();
    onStartVsComputer();
  };

  return (
    <div className="w-full max-w-md mx-auto glass rounded-3xl border border-white/15 p-4 md:p-5 relative overflow-hidden text-white">
      {/* Decorative Blur Spheres */}
      <div className="absolute -top-10 -right-10 w-24 h-24 bg-pink-500/10 rounded-full blur-xl pointer-events-none" />
      <div className="absolute -bottom-10 -left-10 w-24 h-24 bg-indigo-500/10 rounded-full blur-xl pointer-events-none" />

      {/* ── Auth Status Bar ──────────────────────────────────────────────────── */}
      <div className="flex items-center justify-between mb-4 pb-2 border-b border-white/10 relative z-10">
        <div className="flex items-center gap-2">
          <div className={`w-7 h-7 rounded-lg flex items-center justify-center text-white text-xs font-bold shadow-md ${
            authUser.isGuest
              ? 'bg-slate-600/50 border border-slate-500/30'
              : 'bg-gradient-to-br from-indigo-500 to-violet-600 border border-white/15'
          }`}>
            {authUser.username.charAt(0).toUpperCase()}
          </div>
          <div>
            <div className="flex items-center gap-1">
              <span className="text-xs font-bold text-white">{authUser.username}</span>
              {!authUser.isGuest && (
                <BadgeCheck className="w-3.5 h-3.5 text-indigo-400" title="Registered User" />
              )}
            </div>
            <span className="text-[9px] text-slate-400 font-medium">
              {authUser.isGuest ? 'Playing as guest' : 'Registered account'}
            </span>
          </div>
        </div>
        <button
          id="btn-logout"
          onClick={onLogout}
          className="flex items-center gap-1 px-2.5 py-1 text-[10px] font-semibold text-slate-400 hover:text-white bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 rounded-lg transition-all cursor-pointer"
          title="Log out"
        >
          <LogOut className="w-3 h-3" />
          {authUser.isGuest ? 'Change User' : 'Log Out'}
        </button>
      </div>

      {/* Game Logo */}
      <div className="text-center mb-4 relative z-10">
        <motion.div
          initial={{ scale: 0.8, rotate: -5 }}
          animate={{ scale: 1, rotate: 0 }}
          transition={{ type: 'spring', stiffness: 200, damping: 15 }}
          className="inline-flex gap-1.5 mb-2.5"
        >
          {['B', 'I', 'N', 'G', 'O'].map((letter, idx) => {
            const colors = [
              'bg-gradient-to-br from-indigo-500 to-indigo-600 shadow-indigo-500/20',
              'bg-gradient-to-br from-violet-500 to-violet-600 shadow-violet-500/20',
              'bg-gradient-to-br from-fuchsia-500 to-fuchsia-600 shadow-fuchsia-500/20',
              'bg-gradient-to-br from-pink-500 to-pink-600 shadow-pink-500/20',
              'bg-gradient-to-br from-rose-500 to-rose-600 shadow-rose-500/20',
            ];
            return (
              <span
                key={letter}
                id={`logo-letter-${letter}`}
                className={`w-9 h-9 md:w-10 md:h-10 flex items-center justify-center rounded-xl font-display text-base md:text-lg font-black shadow-lg border border-white/15 ${colors[idx % colors.length]}`}
              >
                {letter}
              </span>
            );
          })}
        </motion.div>
        <h1 className="text-xl md:text-2xl font-display font-extrabold text-white tracking-tight mt-0.5 bg-clip-text text-transparent bg-gradient-to-r from-white via-slate-100 to-slate-200">
          Multiplayer Bingo
        </h1>
        <p className="text-[10px] text-slate-300/80 mt-1 font-medium tracking-wide">
          Play with friends in real-time, completely synchronized
        </p>
      </div>

      {error && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-4 p-3 bg-red-500/10 border border-red-500/20 rounded-xl text-red-300 text-[10px] font-semibold tracking-wide"
        >
          {error}
        </motion.div>
      )}

      {/* Input Fields */}
      <div className="space-y-4 relative z-10">
        {/* Nickname field — prefilled but editable for guests */}
        <div>
          <label className="block text-[9px] font-bold text-slate-300/70 uppercase tracking-widest mb-1.5">
            Your Nickname {authUser.isGuest && <span className="text-slate-500">(editable in guest mode)</span>}
          </label>
          <div className="relative">
            <User className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-400" />
            <input
              id="input-player-name"
              type="text"
              placeholder="Enter a nickname"
              maxLength={16}
              value={playerName}
              onChange={(e) => setPlayerName(e.target.value)}
              disabled={!authUser.isGuest}
              className={`w-full pl-9 pr-4 py-2 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/30 focus:border-indigo-400 font-medium text-white transition-all placeholder:text-white/30 text-xs ${
                !authUser.isGuest ? 'opacity-70 cursor-not-allowed' : ''
              }`}
            />
            {!authUser.isGuest && (
              <BadgeCheck className="absolute right-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-indigo-400" title="Username from your account" />
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-0.5">
          {/* Create Room Button */}
          <button
            id="btn-create-room"
            onClick={handleCreate}
            className="group relative flex flex-col items-center justify-center p-4 bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 rounded-xl text-white transition-all cursor-pointer shadow-sm hover:shadow-lg"
          >
            <div className="w-9 h-9 rounded-full bg-white/10 flex items-center justify-center border border-white/10 group-hover:bg-indigo-600 group-hover:border-indigo-500 group-hover:text-white transition-all shadow-md mb-2">
              <Plus className="w-5 h-5" />
            </div>
            <span className="font-display font-bold text-sm tracking-wide text-white">Host Game</span>
            <span className="text-[9px] text-slate-300/60 mt-0.5">Create a private room</span>
          </button>

          {/* Join Room */}
          <div className="flex flex-col p-3 bg-white/5 border border-white/10 rounded-xl">
            <label className="block text-[9px] font-bold text-slate-300/70 uppercase tracking-widest mb-1.5">
              Join Existing Room
            </label>
            <div className="space-y-2">
              <input
                id="input-room-code"
                type="text"
                placeholder="CODE"
                maxLength={6}
                value={roomCodeInput}
                onChange={(e) => setRoomCodeInput(e.target.value.toUpperCase())}
                className="w-full px-2 py-1.5 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-violet-500/30 focus:border-violet-400 font-mono font-bold tracking-wider text-center text-xs text-white uppercase transition-all"
              />
              <button
                id="btn-join-room"
                onClick={handleJoin}
                className="w-full flex items-center justify-center gap-1 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-lg shadow-md hover:shadow-lg hover:scale-[1.01] transition-all cursor-pointer text-[10px] uppercase tracking-wider"
              >
                <UserPlus className="w-3.5 h-3.5" />
                Join Room
              </button>
            </div>
          </div>

          {/* Play vs Computer Button */}
          <button
            id="btn-play-computer"
            onClick={handleStartVsComputer}
            className="group relative flex flex-col items-center justify-center p-4 bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/20 rounded-xl text-white transition-all cursor-pointer shadow-sm hover:shadow-lg col-span-1 md:col-span-2"
          >
            <div className="w-9 h-9 rounded-full bg-white/10 flex items-center justify-center border border-white/10 group-hover:bg-violet-600 group-hover:border-violet-500 group-hover:text-white transition-all shadow-md mb-2">
              <Play className="w-5 h-5 text-violet-400 group-hover:text-white transition-all" />
            </div>
            <span className="font-display font-bold text-sm tracking-wide text-white">Play vs Computer</span>
            <span className="text-[9px] text-slate-300/60 mt-0.5">Single player match vs AI</span>
          </button>
        </div>

        {/* How to Play Accordion */}
        <div className="pt-3 border-t border-white/10">
          <button
            id="btn-toggle-instructions"
            onClick={() => { setShowHowToPlay(!showHowToPlay); sfx.playMark(); }}
            className="w-full flex items-center justify-between py-1.5 text-slate-300 hover:text-white transition-colors cursor-pointer text-[10px] font-semibold uppercase tracking-wider"
          >
            <span className="flex items-center gap-2">
              <Info className="w-4 h-4 text-indigo-400" />
              How to Play & Game Rules
            </span>
            <span className="text-[10px] text-indigo-300 font-bold">
              {showHowToPlay ? 'Hide' : 'Show Rules'}
            </span>
          </button>

          {showHowToPlay && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              className="mt-3 p-4 bg-white/5 rounded-2xl text-slate-200/90 space-y-3.5 text-xs leading-relaxed border border-white/5"
            >
              {[
                { title: '5×5 Randomized Board:', body: 'Every player gets a unique grid with numbers 1–25 shuffled differently.' },
                { title: 'Turn-Based Selection:', body: 'Players take turns picking a number. When picked, it marks on everyone\'s board!' },
                { title: 'B-I-N-G-O Progression:', body: 'Each completed row, column, or diagonal awards one letter of B-I-N-G-O.' },
                { title: 'How to Win:', body: 'First player to complete 5 unique lines — collecting all 5 letters — wins!' },
              ].map(({ title, body }) => (
                <div key={title} className="flex gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  <p><strong>{title}</strong> {body}</p>
                </div>
              ))}
            </motion.div>
          )}
        </div>
      </div>
    </div>
  );
}
