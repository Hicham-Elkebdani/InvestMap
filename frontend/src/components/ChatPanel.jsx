import { Bot, Globe2, LockKeyhole, X } from 'lucide-react';
import AssistantChat from './AssistantChat';
import PublicChat from './PublicChat';

export default function ChatPanel({ mode, onMode, user, project, projects, onSelect, onLogin, onClose, initialThread }) {
  const isPublic = mode === 'public';
  const choices = new Map(projects.map(item => [item.id, item]));
  if (project) choices.set(project.id, project);
  return <div id="investmap-chat" className="chat-popover" role="dialog" aria-label="Assistant InvestMap">
    <div className="chat-popover-top">
      <span className="chat-header-icon"><Bot size={20} aria-hidden="true" /></span>
      <span className="chat-header-copy"><strong>Assistant InvestMap</strong>
        <small>{isPublic ? 'Catalogue publié et aide' : 'Questions sur les PDF autorisés'}</small>
      </span>
      <button className="chat-close" onClick={onClose} aria-label="Fermer l’assistant"><X size={18} /></button>
    </div>
    <div className="chat-modes" role="group" aria-label="Choisir le type de conversation">
      <button type="button" aria-pressed={isPublic} onClick={() => onMode('public')}><Globe2 size={14} aria-hidden="true" />Chat public</button>
      <button type="button" aria-pressed={!isPublic} onClick={() => onMode('private')}><LockKeyhole size={14} aria-hidden="true" />Dossier privé</button>
    </div>
    {isPublic ? <PublicChat onSelect={async id => { if (await onSelect(id)) onClose(); }} /> :
      !user ? <div className="chat-locked">
        <LockKeyhole size={24} />
        <strong>Accès au dossier privé</strong>
        <p>Connectez-vous pour interroger les documents auxquels vous avez accès et retrouver vos conversations.</p>
        <button onClick={onLogin}>Se connecter</button>
      </div> : <>
        <div className="assistant-history">
          <select value={project?.id || ''} onChange={e => onSelect(e.target.value)} aria-label="Dossier à interroger">
            <option disabled value="">Choisir un dossier</option>
            {[...choices.values()].map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
          </select>
        </div>
        {project ? <AssistantChat
          key={[initialThread, user.id, project.id, project.current_version?.id, project.is_authorized, project.document?.id, project.document?.processing_status].join('/')}
          initialThread={initialThread} project={project} currentUser={user} /> :
          <div className="chat-locked"><strong>Choisissez un projet</strong>
            <p>L’assistant vérifiera votre accès avant de rechercher des extraits dans le dossier.</p>
          </div>}
      </>}
  </div>;
}
