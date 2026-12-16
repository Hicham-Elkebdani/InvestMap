import { useEffect, useState } from 'react';
import { accountRequest, api } from '../api';

export function Thread({ request }) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [sending, setSending] = useState(false);
  const path = '/contact-requests/' + request.id + '/messages';

  useEffect(() => {
    if (!open || sending) return;
    let current = true;
    let timer;
    async function refresh() {
      try {
        const rows = await accountRequest(path);
        if (current) {
          setMessages(rows);
          setError('');
          timer = setTimeout(refresh, 15000);
        }
      } catch (err) {
        if (current) { setMessages([]); setError(err.message); }
      }
    }
    refresh();
    return () => { current = false; clearTimeout(timer); };
  }, [path, open, sending]);

  async function send(event) {
    event.preventDefault();
    if (!text.trim() || sending) return;
    setSending(true);
    try {
      const message = await accountRequest(path, 'POST', { body: text.trim() });
      setMessages(old => [...old, message]);
      setText('');
    } catch (err) {
      setError(err.message);
    } finally { setSending(false); }
  }

  if (request.status !== 'accepted') return null;
  return <div className="space-y-3 text-sm">
    <button aria-expanded={open} className="text-emerald-700 font-bold" onClick={() => setOpen(!open)}>
      {open ? 'Fermer la discussion' : 'Ouvrir la discussion'}
    </button>
    {open && <>
      <div className="max-h-72 space-y-2 overflow-y-auto" role="log" aria-label="Messages privés">
        {messages.map(m => <div key={m.id} className={'break-words whitespace-pre-wrap rounded-xl p-3 max-w-[90%] ' +
          (m.mine ? 'ml-auto bg-emerald-800 text-white' : 'bg-slate-100 text-slate-900')}>
          <div className="text-xs mb-1">{m.mine ? 'Vous' : 'Interlocuteur'} · {new Date(m.created_at).toLocaleString('fr-FR')}</div>
          {m.body}
        </div>)}
      </div>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={send} className="space-y-2">
        <textarea className="p-3 rounded-xl bg-white border border-slate-200 w-full" value={text} maxLength={3000}
          disabled={sending} onChange={e => setText(e.target.value)} placeholder="Votre message" aria-label="Votre message" />
        <button disabled={sending || !text.trim()} className="bg-emerald-800 text-white font-bold px-4 py-2 rounded-xl disabled:opacity-50">Envoyer</button>
      </form>
    </>}
  </div>;
}

export function SentRequests() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState('');
  useEffect(() => { api.getMyContactRequests().then(setRows).catch(err => setError(err.message)); }, []);
  return <section className="space-y-3">
    <h2 className="font-bold text-lg">Mes demandes et messages ({rows.length})</h2>
    {error && <p role="alert">{error}</p>}
    {!rows.length && !error && <p>Vos demandes de mise en relation apparaîtront ici.</p>}
    {rows.map(req => <article key={req.id} className="bg-white rounded-2xl p-4 text-sm border border-slate-200 space-y-2">
      <h3 className="font-bold">{req.project_title} · {{ pending: 'En attente', accepted: 'Acceptée', rejected: 'Refusée' }[req.status]}</h3>
      <p>{req.message}</p>
      {req.response_message && <p>Réponse du porteur — {req.response_message}</p>}
      <Thread request={req} />
    </article>)}
  </section>;
}
