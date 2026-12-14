import { useState } from 'react';
import { accountRequest, setStoredToken } from '../api';

const field = 'block w-full mt-1 px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl font-normal';
const button = 'rounded-xl px-4 py-2 bg-emerald-900 text-white font-bold disabled:opacity-50';
const panel = 'bg-white rounded-3xl border border-slate-200 p-6 space-y-4';

export default function Profile({ user, onChange }) {
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e, action) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    setBusy(true);
    setMessage('');
    try {
      if (action === 'password') {
        await accountRequest('/profile/password', 'PUT', Object.fromEntries(data));
        setStoredToken(null);
        alert('Mot de passe modifié. Reconnectez-vous.');
        location.reload();
        return;
      }
      const updated = action === 'photo'
        ? await accountRequest('/profile/avatar', 'POST', data)
        : await accountRequest('/profile', 'PUT', { ...Object.fromEntries(data), is_mre: data.has('is_mre') });
      onChange(updated);
      setMessage('Modifications enregistrées.');
    } catch (err) { setMessage(err.message); }
    finally { setBusy(false); }
  }

  return <section className="max-w-4xl mx-auto p-4 text-sm text-slate-800 space-y-5">
    <h1 className="font-black text-2xl">Mon profil</h1>
    {message && <p role="status" className="rounded-xl bg-slate-100 p-3">{message}</p>}
    <div className="grid md:grid-cols-2 gap-5 items-start">
      <form className={panel} onSubmit={e => submit(e, 'info')}>
        <h2 className="font-bold text-lg">Coordonnées et préférences</h2>
        <p>Adresse de connexion · {user.email}</p>
        {[['full_name', 'Nom complet', 100], ['contact_email', 'E-mail de contact', 254], ['phone', 'Téléphone', 32], ['organization', 'Organisation', 150]].map(([name, title, max]) =>
          <label key={name} className="block font-semibold">{title}<input className={field} name={name} defaultValue={user[name] || ''} maxLength={max} type={name === 'contact_email' ? 'email' : 'text'} required={['full_name', 'contact_email'].includes(name)} /></label>)}
        <label className="block">Présentation<textarea className={field} name="bio" maxLength={1000} defaultValue={user.bio} /></label>
        <label className="block"><input type="checkbox" name="is_mre" defaultChecked={user.is_mre} /> Je réside à l’étranger (MRE)</label>
        <label className="block">Page après connexion<select className={field} name="landing" defaultValue={user.landing || 'home'}>
          <option value="home">Accueil</option><option value="catalogue">Catalogue</option><option value="reels">Reels</option>
        </select></label>
        <button className={button} disabled={busy}>Enregistrer</button>
      </form>
      <div className="space-y-5">
        <form className={panel} onSubmit={e => submit(e, 'photo')}>
          <img className="w-20 h-20 rounded-full" alt="Photo du profil" src={user.avatar || '/profile-avatar.svg'} />
          <label className="block">Photo · JPEG, PNG ou WebP, 2 Mo maximum<input className={field} type="file" name="file" accept="image/jpeg,image/png,image/webp" required /></label>
          <button className={button} disabled={busy}>Changer la photo</button>
        </form>
        {user.password_enabled && <form className={panel} onSubmit={e => submit(e, 'password')}>
          <h2 className="font-bold text-lg">Sécurité</h2>
          <label className="block">Mot de passe actuel<input className={field} name="current" type="password" autoComplete="current-password" required /></label>
          <label className="block">Nouveau mot de passe<input className={field} type="password" name="password" minLength={8} maxLength={128} autoComplete="new-password" required /></label>
          <button className={button} disabled={busy}>Changer le mot de passe</button>
        </form>}
      </div>
    </div>
  </section>;
}
