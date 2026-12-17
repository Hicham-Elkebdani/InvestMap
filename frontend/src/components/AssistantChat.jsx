import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, Bot, FileText, LockKeyhole, Send, Sparkles } from 'lucide-react';
import { api } from '../api';

function answerMessage(response) {
  return {
    sender: 'assistant', text: response.answer, citations: response.citations || [],
    isFound: response.is_found_in_dossier, mode: response.mode,
  };
}

export default function AssistantChat({ project, currentUser, initialThread }) {
  const hasDocument = project.document?.processing_status === 'completed';
  const isAuthorized = Boolean(currentUser && project.is_authorized);
  const canAsk = isAuthorized && hasDocument;
  const accessMessage = !currentUser
    ? 'Connectez-vous pour accéder à un dossier autorisé.'
    : !isAuthorized
      ? `Votre compte n’a pas accès au dossier de ${project.title}. L’accès doit être accordé par un administrateur.`
      : null;
  const documentMessage = !hasDocument
    ? 'Ce projet ne possède pas encore de PDF traité pour l’assistant documentaire.'
    : null;
  const [messages, setMessages] = useState([{
    sender: 'assistant',
    text: `Bonjour${currentUser?.full_name ? ` ${currentUser.full_name.split(' ')[0]}` : ''} ! ${canAsk ? `Posez-moi une question sur ${project.title}. Je m'appuierai sur les informations disponibles dans son dossier.` : `L’assistant documentaire de ${project.title} n’est pas accessible pour le moment.`}`,
  }]);
  const [inputQuestion, setInputQuestion] = useState('');
  const [sampleQuestions, setSampleQuestions] = useState([]);
  const [isLoading, setIsLoading] = useState(Boolean(initialThread && canAsk));
  const [conversationId, setConversationId] = useState('');
  const [threads, setThreads] = useState([]);
  const welcome = useRef(messages[0]);
  const messagesRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (!canAsk || !project.id) return;
    api.getSampleQuestions(project.id).then(setSampleQuestions).catch(() => {});
  }, [project.id, canAsk]);

  useEffect(() => {
    const container = messagesRef.current;
    if (container) container.scrollTop = container.scrollHeight;
  }, [messages, isLoading]);

  useEffect(() => {
    if (canAsk) inputRef.current?.focus();
  }, [canAsk]);

  useEffect(() => {
    if (!canAsk || isLoading) return;
    let current = true;
    const refresh = async () => {
      try {
        const list = await api.assistantHistory(project.id);
        if (!current) return;
        setThreads(list);
        if (conversationId && !list.some(item => item.id === conversationId)) {
          setMessages([welcome.current]);
          setConversationId('');
          setInputQuestion('');
        }
      } catch (error) {
        if (!current) return;
        setThreads([]);
        setConversationId('');
        setMessages([{ sender: 'assistant', isError: true, text: error.message }]);
      }
    };
    refresh();
    window.addEventListener('focus', refresh);
    return () => { current = false; window.removeEventListener('focus', refresh); };
  }, [canAsk, project.id, conversationId, isLoading]);

  const openThread = async (id) => {
    setMessages([welcome.current]);
    setInputQuestion('');
    setConversationId(id);
    if (!id) return;
    setIsLoading(true);
    try {
      const turns = await api.assistantHistory(project.id, id);
      setMessages(turns.flatMap(turn => [
        { sender: 'user', text: turn.question }, answerMessage(turn.response),
      ]));
    } catch (error) {
      setConversationId('');
      setThreads([]);
      setMessages([{ sender: 'assistant', isError: true, text: error.message }]);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (!initialThread || !canAsk) return;
    let active = true;
    api.assistantHistory(project.id, initialThread).then(turns => {
      if (!active) return;
      setConversationId(initialThread);
      setMessages(turns.flatMap(turn => [
        { sender: 'user', text: turn.question }, answerMessage(turn.response),
      ]));
    }).catch(error => {
      if (active) setMessages([{ sender: 'assistant', isError: true, text: error.message }]);
    }).finally(() => { if (active) setIsLoading(false); });
    return () => { active = false; };
  }, [initialThread, canAsk, project.id]);

  const handleSend = async (questionText) => {
    const question = (questionText || inputQuestion).trim();
    if (!question || isLoading || !canAsk) return;

    setMessages((previous) => [...previous, { sender: 'user', text: question }]);
    setInputQuestion('');
    setIsLoading(true);

    try {
      const response = await api.askAssistant(project.id, question, conversationId);
      setConversationId(response.conversation_id);
      setMessages((previous) => [...previous, answerMessage(response)]);
    } catch (error) {
      setConversationId('');
      setThreads([]);
      setMessages([{
        sender: 'assistant',
        isError: true,
        text: error.message,
      }]);
    } finally {
      setIsLoading(false);
      inputRef.current?.focus();
    }
  };

  return (
    <div className="assistant-chat">
      <div className="assistant-context">
        <div className="assistant-context-copy">
          <span className="assistant-context-label">DOSSIER SÉLECTIONNÉ</span>
          <strong title={project.title}>{project.title}</strong>
          <small title={project.document?.file_name || ''}>
            {project.documents?.length > 1 ? project.documents.length + ' documents' : project.document?.file_name || 'Fiche du projet'}
          </small>
        </div>
        <span className={`assistant-access ${canAsk ? 'is-allowed' : 'is-locked'}`}>
          <LockKeyhole size={12} aria-hidden="true" />
          {canAsk ? 'Accès autorisé' : 'Assistant indisponible'}
        </span>
      </div>

      {!canAsk && (
        <div className="assistant-access-note" role="status">
          <LockKeyhole size={17} aria-hidden="true" />
          <p>{accessMessage} {documentMessage} Sélectionnez un projet avec un dossier accessible pour continuer.</p>
        </div>
      )}

      {canAsk && threads.length > 0 && (
        <div className="assistant-history">
          <select aria-label="Historique de ce dossier" disabled={isLoading}
                  value={conversationId} onChange={event => openThread(event.target.value)}>
            <option value="">Nouvelle conversation</option>
            {threads.map(thread => (
              <option key={thread.id} value={thread.id}>
                {thread.title} · {new Date(thread.updated_at).toLocaleString('fr-FR')}
              </option>
            ))}
          </select>
          <button type="button" disabled={isLoading || !conversationId} onClick={() => openThread('')}>
            + Nouvelle
          </button>
        </div>
      )}

      <div ref={messagesRef} className="assistant-messages" role="log" aria-label="Conversation avec l’assistant" aria-live="polite">
      {canAsk && !conversationId && messages.length === 1 && sampleQuestions.length > 0 && (
        <div className="assistant-suggestions">
          <span><Sparkles size={14} aria-hidden="true" /> Questions suggérées</span>
          <div className="assistant-suggestion-list">
            {sampleQuestions.slice(0, 4).map((item) => (
              <button key={item.id} type="button" onClick={() => handleSend(item.question)} disabled={isLoading}>
                {item.question}
              </button>
            ))}
          </div>
        </div>
      )}

        {messages.map((message, index) => (
          <div key={index} className={`assistant-message ${message.sender === 'user' ? 'from-user' : 'from-assistant'}`}>
            {message.sender === 'assistant' && <span className="assistant-message-icon" aria-hidden="true"><Bot size={15} /></span>}
            <div className={`assistant-bubble ${message.isError ? 'is-error' : ''}`}>
              <p>{message.text}</p>
              {message.isFound && message.mode === 'groq_live' && <small>Groq · sources vérifiées</small>}
              {message.isFound && message.mode === 'extraction_locale' && <small>Extrait local · sans appel à Groq</small>}
              {message.citations?.length > 0 && (
                <div className="assistant-citations">
                  <span>Sources du dossier</span>
                  {message.citations.map((citation, citationIndex) => (
                    <div className="assistant-citation" key={`${citation.document_name}-${citation.page_number}-${citationIndex}`}>
                      <div><FileText size={13} aria-hidden="true" /><strong title={citation.document_name}>{citation.document_name}</strong><span>p. {citation.page_number}{citation.header_page && citation.header_page !== citation.page_number ? ` · en-tête p. ${citation.header_page}` : ''}</span></div>
                      {citation.quote && <p>« {citation.quote} »</p>}
                    </div>
                  ))}
                </div>
              )}
              {message.isFound === false && (
                <span className="assistant-absence"><AlertCircle size={13} aria-hidden="true" /> Preuves insuffisantes dans ce dossier</span>
              )}
            </div>
          </div>
        ))}
        {isLoading && (
          <div className="assistant-message from-assistant" role="status">
            <span className="assistant-message-icon" aria-hidden="true"><Bot size={15} /></span>
            <div className="assistant-typing"><i /><i /><i /><span className="sr-only">L’assistant prépare sa réponse</span></div>
          </div>
        )}
      </div>

      <form className="assistant-composer" onSubmit={(event) => { event.preventDefault(); handleSend(); }}>
        <div className="assistant-input-wrap">
          <textarea
            ref={inputRef}
            rows={2}
            maxLength={800}
            value={inputQuestion}
            onChange={(event) => setInputQuestion(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                handleSend();
              }
            }}
            disabled={!canAsk || isLoading}
            placeholder={canAsk ? 'Posez votre question sur le projet…' : 'Dossier accessible et PDF traité requis'}
            aria-label="Question à poser à l’assistant"
          />
          <button type="submit" disabled={!canAsk || !inputQuestion.trim() || isLoading} aria-label="Envoyer la question">
            <Send size={18} aria-hidden="true" />
          </button>
        </div>
        <small>Entrée pour envoyer · Maj + Entrée pour une nouvelle ligne</small>
      </form>
    </div>
  );
}
