import { useState } from 'react';
import { Download, FileUp } from 'lucide-react';
import { api, accountRequest } from '../api';

export default function ProjectDocuments({ project, refresh, onEdit }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const files = project.documents || [];
  const history = project.document_history || [];
  if (!refresh && !files.length) return null;

  async function act(action) {
    setBusy(true);
    setError('');
    try { await action(); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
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
        onClick={() => act(async () => window.location.assign(await api.documentLink(doc.id)))}>
        <Download size={15} /> Télécharger
      </button>
      {refresh && !archived && <>
        {upload(doc)}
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
    {busy && <p role="status">Traitement en cours…</p>}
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
