import { useState } from 'react';
import { formatDirhams } from './ProjectCard';
import ProjectDocuments from './ProjectDocuments';
import { api } from '../api';

const labels = {
  project_submitted: 'Soumis à validation', project_approve: 'Publication approuvée',
  project_request_changes: 'Corrections demandées', project_corrected: 'Correction enregistrée',
  project_drafted: 'Nouveau brouillon', project_archived: 'Archivé',
};

export function ReviewHistory({ project }) {
  const events = project.review_history;
  if (!events?.length) return null;
  return <details className="text-xs text-slate-700">
    <summary className="font-semibold cursor-pointer">{labels[events[0].action]} · Historique</summary>
    <ol className="mt-2 space-y-2">
      {events.map(event => <li key={event.id} className="border-l-2 border-emerald-600 pl-3">
        <strong>{labels[event.action]}</strong> {event.version_number && '· V' + event.version_number}
        <div>{new Date(event.created_at.replace(/Z$/, '') + 'Z').toLocaleString('fr-FR')} · {event.actor_id === project.owner_id ? 'Porteur' : 'Administration'}</div>
        {event.notes && <p className="break-words">{event.notes}</p>}
      </li>)}
    </ol>
  </details>;
}

export default function ProjectReview({ project, refresh }) {
  const [notes, setNotes] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const version = project.current_version;
  const submission = project.review_history.find(event => event.action === 'project_submitted');

  async function decide(decision) {
    setBusy(true);
    setError('');
    try {
      await api.reviewAdminProject(project.id, decision, notes.trim(), submission?.id);
      await refresh();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return <article className="bg-slate-50 border border-slate-200 rounded-2xl p-4 space-y-3 text-sm">
    <h4 className="font-bold">{project.title} · V{version.version_number}</h4>
    <p>{project.owner_name} · {project.region} · {project.city} · {project.sector} · {project.stage} · {formatDirhams(project.target_amount_dh)}</p>
    <p>{version.summary}</p>
    <details>
      <summary className="cursor-pointer font-semibold text-emerald-900">Examiner la fiche et les documents</summary>
      {project.image_url && <img className="max-h-52 rounded-xl my-3" alt="Couverture du projet" src={project.image_url} />}
      <p className="whitespace-pre-wrap my-3">{version.detailed_description}</p>
      <p className="my-3">{version.team_description}</p>
      <ProjectDocuments project={project} />
      <ReviewHistory project={project} />
    </details>
    <label className="block text-xs">Corrections à communiquer au porteur
      <textarea className="block w-full mt-1 bg-white border rounded-xl p-3" maxLength={1000}
        rows={2} value={notes} onChange={e => setNotes(e.target.value)} />
    </label>
    <div className="flex flex-wrap gap-2 text-xs font-semibold">
      <button className="bg-emerald-800 text-white rounded-xl px-4 py-2 disabled:opacity-50"
        disabled={busy || !!notes.trim()} onClick={() => decide('approve')}>Valider et publier</button>
      <button className="bg-amber-100 text-amber-950 rounded-xl px-4 py-2 disabled:opacity-50"
        disabled={busy || notes.trim().length < 3} onClick={() => decide('request_changes')}>Demander des corrections</button>
    </div>
    {error && <p role="alert" className="text-red-800">{error}</p>}
  </article>;
}
