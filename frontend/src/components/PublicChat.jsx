import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Bot, Send, Sparkles } from 'lucide-react';
import { api } from '../api';
import { formatDirhams } from '../money';

const examples = [
  'Quels projets recherchent moins de 1 million DH ?',
  'Recommande-moi des projets AgriTech',
  'Comment comparer des projets ?',
  'Comment accéder aux PDF privés ?',
];

export default function PublicChat({ onSelect }) {
  const [turns, setTurns] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const log = useRef(null);
  const editor = useRef(null);

  useEffect(() => {
    const container = log.current;
    container.scrollTop = container.scrollHeight;
    if (!loading) editor.current.focus();
  }, [turns, loading]);

  async function ask(text) {
    const question = text.trim();
    if (!question || loading) return;
    const previous = turns.findLast(turn => turn.response)?.question;
    setTurns(old => [...old, { question }]);
    setInput('');
    setLoading(true);
    try {
      const response = await api.askPublic(question, previous);
      setTurns(old => [...old.slice(0, -1), { question, response }]);
    } catch (error) {
      setTurns(old => [...old.slice(0, -1), { question, error: error.message }]);
    } finally { setLoading(false); }
  }

  return <div className="assistant-chat">
    <div ref={log} role="log" aria-live="polite" aria-label="Conversation publique" className="assistant-messages">
      <div className="assistant-message from-assistant">
        <span className="assistant-message-icon"><Bot size={16} /></span>
        <div className="assistant-bubble">
          <p>Bonjour ! Je peux vous aider à explorer les projets publiés ou à utiliser InvestMap. Quel secteur, quelle région ou quel budget vous intéresse ?</p>
        </div>
      </div>
      {!turns.length && <div className="assistant-suggestions public-examples">
        <span><Sparkles size={14} /> Pour commencer</span>
        <div className="assistant-suggestion-list">
          {examples.map(q => <button key={q} onClick={() => ask(q)}>{q}</button>)}
        </div>
      </div>}
      {turns.map(({ question, response, error }, index) => <div key={index} className="public-turn">
        <div className="assistant-message from-user"><div className="assistant-bubble"><p>{question}</p></div></div>
        {(response || error) && <div className="assistant-message from-assistant">
          <span className="assistant-message-icon"><Bot size={16} /></span>
          <div className={'assistant-bubble' + (error ? ' is-error' : '')}>
            <p>{error || response.answer}</p>
            {response?.projects.map(p => <button className="public-result" key={p.id} onClick={() => onSelect(p.id)}>
              <strong>{p.title} <ArrowRight size={14} /></strong>
              <span>{[p.sector, p.city, p.region].filter(Boolean).join(' · ')}</span>
              <span>{[p.stage, formatDirhams(p.target_amount_dh)].filter(Boolean).join(' · ')}</span>
            </button>)}
            {response && <small>Groq · {response.projects.length ? 'Catalogue public' : 'InvestMap'}</small>}
            {error && <button className="public-retry" disabled={loading} onClick={() => ask(question)}>Réessayer</button>}
          </div>
        </div>}
      </div>)}
      {loading && <div className="assistant-typing" role="status"><i /><i /><i /><span className="sr-only">Recherche en cours</span></div>}
    </div>
    <form className="assistant-composer" onSubmit={e => { e.preventDefault(); ask(input); }}>
      <div className="assistant-input-wrap">
        <textarea ref={editor} rows={2} maxLength={600} value={input} disabled={loading}
          onChange={e => setInput(e.target.value)} aria-label="Question publique" placeholder="Rechercher un projet ou poser une question…"
          onKeyDown={e => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              ask(input);
            }
          }} />
        <button disabled={!input.trim() || loading} type="submit" aria-label="Envoyer la question publique"><Send size={18} /></button>
      </div>
      <small>Questions envoyées à Groq. Évitez toute donnée confidentielle.</small>
    </form>
  </div>;
}
