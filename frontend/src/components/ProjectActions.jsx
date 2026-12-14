import { useState } from 'react';
import { accountRequest } from '../api';

export default function ProjectActions({ project, refresh }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  async function change(file) {
    if (!file && !window.confirm("Archiver ce projet définitivement ? Sa fiche et ses vidéos seront retirées du catalogue.")) return;
    const data = new FormData();
    if (file) data.append('file', file);
    setBusy(true);
    try {
      await accountRequest('/projects/' + project.id + (file ? '/cover' : '/archive'), 'POST', file ? data : undefined);
      await refresh();
      setMessage(file ? 'Image enregistrée dans la version à soumettre.' : 'Projet archivé.');
    } catch (err) { setMessage(err.message); }
    finally { setBusy(false); }
  }
  return <div className="flex flex-wrap gap-3 items-center text-xs">
    {project.image_url && <img className="w-16 h-12 rounded-lg object-cover" src={project.image_url} alt="" />}
    {project.current_version?.status !== 'submitted' && <><label className="cursor-pointer font-semibold text-emerald-800">
      Changer l’image
      <input className="sr-only" type="file" accept="image/jpeg,image/png,image/webp" disabled={busy}
        onChange={e => { const file = e.target.files[0]; e.target.value = ''; if (file) change(file); }} />
    </label>
    <span className="text-slate-500">JPEG, PNG ou WebP · 5 Mo max.</span></>}
    <button disabled={busy} className="text-red-800 ml-auto" onClick={() => change(null)}>Archiver</button>
    <span role="status">{busy ? 'Enregistrement…' : message}</span>
  </div>;
}
