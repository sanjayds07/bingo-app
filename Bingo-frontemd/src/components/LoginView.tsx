import React, { useState } from 'react';
import { motion, AnimatePresence } from 'motion/react';
import {
  LogIn,
  UserPlus,
  Play,
  Eye,
  EyeOff,
  AlertCircle,
  CheckCircle,
  ArrowRight,
  Loader2,
  User,
  Mail,
  Lock,
  Sparkles,
} from 'lucide-react';
import { sfx } from './SoundEffects';

export interface AuthUser {
  id: string;
  username: string;
  email?: string;
  token?: string;
  isGuest: boolean;
}

interface LoginViewProps {
  onAuthSuccess: (user: AuthUser) => void;
  onGuestPlay: (nickname: string) => void;
  error?: string | null;
}

type Tab = 'guest' | 'login' | 'register';

const API_BASE = '/api';

export default function LoginView({ onAuthSuccess, onGuestPlay, error: externalError }: LoginViewProps) {
  const [activeTab, setActiveTab] = useState<Tab>('guest');
  const [guestName, setGuestName] = useState('');
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [regUsername, setRegUsername] = useState('');
  const [regEmail, setRegEmail] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [regConfirm, setRegConfirm] = useState('');
  const [showLoginPwd, setShowLoginPwd] = useState(false);
  const [showRegPwd, setShowRegPwd] = useState(false);
  const [showRegConfirm, setShowRegConfirm] = useState(false);
  const [loading, setLoading] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const clearErrors = () => {
    setFormError(null);
    setSuccessMsg(null);
  };

  const handleTabChange = (tab: Tab) => {
    clearErrors();
    setActiveTab(tab);
    sfx.playMark();
  };

  // ─── Guest Mode ────────────────────────────────────────────────────────────
  const handleGuestPlay = () => {
    if (!guestName.trim() || guestName.trim().length < 2) {
      setFormError('Nickname must be at least 2 characters.');
      sfx.playError();
      return;
    }
    sfx.playMark();
    onGuestPlay(guestName.trim());
  };

  // ─── Login ──────────────────────────────────────────────────────────────────
  const handleLogin = async () => {
    clearErrors();
    if (!loginEmail.trim() || !loginPassword.trim()) {
      setFormError('Email and password are required.');
      sfx.playError();
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: loginEmail.trim(), password: loginPassword }),
      });
      const data = await res.json();
      if (!res.ok) {
        setFormError(data.message || 'Login failed. Please try again.');
        sfx.playError();
        return;
      }
      setSuccessMsg('Login successful! Entering lobby...');
      sfx.playVictory();
      setTimeout(() => {
        onAuthSuccess({
          id: data.user.id,
          username: data.user.username,
          email: data.user.email,
          token: data.token,
          isGuest: false,
        });
      }, 800);
    } catch {
      setFormError('Network error. Please check your connection.');
      sfx.playError();
    } finally {
      setLoading(false);
    }
  };

  // ─── Register ───────────────────────────────────────────────────────────────
  const handleRegister = async () => {
    clearErrors();
    if (!regUsername.trim() || !regEmail.trim() || !regPassword.trim()) {
      setFormError('All fields are required.');
      sfx.playError();
      return;
    }
    if (regUsername.trim().length < 3) {
      setFormError('Username must be at least 3 characters.');
      sfx.playError();
      return;
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(regEmail.trim())) {
      setFormError('Please enter a valid email address.');
      sfx.playError();
      return;
    }
    if (regPassword.length < 6) {
      setFormError('Password must be at least 6 characters.');
      sfx.playError();
      return;
    }
    if (regPassword !== regConfirm) {
      setFormError('Passwords do not match.');
      sfx.playError();
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username: regUsername.trim(),
          email: regEmail.trim(),
          password: regPassword,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setFormError(data.message || 'Registration failed. Please try again.');
        sfx.playError();
        return;
      }
      setSuccessMsg('Account created! Welcome to Bingo...');
      sfx.playVictory();
      setTimeout(() => {
        onAuthSuccess({
          id: data.user.id,
          username: data.user.username,
          email: data.user.email,
          token: data.token,
          isGuest: false,
        });
      }, 800);
    } catch {
      setFormError('Network error. Please check your connection.');
      sfx.playError();
    } finally {
      setLoading(false);
    }
  };

  const tabs: { id: Tab; label: React.ReactNode; icon: React.ReactNode }[] = [
    {
      id: 'guest',
      label: (
        <span>
          <span className="sm:hidden">Quick</span>
          <span className="hidden sm:inline">Quick Play</span>
        </span>
      ),
      icon: <Play className="w-3.5 h-3.5 hidden sm:inline" />
    },
    {
      id: 'login',
      label: (
        <span>
          <span className="sm:hidden">Login</span>
          <span className="hidden sm:inline">Log In</span>
        </span>
      ),
      icon: <LogIn className="w-3.5 h-3.5 hidden sm:inline" />
    },
    {
      id: 'register',
      label: (
        <span>
          <span className="sm:hidden">Signup</span>
          <span className="hidden sm:inline">Register</span>
        </span>
      ),
      icon: <UserPlus className="w-3.5 h-3.5 hidden sm:inline" />
    },
  ];

  const displayError = formError || externalError;

  return (
    <div className="w-full max-w-md mx-auto relative px-2 sm:px-0">
      {/* Glowing Card */}
      <div className="glass rounded-3xl border border-white/15 p-5 sm:p-6 md:p-8 relative overflow-hidden text-white shadow-2xl">
        {/* Decorative blobs */}
        <div className="absolute -top-16 -right-16 w-40 h-40 bg-indigo-500/10 rounded-full blur-2xl pointer-events-none" />
        <div className="absolute -bottom-12 -left-12 w-36 h-36 bg-fuchsia-500/10 rounded-full blur-2xl pointer-events-none" />

        {/* Logo */}
        <motion.div
          initial={{ scale: 0.85, opacity: 0, y: -10 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          transition={{ type: 'spring', stiffness: 180, damping: 16 }}
          className="text-center mb-7 relative z-10"
        >
          <div className="inline-flex gap-1.5 mb-3">
            {['B', 'I', 'N', 'G', 'O'].map((letter, idx) => {
              const gradients = [
                'from-indigo-500 to-indigo-600',
                'from-violet-500 to-violet-600',
                'from-fuchsia-500 to-fuchsia-600',
                'from-pink-500 to-pink-600',
                'from-rose-500 to-rose-600',
              ];
              return (
                <motion.span
                  key={letter}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: idx * 0.07, type: 'spring', stiffness: 200 }}
                  className={`w-9 h-9 sm:w-10 sm:h-10 flex items-center justify-center rounded-xl bg-gradient-to-br ${gradients[idx]} font-display text-base sm:text-lg font-black shadow-lg border border-white/15`}
                >
                  {letter}
                </motion.span>
              );
            })}
          </div>
          <h1 className="text-xl sm:text-2xl font-display font-extrabold text-white tracking-tight">
            Multiplayer Bingo
          </h1>
          <p className="text-[11px] sm:text-xs text-slate-300/70 mt-1 font-medium">
            Real-time, server-authoritative gameplay
          </p>
        </motion.div>

        {/* Tab Switcher */}
        <div className="relative flex rounded-xl bg-white/5 border border-white/10 p-1 mb-6 z-10">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              id={`tab-${tab.id}`}
              onClick={() => handleTabChange(tab.id)}
              className={`relative flex-1 flex items-center justify-center gap-0 sm:gap-1.5 py-2 sm:py-2.5 rounded-lg text-[10px] sm:text-xs font-bold uppercase tracking-wider transition-all cursor-pointer z-10 ${
                activeTab === tab.id
                  ? 'text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {activeTab === tab.id && (
                <motion.div
                  layoutId="active-tab-bg"
                  className="absolute inset-0 bg-indigo-600 rounded-lg shadow-md"
                  transition={{ type: 'spring', stiffness: 400, damping: 30 }}
                />
              )}
              <span className="relative z-10 flex items-center gap-0 sm:gap-1.5">
                {tab.icon}
                {tab.label}
              </span>
            </button>
          ))}
        </div>

        {/* Error / Success Messages */}
        <AnimatePresence>
          {displayError && (
            <motion.div
              key="error"
              initial={{ opacity: 0, y: -8, height: 0 }}
              animate={{ opacity: 1, y: 0, height: 'auto' }}
              exit={{ opacity: 0, y: -8, height: 0 }}
              className="mb-4 p-3.5 bg-rose-500/10 border border-rose-500/25 rounded-xl flex items-start gap-2.5 text-rose-300 text-xs font-semibold"
            >
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-400" />
              <span>{displayError}</span>
            </motion.div>
          )}
          {successMsg && (
            <motion.div
              key="success"
              initial={{ opacity: 0, y: -8, height: 0 }}
              animate={{ opacity: 1, y: 0, height: 'auto' }}
              exit={{ opacity: 0, y: -8, height: 0 }}
              className="mb-4 p-3.5 bg-emerald-500/10 border border-emerald-500/25 rounded-xl flex items-center gap-2.5 text-emerald-300 text-xs font-semibold"
            >
              <CheckCircle className="w-4 h-4 shrink-0 text-emerald-400" />
              <span>{successMsg}</span>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Tab Content */}
        <AnimatePresence mode="wait">
          {activeTab === 'guest' && (
            <motion.div
              key="guest"
              initial={{ opacity: 0, x: -15 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 15 }}
              transition={{ duration: 0.2 }}
              className="space-y-4 relative z-10"
            >
              <div className="p-4 bg-indigo-500/8 border border-indigo-500/15 rounded-2xl mb-4">
                <div className="flex items-center gap-2 mb-1">
                  <Sparkles className="w-4 h-4 text-indigo-400" />
                  <span className="text-xs font-bold text-indigo-300 uppercase tracking-wider">Quick Play — No Account Needed</span>
                </div>
                <p className="text-xs text-slate-300/70 leading-relaxed">
                  Jump straight into the game with just a nickname. Create or join a room instantly!
                </p>
              </div>

              <div>
                <label className="block text-[10px] font-bold text-slate-300/70 uppercase tracking-widest mb-2">
                  Your Nickname
                </label>
                <div className="relative">
                  <User className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                  <input
                    id="input-guest-name"
                    type="text"
                    placeholder="Enter a fun nickname"
                    maxLength={16}
                    value={guestName}
                    onChange={(e) => { setGuestName(e.target.value); clearErrors(); }}
                    onKeyDown={(e) => e.key === 'Enter' && handleGuestPlay()}
                    className="w-full pl-10 pr-4 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/40 focus:border-indigo-400 font-medium text-white transition-all placeholder:text-white/25 text-sm"
                  />
                </div>
              </div>

              <button
                id="btn-guest-play"
                onClick={handleGuestPlay}
                disabled={loading}
                className="w-full flex items-center justify-center gap-2.5 py-3.5 bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white font-display font-extrabold text-sm uppercase tracking-wider rounded-xl shadow-lg shadow-indigo-500/20 hover:shadow-indigo-500/30 hover:scale-[1.01] transition-all cursor-pointer border border-white/10 disabled:opacity-50 disabled:cursor-not-allowed disabled:scale-100"
              >
                <Play className="w-4 h-4 fill-current" />
                Play as Guest
                <ArrowRight className="w-4 h-4" />
              </button>
            </motion.div>
          )}

          {activeTab === 'login' && (
            <motion.div
              key="login"
              initial={{ opacity: 0, x: -15 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 15 }}
              transition={{ duration: 0.2 }}
              className="space-y-4 relative z-10"
            >
              <div>
                <label className="block text-[10px] font-bold text-slate-300/70 uppercase tracking-widest mb-2">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                  <input
                    id="input-login-email"
                    type="email"
                    placeholder="you@example.com"
                    value={loginEmail}
                    onChange={(e) => { setLoginEmail(e.target.value); clearErrors(); }}
                    onKeyDown={(e) => e.key === 'Enter' && handleLogin()}
                    className="w-full pl-10 pr-4 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/40 focus:border-indigo-400 font-medium text-white transition-all placeholder:text-white/25 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[10px] font-bold text-slate-300/70 uppercase tracking-widest mb-2">
                  Password
                </label>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                  <input
                    id="input-login-password"
                    type={showLoginPwd ? 'text' : 'password'}
                    placeholder="Enter your password"
                    value={loginPassword}
                    onChange={(e) => { setLoginPassword(e.target.value); clearErrors(); }}
                    onKeyDown={(e) => e.key === 'Enter' && handleLogin()}
                    className="w-full pl-10 pr-10 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500/40 focus:border-indigo-400 font-medium text-white transition-all placeholder:text-white/25 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowLoginPwd(!showLoginPwd)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white transition-colors cursor-pointer"
                  >
                    {showLoginPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                id="btn-login-submit"
                onClick={handleLogin}
                disabled={loading}
                className="w-full flex items-center justify-center gap-2.5 py-3.5 bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white font-display font-extrabold text-sm uppercase tracking-wider rounded-xl shadow-lg shadow-indigo-500/20 hover:shadow-indigo-500/30 hover:scale-[1.01] transition-all cursor-pointer border border-white/10 disabled:opacity-50 disabled:cursor-not-allowed disabled:scale-100"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <>
                    <LogIn className="w-4 h-4" />
                    Log In
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>

              <p className="text-center text-xs text-slate-400">
                No account?{' '}
                <button
                  onClick={() => handleTabChange('register')}
                  className="text-indigo-400 hover:text-indigo-300 font-semibold transition-colors cursor-pointer underline-offset-2 hover:underline"
                >
                  Register here
                </button>
              </p>
            </motion.div>
          )}

          {activeTab === 'register' && (
            <motion.div
              key="register"
              initial={{ opacity: 0, x: 15 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -15 }}
              transition={{ duration: 0.2 }}
              className="space-y-3.5 relative z-10"
            >
              <div>
                <label className="block text-[10px] font-bold text-slate-300/70 uppercase tracking-widest mb-2">
                  Username
                </label>
                <div className="relative">
                  <User className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                  <input
                    id="input-reg-username"
                    type="text"
                    placeholder="Choose a username"
                    maxLength={20}
                    value={regUsername}
                    onChange={(e) => { setRegUsername(e.target.value); clearErrors(); }}
                    className="w-full pl-10 pr-4 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-violet-500/40 focus:border-violet-400 font-medium text-white transition-all placeholder:text-white/25 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[10px] font-bold text-slate-300/70 uppercase tracking-widest mb-2">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                  <input
                    id="input-reg-email"
                    type="email"
                    placeholder="you@example.com"
                    value={regEmail}
                    onChange={(e) => { setRegEmail(e.target.value); clearErrors(); }}
                    className="w-full pl-10 pr-4 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-violet-500/40 focus:border-violet-400 font-medium text-white transition-all placeholder:text-white/25 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[10px] font-bold text-slate-300/70 uppercase tracking-widest mb-2">
                  Password
                </label>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                  <input
                    id="input-reg-password"
                    type={showRegPwd ? 'text' : 'password'}
                    placeholder="Min. 6 characters"
                    value={regPassword}
                    onChange={(e) => { setRegPassword(e.target.value); clearErrors(); }}
                    className="w-full pl-10 pr-10 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-violet-500/40 focus:border-violet-400 font-medium text-white transition-all placeholder:text-white/25 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowRegPwd(!showRegPwd)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white transition-colors cursor-pointer"
                  >
                    {showRegPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-[10px] font-bold text-slate-300/70 uppercase tracking-widest mb-2">
                  Confirm Password
                </label>
                <div className="relative">
                  <Lock className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
                  <input
                    id="input-reg-confirm"
                    type={showRegConfirm ? 'text' : 'password'}
                    placeholder="Repeat your password"
                    value={regConfirm}
                    onChange={(e) => { setRegConfirm(e.target.value); clearErrors(); }}
                    onKeyDown={(e) => e.key === 'Enter' && handleRegister()}
                    className="w-full pl-10 pr-10 py-3 bg-white/5 border border-white/10 rounded-xl focus:outline-none focus:ring-2 focus:ring-violet-500/40 focus:border-violet-400 font-medium text-white transition-all placeholder:text-white/25 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowRegConfirm(!showRegConfirm)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white transition-colors cursor-pointer"
                  >
                    {showRegConfirm ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                id="btn-register-submit"
                onClick={handleRegister}
                disabled={loading}
                className="w-full flex items-center justify-center gap-2.5 py-3.5 bg-gradient-to-r from-violet-600 to-fuchsia-600 hover:from-violet-500 hover:to-fuchsia-500 text-white font-display font-extrabold text-sm uppercase tracking-wider rounded-xl shadow-lg shadow-violet-500/20 hover:shadow-violet-500/30 hover:scale-[1.01] transition-all cursor-pointer border border-white/10 disabled:opacity-50 disabled:cursor-not-allowed disabled:scale-100"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <>
                    <UserPlus className="w-4 h-4" />
                    Create Account
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>

              <p className="text-center text-xs text-slate-400">
                Already have an account?{' '}
                <button
                  onClick={() => handleTabChange('login')}
                  className="text-indigo-400 hover:text-indigo-300 font-semibold transition-colors cursor-pointer underline-offset-2 hover:underline"
                >
                  Log in here
                </button>
              </p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Bottom tagline */}
      <p className="text-center text-[10px] text-slate-500 mt-4 font-medium tracking-wide">
        🔒 Server-authoritative • Real-time WebSocket sync • End-to-end encrypted
      </p>
    </div>
  );
}
