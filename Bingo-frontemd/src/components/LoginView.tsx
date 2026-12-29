import React, {useState} from 'react';
import {ArrowRight, Eye, EyeOff} from 'lucide-react';

export interface AuthUser {
  id: string;
  username: string;
  email?: string;
  isGuest: boolean;
}
interface Props {
  onAuthSuccess: (user: AuthUser) => void;
  onGuestPlay: (nickname: string) => void;
  error?: string | null;
}
const tabs = {guest:'Guest', login:'Sign in', register:'Register'};
type Tab = keyof typeof tabs;

export default function LoginView({onAuthSuccess,onGuestPlay,error}: Props) {
  const [mode,setMode] = useState<Tab>('guest');
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState('');
  const [show,setShow] = useState(false);
  const guest = mode === 'guest';
  const register = mode === 'register';
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const fields = new FormData(event.currentTarget);
    const username = String(fields.get('username') || '').trim();
    const password = String(fields.get('password') || '');
    const email = String(fields.get('email') || '').trim();
    if (mode !== 'login' && username.length < (guest ? 2 : 3)) {
      setMessage('Please enter a longer name.'); return;
    }
    if (guest) return onGuestPlay(username);
    if (register && password !== fields.get('confirm')) {
      setMessage('Passwords do not match.'); return;
    }
    setMessage('');
    setBusy(true);
    try {
      const result = await fetch('/api/auth/' + mode + '/', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify(register ? {username,email,password} : {email,password}),
        signal:AbortSignal.timeout(15000),
      });
      const data = await result.json();
      if (!result.ok) return setMessage(data.message || data.error?.message || 'Please check your details.');
      onAuthSuccess({...data.user, id:String(data.user.id), isGuest:false});
    } catch {
      setMessage('Could not reach the game. Please try again.');
    } finally { setBusy(false); }
  }
  return <section className="welcome">
    <div className="poster">
      <div className="art" aria-hidden="true">
        <i className="orb coral">7</i><i className="orb gold">22</i><i className="orb mint">14</i>
        <b>✦</b><b>✦</b><b>✦</b>
        <div className="word">{[...'BINGO'].map(l=><span key={l}>{l}</span>)}</div>
      </div>
      <h1>Five lines to win.</h1>
      <p>Call a number. Mark every board. Race your friends or take on the computer.</p>
    </div>
    <section className="paper entry">
      <nav aria-label="Account options">{(Object.keys(tabs) as Tab[]).map(tab=>
        <button key={tab} disabled={busy} aria-pressed={tab===mode}
          onClick={()=>{setMode(tab);setMessage('');setShow(false);}}>{tabs[tab]}</button>)}</nav>
      <h2>{guest ? 'Pick a nickname' : register ? 'Create an account' : 'Welcome back'}</h2>
      {guest && <p>Everyone in your room will see this name.</p>}
      <form key={mode} onSubmit={submit}>
        {mode !== 'login' && <label>{guest?'Nickname':'Username'}<input name="username" required
          id={guest?'input-guest-name':'input-reg-username'} autoComplete={guest?'nickname':'username'}
          minLength={guest?2:3} maxLength={32} placeholder="Your name"/></label>}
        {!guest && <>
          <label>Email<input name="email" type="email" required autoComplete="email" placeholder="you@example.com"/></label>
          <label>Password<span className="secret"><input required name="password" type={show?'text':'password'}
            autoComplete={register?'new-password':'current-password'} minLength={register?8:1}
            placeholder={register?'At least 8 characters':'Enter password'}/>
            <button type="button" aria-label={show?'Hide password':'Show password'} onClick={()=>setShow(!show)}>{show?<EyeOff/>:<Eye/>}</button>
          </span></label>
          {register && <label>Confirm password<input name="confirm" type="password" required autoComplete="new-password"/></label>}
        </>}
        {(message||error) && <p role="alert">{message||error}</p>}
        <button className="primary" disabled={busy} id={guest?'btn-guest-play':'btn-'+mode+'-submit'}>
          {busy?'Please wait…':guest?'Let’s play':register?'Create account':'Sign in'} <ArrowRight/></button>
      </form>
    </section>
  </section>;
}
