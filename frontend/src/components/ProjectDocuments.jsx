import { useEffect, useState } from 'react';
import { Download, FileUp } from 'lucide-react';
import { api, accountRequest } from '../api';

export default function ProjectDocuments({ project, refresh, onEdit }) {
  const [busy, setBusy] = useState(false);
  const [tracking, setTracking] = useState(false);
  const [live, setLive] = useState(null);
  const report = live || project.processing;

  useEffect(() => {
    if (!refresh || (!tracking && project.processing?.status !== 'running')) return;
    let stopped = false;
    let timer;
    async function poll() {
      try {
        const result = await accountRequest('/documents/progress/' + project.id);
        if (stopped) return;
        if (result.status === 'running') setLive(result);
        else if (!tracking) {
          setLive(result);
          return;
        }
      } catch {
        // Une interruption du suivi ne doit pas annuler le dépôt.
      }
      if (!stopped) timer = setTimeout(poll, 900);
    }
    timer = setTimeout(poll, 350);
    return () => { stopped = true; clearTimeout(timer); };
  }, [tracking, project.id, project.processing?.status, refresh]);

  const [error, setError] = useState('');
  const files = project.documents || [];
  const history = project.document_history || [];
  if (!refresh && !files.length) return null;

  async function act(action, track = true) {
    if (track) { setLive(null); setTracking(true); }
    setBusy(true);
    setError('');
    try { await action(); }
    catch (err) { setError(err.message); }
    finally {
      if (track) {
        setTracking(false);
        try { setLive(await accountRequest('/documents/progress/' + project.id)); }
        catch { setLive(null); }
      }
      setBusy(false);
    }
  }

  function upload(doc) {
    return <label className="cursor-pointer inline-flex items-center gap-1 text-emerald-800 font-semibold">
      <FileUp size={15} />{doc ? 'Remplacer' : 'Ajouter un PDF'}
      <input type="file" accept="application/pdf,.pdf" disabled={busy} className="sr-only"
        onChange={e => {
          const file = e.target.files[0];
          e.target.value = '';
          if (file) act(async () => {
            await api.uploadDocument(project.id, file, doc?.id);
            await refresh();
            onEdit(await api.getProject(project.id));
          });
        }} />
    </label>;
  }

  function row(doc, archived = false) {
    return <div key={doc.id} className="flex flex-wrap gap-3 items-center border-t border-slate-200 py-3">
      <div className="flex-1 min-w-32 break-all">
        <strong>{doc.file_name}</strong>
        {doc.reading?.length > 0 && <details className="my-1 break-normal">
          <summary className="cursor-pointer text-emerald-800">Lecture des pages · {doc.reading.filter(p => p.warning).length} à vérifier</summary>
          {doc.reading.map(p => <p key={p.page} className={p.warning ? 'text-amber-900' : ''}>
            Page {p.page} · {p.method === 'ocr' ? 'OCR' : 'Texte'} · {p.warning || p.sections.join(' · ')}
            {p.tables > 0 && ' · ' + p.tables + ' lignes de tableau'}
          </p>)}
        </details>}
        <div className="text-slate-600">{doc.page_count} p. · {new Date(doc.created_at).toLocaleDateString('fr-FR')}
          {archived && ' · ' + ({ removed: 'Retiré', replaced: 'Remplacé', failed: 'Échec' }[doc.processing_status] || 'Ancienne version')}
        </div>
      </div>
      <button disabled={busy} className="inline-flex items-center gap-1 font-semibold"
        onClick={() => act(async () => window.location.assign(await api.documentLink(doc.id)), false)}>
        <Download size={15} /> Télécharger
      </button>
      {refresh && !archived && <>
        {upload(doc)}
        <button disabled={busy} className="font-semibold text-emerald-800" onClick={() => act(async () => {
          await api.reprocessDocument(doc.id);
          await refresh();
          onEdit(await api.getProject(project.id));
        })}>{project.current_version?.status === 'published' ? 'Analyser dans un brouillon' : 'Relancer'}</button>
        <button className="text-red-800" disabled={busy} onClick={() => {
          if (window.confirm('Retirer ce PDF du dossier en préparation ? Il restera dans votre historique.')) {
            act(async () => {
              await accountRequest('/documents/' + doc.id, 'DELETE');
              await refresh();
            });
          }
        }}>Retirer</button>
      </>}
    </div>;
  }

  return <section className="rounded-2xl border border-slate-200 bg-white p-4 text-xs space-y-2">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h4 className="font-bold text-sm">Documents du projet ({files.length})</h4>
      {refresh && upload(null)}
    </div>
    {tracking && !live && <p role="status">Traitement en cours…</p>}
    {report && report.status !== 'idle' && (!tracking || live) &&
      <div role="status" className="rounded-xl bg-slate-50 p-3 space-y-1">
        <strong>{{ running: 'Analyse en cours', completed: 'Analyse terminée', failed: 'Échec de l’analyse' }[report.status]}</strong>
        <ol>{report.steps.map(step => <li key={step.name}>
          {step.name} · {step.result || (step.status === 'failed' ? 'Échec' : 'En cours…')}
          {step.attempts > 1 && ' · ' + step.attempts + ' essais'}
        </li>)}</ol>
        {report.error && report.error !== error && <p className="text-red-800">{report.error}</p>}
      </div>}
    {error && <p className="text-red-800" role="alert">{error}</p>}
    {files.map(doc => row(doc))}
    {refresh && history.length > 0 && <details>
      <summary className="cursor-pointer text-slate-600">Historique ({history.length})</summary>
      {history.map(doc => row(doc, true))}
    </details>}
    {refresh && <button disabled={busy} className="bg-emerald-800 text-white font-semibold rounded-xl px-4 py-2"
      onClick={() => onEdit(project)}>Modifier la fiche</button>}
  </section>;
}
