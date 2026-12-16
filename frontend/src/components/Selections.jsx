import { createContext, useContext, useEffect, useState } from 'react';
import Dashboard from './Dashboard';
import { SentRequests } from './Messages';
import { Bookmark, Columns2 } from 'lucide-react';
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
    <SaveButton id={id} kind="comparison" label="Comparer" activeLabel="Comparé" icon={Columns2} />
    <SaveButton id={id} kind="favorite" label="Favori" activeLabel="En favoris" icon={Bookmark} />
  </div>;
}

export function Comparison({ rows, onSelect }) {
  const fields = [['sector', 'Secteur'], ['region', 'Région'], ['stage', 'Stade'], ['target_amount_dh', 'Financement']];
  return <section className="rounded-2xl border border-slate-200 bg-white p-5">
    <h2 className="font-bold text-lg mb-3">Comparateur ({rows.length})</h2>
    {rows.length < 2 && <p className="text-sm mb-3">Ajoutez {rows.length ? 'un autre projet' : 'deux projets'} avec le bouton Comparer.</p>}
    {rows.length > 0 && <div className="overflow-x-auto" tabIndex={0}>
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Comparaison des fiches publiques</caption>
        <thead><tr><th scope="col" className="p-3">Critère</th>
          {rows.map(p => <th scope="col" key={p.id} className="min-w-44 p-3">
            <button className="text-emerald-700 text-left" onClick={() => onSelect(p.id)}>{p.title} →</button>
          </th>)}</tr></thead>
        <tbody>{fields.map(([key, label]) => <tr className="border-t border-slate-200" key={key}>
          <th scope="row" className="p-3">{label}</th>
          {rows.map(p => <td className="p-3" key={p.id}>{key === 'target_amount_dh' ? formatDirhams(p[key]) : p[key] || 'Non spécifié'}</td>)}
        </tr>)}</tbody>
        <tfoot><tr><td />{rows.map(p => <td className="p-3" key={p.id}>
          <SaveButton id={p.id} kind="comparison" label="Comparer" activeLabel="Retirer" icon={Columns2} />
        </td>)}</tr></tfoot>
      </table>
    </div>}
  </section>;
}

function Recommendations({ onSelect }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const url = '/workspace/recommendations';
  useEffect(() => {
    accountRequest(url).then(setData).catch(err => setError(err.message));
  }, []);

  async function apply(event) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    values.ceiling = values.ceiling === '' ? null : Number(values.ceiling);
    setBusy(true);
    setError('');
    try { setData(await accountRequest(url, 'PUT', values)); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <section className="space-y-4">
    <h2 className="font-bold text-lg">Pour vous</h2>
    {error && <p role="alert">{error}</p>}
    {data && <>
      <form onSubmit={apply} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 items-end">
        {Object.entries({ sector: 'Secteur', region: 'Région', stage: 'Stade' }).map(([key, label]) =>
          <label key={key} className="text-xs font-bold">{label}
            <select name={key} defaultValue={data.criteria[key]} className="mt-2 w-full rounded-xl border border-slate-200 bg-white p-3">
              <option value="">Sans préférence</option>
              {[...new Set([...data.options[key], data.criteria[key]])].filter(Boolean).map(v => <option key={v}>{v}</option>)}
            </select>
          </label>)}
        <label className="text-xs font-bold">Budget maximal (DH)
          <input name="ceiling" type="number" min="0" step="any" placeholder="Sans plafond" defaultValue={data.criteria.ceiling ?? ''}
            className="mt-2 w-full rounded-xl border border-slate-200 bg-white p-3" />
        </label>
        <button disabled={busy} className="rounded-xl bg-emerald-800 p-3 text-white text-xs font-bold">Enregistrer mes critères</button>
      </form>
      <p className="text-sm">{data.personalized ? 'Projets classés par nombre de critères correspondants.' :
        'Aucune correspondance personnalisée. Découvrez les projets publiés.'}</p>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {data.projects.map(p => <article key={p.id} className="rounded-2xl bg-white border border-slate-200 px-5 pt-4">
          <button className="font-bold text-left text-emerald-700" onClick={() => onSelect(p.id)}>{p.title} →</button>
          <p className="my-2 text-sm">{formatDirhams(p.target_amount_dh)} · {p.region}</p>
          <p className="text-xs text-slate-500">{p.reasons.join(' • ') || p.sector}</p>
          <SaveActions id={p.id} />
        </article>)}
      </div>
    </>}
  </section>;
}

export function MySelection({ onSelect, onExplore, user, onResume }) {
  const { items } = useContext(Saved);
  const favorites = items.filter(x => x.kind === 'favorite');
  return <div className="py-8 space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-2xl font-black text-slate-900">Ma sélection</h1>
      <button className="font-bold text-emerald-700" onClick={onExplore}>Explorer le catalogue →</button>
    </div>
    {user.role === 'investisseur' && <Dashboard revision={items} onResume={onResume} />}
    {user.role === 'investisseur' && <Recommendations onSelect={onSelect} />}
    {user.role === 'investisseur' && <SentRequests />}
    <Comparison rows={items.filter(x => x.kind === 'comparison')} onSelect={onSelect} />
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
