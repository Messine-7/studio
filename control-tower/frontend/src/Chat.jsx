// Fenêtre de chat avec Claude : sur un projet (slug), ou pour en préparer un nouveau (slug vide).
import { useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import { ArrowUp, Eraser, X } from "lucide-react";
import { Alert } from "./components.jsx";
import { api, post, streamChat } from "./lib.js";

const PHONE = window.matchMedia("(max-width: 760px)");

// Réponse de Claude : liens dans un nouvel onglet, aucune image (elle chargerait une adresse externe).
function Answer({ text }) {
  return (
    <div className="answer">
      <Markdown disallowedElements={["img"]} components={{ a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a> }}>
        {text}
      </Markdown>
    </div>
  );
}

function Proposal({ proposal, onCreated }) {
  const [name, setName] = useState(proposal.nom);
  const [description, setDescription] = useState(proposal.description);
  const [summary, setSummary] = useState(proposal.resume);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function create(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      onCreated(await post("/chat/project", { name, description, summary }));
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <form className="proposal" onSubmit={create}>
      <label>Nom du projet<input required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} /></label>
      <label>Description<input value={description} onChange={(e) => setDescription(e.target.value)} /></label>
      <label>Cadrage pour les agents<textarea rows={6} value={summary} onChange={(e) => setSummary(e.target.value)} /></label>
      {error && <Alert>{error}</Alert>}
      <button className="primary" type="submit" disabled={busy}>{busy ? "Création…" : "Créer le projet"}</button>
    </form>
  );
}

export default function Chat({ slug = "", name, onClose, onCreated }) {
  const dialog = useRef(null);
  const log = useRef(null);
  const field = useRef(null);
  const alive = useRef(true);
  const [thread, setThread] = useState(null); // { configured, busy, messages }
  const [live, setLive] = useState(null); // réponse en cours : { question, text }
  const [draft, setDraft] = useState("");
  const [error, setError] = useState("");

  async function load() {
    try {
      const data = await api(`/chat?project=${encodeURIComponent(slug)}`);
      if (!alive.current) return;
      setThread(data);
      setError("");
    } catch (e) {
      if (alive.current) setError(e.message);
    }
  }

  // Plein écran et modal sur iPhone, panneau à côté de la page sur ordinateur.
  useEffect(() => {
    alive.current = true;
    const box = dialog.current;
    const opener = document.activeElement;
    if (PHONE.matches) box.showModal();
    else box.show();
    field.current?.focus();
    load();

    // Le clavier de l'iPhone réduit la zone visible : la fenêtre s'y adapte.
    const view = window.visualViewport;
    const fit = () => {
      box.style.setProperty("--view-height", `${view.height}px`);
      box.style.setProperty("--view-top", `${view.offsetTop}px`);
    };
    fit();
    view.addEventListener("resize", fit);
    view.addEventListener("scroll", fit);
    return () => {
      alive.current = false;
      view.removeEventListener("resize", fit);
      view.removeEventListener("scroll", fit);
      box.close();
      opener?.focus?.();
    };
  }, []);

  // Réponse lancée avant la fermeture de la fenêtre : on attend qu'elle arrive.
  const waiting = !!thread?.busy && !live;
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [waiting]);

  const follow = useRef(true);
  useEffect(() => {
    if (follow.current && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [thread, live, error]);

  const messages = thread?.messages || [];
  const busy = !!live || waiting;

  async function send() {
    const question = draft.trim();
    if (!question || busy || !thread?.configured) return;
    follow.current = true;
    setDraft("");
    setError("");
    setLive({ question, text: "" });
    try {
      let finished = false;
      await streamChat(slug, question, (event) => {
        if (event.type === "error") throw new Error(event.detail);
        if (event.type === "done") finished = true;
        if (event.type === "text" && alive.current) setLive((l) => ({ ...l, text: l.text + event.text }));
      });
      if (!finished) throw new Error("La connexion a été coupée avant la fin de la réponse.");
      if (alive.current) await load();
    } catch (e) {
      if (!alive.current) return;
      // La question a pu être gardée (coupure réseau) ou retirée (échec de Claude) : le fil fait foi.
      let kept = false;
      try {
        const data = await api(`/chat?project=${encodeURIComponent(slug)}`);
        if (!alive.current) return;
        setThread(data);
        kept = data.messages.length > messages.length;
      } catch {
        /* la tour ne répond plus : le message d'origine suffit */
      }
      if (!kept) {
        setDraft((d) => d || question);
        setError(e.message);
      }
    }
    if (alive.current) {
      setLive(null);
      field.current?.focus();
    }
  }

  async function clear() {
    if (!window.confirm("Effacer cette conversation ?")) return;
    try {
      await api(`/chat?project=${encodeURIComponent(slug)}`, { method: "DELETE" });
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  const last = messages[messages.length - 1];
  const intro = slug
    ? "Pose une question sur ce projet : son avancement, une idée, un choix à faire. Claude connaît ses jalons, fonctionnalités, bugs, livrables et décisions."
    : "Décris ton idée, même floue. Claude t'aide à la préciser, puis te propose un projet à créer.";

  return (
    <dialog
      ref={dialog}
      className="chat"
      aria-labelledby="chat-title"
      onCancel={(e) => { e.preventDefault(); onClose(); }}
      onKeyDown={(e) => e.key === "Escape" && !e.nativeEvent.isComposing && onClose()}
    >
      <header className="chat-head">
        <h2 id="chat-title">{slug ? name : "Nouveau projet"}<small>Discussion avec Claude</small></h2>
        {messages.length > 0 && (
          <button className="icon" disabled={busy} onClick={clear} aria-label="Effacer la conversation" title="Effacer la conversation"><Eraser size={20} aria-hidden="true" /></button>
        )}
        <button className="icon" onClick={onClose} aria-label="Fermer" title="Fermer"><X size={20} aria-hidden="true" /></button>
      </header>

      <div
        className="chat-log"
        ref={log}
        tabIndex={0}
        role="log"
        aria-label="Conversation"
        onScroll={(e) => {
          const el = e.currentTarget;
          follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
        }}
      >
        {!thread && !error && <p className="quiet" role="status">Chargement…</p>}
        {thread && !thread.configured && (
          <div className="empty">
            <p><strong>Le chat n'est pas encore activé.</strong></p>
            <p>Sur le PC fixe, ajoute <code>TOWER_ANTHROPIC_API_KEY</code> dans <code>control-tower/.env</code>, puis relance la tour.</p>
          </div>
        )}
        {thread?.configured && !messages.length && !live && <p className="quiet">{intro}</p>}
        {messages.map((m) => (m.role === "user" ? <p key={m.id} className="mine">{m.content}</p> : <Answer key={m.id} text={m.content} />))}
        {!slug && !busy && last?.proposal && <Proposal key={last.id} proposal={last.proposal} onCreated={onCreated} />}
        {live && <p className="mine">{live.question}</p>}
        {live?.text && <Answer text={live.text} />}
        {busy && !live?.text && <p className="quiet thinking" role="status">Claude réfléchit…</p>}
        {error && <Alert onRetry={thread ? undefined : load}>{error}</Alert>}
      </div>

      <form className="chat-form" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <textarea
          ref={field}
          rows={1}
          maxLength={20000}
          aria-label="Message pour Claude"
          placeholder={slug ? "Ta question sur le projet" : "Ton idée de projet"}
          value={draft}
          disabled={!!thread && !thread.configured}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            // Sur ordinateur, Entrée envoie ; sur iPhone, elle va à la ligne.
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && !PHONE.matches) {
              e.preventDefault();
              send();
            }
          }}
        />
        <button className="primary icon" type="submit" disabled={!draft.trim() || busy || !thread?.configured} aria-label="Envoyer" title="Envoyer"><ArrowUp size={20} aria-hidden="true" /></button>
      </form>
    </dialog>
  );
}
