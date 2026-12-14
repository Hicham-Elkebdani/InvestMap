import { useState, useEffect } from 'react';
import { accountRequest, api } from '../api';

const button = 'bg-emerald-900 text-white font-bold rounded-xl text-xs px-4 py-2 disabled:opacity-50';

export function RequestAccess({ project, user, onRefresh, onProfile }) {
  const [busy, setBusy] = useState(false);
  if (user && user.role !== 'investisseur') return null;
  const pending = project.access_status === 'pending';
  async function request() {
    setBusy(true);
    try {
      if (!pending) await accountRequest('/projects/' + project.id + '/access', 'POST');
      await onRefresh(project.id);
    } catch (err) { alert(err.message); }
    finally { setBusy(false); }
  }
  return <section className="p-6 space-y-3 bg-white border border-slate-200 rounded-3xl text-sm">
    <h3 className="font-bold">Dossier confidentiel · PDF et assistant</h3>
    {user?.investor_status !== 'validated'
      ? <button className={button} onClick={onProfile}>{user ? 'Vérifier mon profil investisseur' : 'Se connecter'}</button>
      : <>
        {pending && <p>Demande en attente de décision.</p>}
        {project.access_status === 'revoked' && <p>Accès refusé ou révoqué.</p>}
        <button className={button} disabled={busy} onClick={request}>{pending ? 'Actualiser' : 'Demander l’accès au dossier'}</button>
      </>}
  </section>;
}

export function ManageAccess() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState('');
  async function refresh() {
    setError('');
    try { setRows(await accountRequest('/admin/authorizations')); }
    catch (err) { setError(err.message); }
  }
  useEffect(() => { refresh(); }, []);
  async function decide(row, action) {
    try {
      await api.manageAdminAuthorization(row.investor_id, row.project_id, action);
      await refresh();
    } catch (err) { setError(err.message); }
  }
  return <section className="pb-5 border-b border-slate-200 text-sm space-y-3">
    <div className="flex justify-between gap-4">
      <h3 className="font-bold uppercase">Accès aux dossiers confidentiels</h3>
      <button onClick={refresh} className="underline">Actualiser</button>
    </div>
    {error && <p role="alert" className="text-red-700">{error}</p>}
    {!rows.length && !error && <p>Aucune demande.</p>}
    {rows.map(row => <div key={row.id} className="flex flex-wrap gap-3 items-center">
      <span className="flex-1">{row.investor} · {row.project}</span>
      {row.status === 'pending' && <button className={button} onClick={() => decide(row, 'grant')}>Accorder</button>}
      {row.status === 'revoked' ? <span>Accès fermé</span> :
        <button className="text-red-800 font-bold" onClick={() => decide(row, 'revoke')}>{row.status === 'pending' ? 'Refuser' : 'Révoquer'}</button>}
    </div>)}
  </section>;
}
