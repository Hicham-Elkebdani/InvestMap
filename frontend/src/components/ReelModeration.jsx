import { useEffect, useState } from 'react';
import { api } from '../api';

function Preview({ id }) {
  const [url, setUrl] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl;
    api.previewReel(id, controller.signal).then(blob => {
      if (!controller.signal.aborted) {
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      }
    }).catch(err => { if (!controller.signal.aborted) setError(err.message); });
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [id]);
  if (error) return <p role="alert" className="text-red-800">{error}</p>;
  if (!url) return <p role="status">Chargement de la vidéo…</p>;
  return <video controls playsInline className="bg-black rounded-xl max-h-96 max-w-full mx-auto"
    src={url} onError={() => setError('Cette vidéo ne peut pas être lue dans votre navigateur.')} />;
}

const statusLabels = { submitted: 'En attente', published: 'Publiée', changes_requested: 'Refusée',
  withdrawn: 'Retirée', draft: 'Brouillon' };

export function ReelDecision({ reel, refresh, admin = false }) {
  const [open, setOpen] = useState(false);
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const pending = reel.status === 'submitted';
  const visible = reel.status === 'published';

  async function change(decision) {
    if (decision === 'withdraw' && !window.confirm('Retirer cette vidéo ?')) return;
    setBusy(true);
    setError('');
    try {
      if (admin) await api.reviewAdminReel(reel.id, decision, notes.trim());
      else if (decision === 'submit') await api.submitReel(reel.id);
      else await api.withdrawReel(reel.id);
      setOpen(false);
      await refresh();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <article className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-xs space-y-3">
    <div className="flex flex-wrap items-center gap-2">
      <strong className="break-words">{admin && reel.project_title + ' · '}{reel.title}</strong>
      <span className="text-slate-600">{Math.ceil(reel.duration_seconds)} s · {statusLabels[reel.status]}</span>
      <button className="text-emerald-800 font-semibold ml-auto" aria-expanded={open}
        onClick={() => setOpen(!open)}>{open ? 'Fermer la vidéo' : 'Prévisualiser'}</button>
    </div>
    {open && <Preview id={reel.id} />}
    {reel.admin_notes && <p className="text-amber-900 break-words">{reel.admin_notes}</p>}
    {admin && pending && <>
      {reel.project_status !== 'published' && <p>La fiche du projet doit être publiée avant la vidéo.</p>}
      <label className="block">Motif à communiquer en cas de refus
        <textarea className="block w-full bg-white rounded-xl border p-3 mt-1" rows={2}
          maxLength={1000} value={notes} onChange={e => setNotes(e.target.value)} />
      </label>
      <div className="flex flex-wrap gap-2 font-semibold">
        <button className="bg-emerald-800 text-white rounded-xl px-4 py-2 disabled:opacity-50"
          disabled={busy || !!notes.trim() || reel.project_status !== 'published'}
          onClick={() => change('approve')}>Approuver et publier</button>
        <button className="bg-amber-100 text-amber-950 rounded-xl px-4 py-2 disabled:opacity-50"
          disabled={busy || notes.trim().length < 3} onClick={() => change('reject')}>Refuser</button>
      </div>
    </>}
    {!admin && reel.status === 'draft' && <button disabled={busy} onClick={() => change('submit')}>Soumettre</button>}
    {(visible || (!admin && pending)) && <button className="text-red-800 font-semibold" disabled={busy}
      onClick={() => change('withdraw')}>Retirer la vidéo</button>}
    {error && <p role="alert" className="text-red-800">{error}</p>}
  </article>;
}

export default function ReelModeration({ reels, refresh }) {
  const waiting = reels.filter(r => r.status === 'submitted');
  const approved = reels.filter(r => r.status === 'published');
  const card = r => <ReelDecision key={r.id + r.status} reel={r} refresh={refresh} admin />;
  return <section className="bg-white rounded-3xl border border-slate-200 p-6 shadow-xs space-y-4">
    <h3 className="font-bold text-sm uppercase tracking-wider">Vidéos à examiner ({waiting.length})</h3>
    {waiting.length ? waiting.map(card) : <p className="text-xs text-slate-600">Aucune vidéo en attente.</p>}
    <details className="space-y-3">
      <summary className="cursor-pointer font-semibold text-sm">Vidéos approuvées ({approved.length})</summary>
      {approved.map(card)}
    </details>
  </section>;
}
