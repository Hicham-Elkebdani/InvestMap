import { useEffect, useState } from 'react';
import { Bell, X } from 'lucide-react';
import { accountRequest } from '../api';

const path = '/workspace/notifications';

export default function Notifications({ navigate }) {
  const [rows, setRows] = useState([]);
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const count = rows.filter(n => !n.is_read).length;

  useEffect(() => {
    if (busy) return;
    let active = true;
    const refresh = async () => {
      if (document.hidden) return;
      try {
        const next = await accountRequest(path);
        if (active) { setRows(next); setError(''); }
      } catch (err) {
        if (active) setError(err.message);
      }
    };
    const close = e => { if (e.key === 'Escape') setOpen(false); };
    refresh();
    const timer = setInterval(refresh, 60000);
    document.addEventListener('keydown', close);
    return () => { active = false; clearInterval(timer); document.removeEventListener('keydown', close); };
  }, [open, busy]);

  async function mark(item, go) {
    setBusy(true);
    try {
      await accountRequest(path + '/' + item.id, 'PUT', { is_read: go || !item.is_read });
      if (go) { navigate(item.destination); setOpen(false); }
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <div className="relative">
    <button aria-label={'Notifications, ' + count + ' non lues'} aria-expanded={open} onClick={() => setOpen(!open)}
      className="relative p-2 text-slate-700">
      <Bell size={19} />
      {count > 0 && <span className="absolute -top-1 -right-1 rounded-full bg-emerald-700 text-white text-xs px-1.5">{count}</span>}
    </button>
    {open && <section aria-label="Notifications" className="fixed right-3 top-20 z-50 w-[min(24rem,94vw)] max-h-[72vh] overflow-auto bg-white text-slate-900 shadow-xl border border-slate-200 rounded-2xl p-4">
      <div className="flex items-center justify-between mb-3"><strong>Notifications</strong>
        <button aria-label="Fermer" onClick={() => setOpen(false)}><X size={18} /></button>
      </div>
      {error && <p role="alert">{error}</p>}
      {!rows.length && !error && <p className="text-sm">Aucune notification pour le moment.</p>}
      {rows.map(n => <div key={n.id} className="py-3 space-y-1 border-t border-slate-200">
        <button disabled={busy} className={'block text-left text-sm ' + (n.is_read ? '' : 'font-bold')} onClick={() => mark(n, true)}>
          {!n.is_read && <span className="text-emerald-600">● </span>}{n.label}
        </button>
        <div className="flex justify-between text-xs text-slate-500">
          {new Date(n.created_at).toLocaleString('fr-FR')}
          <button disabled={busy} className="font-bold text-emerald-700" onClick={() => mark(n, false)}>
            {n.is_read ? 'Marquer non lu' : 'Marquer lu'}
          </button>
        </div>
      </div>)}
    </section>}
  </div>;
}
