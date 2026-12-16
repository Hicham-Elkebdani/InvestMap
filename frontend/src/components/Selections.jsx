import { createContext, useContext, useEffect, useState } from 'react';
import { Bookmark } from 'lucide-react';
import { accountRequest } from '../api';
import { formatDirhams } from '../money';

const Saved = createContext(null);
const path = '/workspace/selections';

export function SelectionProvider({ user, view, children }) {
  const [items, setItems] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    if (!user || busy) return;
    let active = true;
    accountRequest(path).then(rows => {
      if (active) setItems(rows);
    }).catch(err => {
      if (active) { setItems([]); setError(err.message); }
    });
    return () => { active = false; };
  }, [user, view, busy]);

  async function toggle(id, kind, saved) {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      const row = await accountRequest(path + '/' + kind + '/' + encodeURIComponent(id), saved ? 'DELETE' : 'PUT');
      setItems(old => saved ? old.filter(x => x.id !== id || x.kind !== kind) : [row, ...old]);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return <Saved.Provider value={user ? { items, busy, toggle } : null}>
    {error && <div role="alert" className="flex justify-between p-3 bg-amber-50 text-amber-900">{error}
      <button onClick={() => setError('')}>Fermer</button></div>}
    {children}
  </Saved.Provider>;
}

function SaveButton({ id, kind, label, activeLabel, icon: Icon }) {
  const state = useContext(Saved);
  if (!state) return null;
  const active = state.items.some(x => x.id === id && x.kind === kind);
  return <button type="button" aria-pressed={active} disabled={state.busy}
    onClick={() => state.toggle(id, kind, active)}
    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-2 text-xs font-bold text-slate-600 aria-pressed:text-emerald-800 aria-pressed:bg-emerald-50">
    <Icon size={15} fill={active ? 'currentColor' : 'none'} />{active ? activeLabel : label}
  </button>;
}

export function SaveActions({ id }) {
  if (!useContext(Saved)) return null;
  return <div className="flex flex-wrap gap-2 my-3">
    <SaveButton id={id} kind="favorite" label="Favori" activeLabel="En favoris" icon={Bookmark} />
  </div>;
}

export function MySelection({ onSelect, onExplore }) {
  const { items } = useContext(Saved);
  const favorites = items.filter(x => x.kind === 'favorite');
  return <div className="py-8 space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-black text-slate-900">Ma sélection</h1>
      <button className="font-bold text-emerald-700" onClick={onExplore}>Explorer le catalogue →</button>
    </div>
    <section>
      <h2 className="font-bold text-lg mb-3">Mes favoris ({favorites.length})</h2>
      {!favorites.length && <p>Utilisez le bouton Favori sur une fiche pour la retrouver ici.</p>}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {favorites.map(p => <article key={p.id} className="rounded-2xl border border-slate-200 bg-white px-5 pt-4">
          <p className="text-xs text-slate-500">{p.region} · {p.sector}</p>
          <button className="mt-2 text-left font-bold text-emerald-700" onClick={() => onSelect(p.id)}>{p.title} →</button>
          <p className="text-sm">{formatDirhams(p.target_amount_dh)}</p>
          <SaveActions id={p.id} />
        </article>)}
      </div>
    </section>
  </div>;
}
