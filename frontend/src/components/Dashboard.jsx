import { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { accountRequest } from '../api';

const statuses = {
  draft: 'Brouillon', submitted: 'En examen', published: 'Publiée',
  withdrawn: 'Archivée', changes_requested: 'À corriger',
};

export default function Dashboard({ revision, onResume }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let active = true;
    const reload = async () => {
      try {
        const summary = await accountRequest('/workspace/dashboard');
        if (active) { setData(summary); setError(''); }
      } catch (err) {
        if (active) { setData(null); setError(err.message); }
      }
    };
    reload();
    window.addEventListener('focus', reload);
    return () => { active = false; window.removeEventListener('focus', reload); };
  }, [revision, refresh]);

  return <section className="space-y-4">
    <div className="flex items-center justify-between">
      <h2 className="font-bold text-lg text-slate-900">Tableau de bord</h2>
      <button className="flex items-center gap-2 text-xs text-emerald-700 font-bold" onClick={() => setRefresh(x => x + 1)}>
        <RefreshCw size={14} /> Actualiser
      </button>
    </div>
    {error && <p role="alert">{error}</p>}
    {data && <>
      <dl className="grid gap-3 grid-cols-2 lg:grid-cols-4">
        {Object.entries(data.metrics).map(([label, count]) => <div key={label} className="bg-white rounded-2xl border border-slate-200 p-4">
          <dt className="text-xs font-semibold text-slate-500">{label}</dt>
          <dd className="text-2xl font-black mt-1 text-emerald-700">{count}</dd>
        </div>)}
      </dl>
      {data.projects?.length > 0 && <div className="grid gap-3 md:grid-cols-2">
        {data.projects.map(p => <article key={p.id} className="bg-white rounded-2xl border border-slate-200 p-4 space-y-2">
          <div className="flex flex-wrap gap-2 justify-between"><strong>{p.title}</strong>
            <span className="text-sm">{statuses[p.status]}{p.published && p.status !== 'published' && ' · Fiche précédente en ligne'}</span>
          </div>
          <p className="text-xs">{p.views} consultations · {p.requests} demandes · {p.coverage.percent} % des champs sourcés</p>
          <progress className="accent-emerald-700 w-full h-2" aria-label={'Complétude de ' + p.title} max="100" value={p.coverage.percent} />
          {p.missing.length > 0 && <details className="text-xs">
            <summary className="cursor-pointer font-bold">Champs à documenter ({p.missing.length})</summary>
            <p className="leading-5 mt-2">{p.missing.join(' · ')}</p>
          </details>}
        </article>)}
      </div>}
      {data.errors?.length > 0 && <details open className="bg-white rounded-2xl p-4 border border-slate-200">
        <summary className="font-bold cursor-pointer">Derniers échecs des agents</summary>
        {data.errors.map(row => <p className="mt-2 text-sm" key={row.id}>
          {row.title} · {row.stage} · {new Date(row.created_at).toLocaleString('fr-FR')}
        </p>)}
      </details>}
      {data.conversations?.length > 0 && <div className="space-y-2">
        <h3 className="font-bold">Reprendre avec l’assistant</h3>
        {data.conversations.map(row => <button key={row.id} onClick={() => onResume(row)}
          className="block w-full text-left p-3 rounded-xl border border-slate-200 bg-white text-sm">
          <strong className="text-emerald-700">{row.project}</strong> · {row.title} →
        </button>)}
      </div>}
    </>}
  </section>;
}
