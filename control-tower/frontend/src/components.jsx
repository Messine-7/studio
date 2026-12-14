// Briques de l'interface, partagées entre les pages.
import { useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Check, CircleAlert, CircleCheck, CircleX, Clock, FileText, Hourglass, MessageSquare, X } from "lucide-react";
import { AttachmentList, AttachPicker } from "./Attachments.jsx";
import { ago, agentName, folder, fullDate, KIND_LABELS, post, since, trackPhases } from "./lib.js";

// Texte Markdown écrit par les agents (titres, gras, listes, tableaux).
// Liens dans un nouvel onglet ; aucune image (elle chargerait une adresse externe) ;
// les tableaux défilent dans leur cadre sur téléphone au lieu d'élargir la page.
const MD_COMPONENTS = {
  a: ({ href, children }) => <a href={href} target="_blank" rel="noreferrer">{children}</a>,
  table: ({ children }) => <div className="table-wrap" tabIndex={0}><table>{children}</table></div>,
};

export function Rich({ text, className = "" }) {
  return (
    <div className={`md ${className}`.trim()}>
      <Markdown remarkPlugins={[remarkGfm]} disallowedElements={["img"]} components={MD_COMPONENTS}>{text}</Markdown>
    </div>
  );
}

// Texte d'agent dans une liste : deux lignes, puis « Lire la suite » s'il est long.
export function MoreText({ text, limit = 160 }) {
  const [open, setOpen] = useState(false);
  if (!text) return null;
  if (text.length <= limit) return <p className="clip">{text}</p>;
  return (
    <>
      {open ? <Rich text={text} className="more-body" /> : <p className="clip">{text}</p>}
      <button type="button" className="link" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Réduire" : "Lire la suite"}
      </button>
    </>
  );
}

export function Ago({ iso }) {
  return <time dateTime={iso} title={fullDate(iso)}>{ago(iso)}</time>;
}

export function Alert({ children, onRetry }) {
  return (
    <div className="alert" role="alert">
      <CircleAlert size={20} aria-hidden="true" />
      <span>{children}</span>
      {onRetry && <button onClick={onRetry}>Réessayer</button>}
    </div>
  );
}

export function Skeleton() {
  return (
    <div className="skeletons" role="status" aria-label="Chargement">
      <div /><div /><div />
    </div>
  );
}

export function Section({ title, count, empty, action, children }) {
  return (
    <section className="block">
      <div className="block-head"><h2>{title}{count > 0 && <span className="count">{count}</span>}</h2>{action}</div>
      {count === 0 ? <p className="quiet">{empty}</p> : children}
    </section>
  );
}

// Ce que fait Claude Code sur un projet, d'après les hooks du plugin.
export function WorkState({ work, idle }) {
  if (work?.state === "actif") return <p className="work on"><span className="dot" aria-hidden="true" />Claude travaille depuis {since(work.started_at)}</p>;
  if (work?.state === "attente") return <p className="work wait"><Clock size={16} aria-hidden="true" />Claude attend ta réponse depuis {since(work.updated_at)}</p>;
  if (work?.state === "pret") return <p className="work ready"><MessageSquare size={16} aria-hidden="true" />Session ouverte, Claude attend ta demande</p>;
  if (!idle) return null;
  return <p className="work"><span className="dot" aria-hidden="true" />Claude ne travaille pas{work && <> · dernière activité {ago(work.updated_at)}</>}</p>;
}

// État d'un projet calculé par la tour : mission, session, validation, file, échec ou repos.
const STATUS_LOOK = {
  mission: ["on", null],
  actif: ["on", null],
  attente: ["wait", Clock],
  validation: ["wait", Clock],
  file: ["queued", Hourglass],
  relance: ["wait", CircleAlert],
  demande: ["wait", Clock],
  pret: ["ready", MessageSquare],
  echec: ["fail", CircleAlert],
  repos: ["", null],
};

export function ProjectStatus({ status, detail }) {
  if (!status) return null;
  const [look, Icon] = STATUS_LOOK[status.code] || STATUS_LOOK.repos;
  return (
    <div className={`work ${look}`} role="status">
      {Icon ? <Icon size={16} aria-hidden="true" /> : <span className="dot" aria-hidden="true" />}
      <span>
        {status.label}
        {status.since && ["mission", "actif", "attente", "file", "relance"].includes(status.code) && <span className="since"> · depuis {since(status.since)}</span>}
        {detail && status.detail && <span className="work-detail">{status.detail}</span>}
      </span>
    </div>
  );
}

// Sessions en cours, y compris hors des projets de la tour.
export function Sessions({ sessions, projects }) {
  return (
    <ul className="rows">
      {sessions.map((w) => {
        const project = projects.find((p) => p.id === w.project_id);
        return (
          <li key={w.session_id}>
            <div>
              <strong>{project ? <a href={`#/projet/${project.slug}`}>{project.name}</a> : folder(w.folder) || "Dossier inconnu"}</strong>
              <WorkState work={w} />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

// Signature de la tour : la route du projet, de l'idée à l'exploitation.
export function PhaseTrack({ phase, track }) {
  const phases = trackPhases(track);
  const current = phases.findIndex(([key]) => key === phase);
  if (current < 0) return <p className="track-label">{phase === "abandonne" ? "Projet abandonné" : phase}</p>;
  return (
    <div className="track-box">
      <ol className="track" aria-label={track === "perso" ? "Avancement du projet perso" : "Avancement du projet"}
        style={{ "--steps": phases.length, "--steps-before-last": phases.length - 1 }}>
        {phases.map(([key, label], i) => (
          <li key={key} className={i < current ? "done" : i === current ? "now" : ""} aria-current={i === current ? "step" : undefined}>
            <span>{label}</span>
          </li>
        ))}
      </ol>
      <p className="track-label" aria-hidden="true">{phases[current][1]}, étape {current + 1} sur {phases.length}</p>
    </div>
  );
}

const MILESTONE_STATE = {
  en_attente: [Clock, "En attente de ta décision"],
  valide: [CircleCheck, "Validé"],
  refuse: [CircleX, "Refusé"],
};

export function Milestone({ item, projectName, onDecided }) {
  const [comment, setComment] = useState("");
  const [files, setFiles] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [Icon, label] = MILESTONE_STATE[item.status] || MILESTONE_STATE.en_attente;

  async function decide(status) {
    setError("");
    setBusy(status);
    try {
      await post(`/milestones/${item.id}/decision`, { status, comment, pieces_jointes: files });
      onDecided();
    } catch (e) {
      setError(e.message);
      setBusy("");
    }
  }

  return (
    <article className={`milestone ${item.status}`}>
      <p className="state"><Icon size={18} aria-hidden="true" />{label}</p>
      <h3>{item.title}</h3>
      <p className="meta">
        {projectName && <><a href={`#/projet/${item.project_slug}`}>{projectName}</a> · </>}
        {KIND_LABELS[item.kind] || item.kind} · demandé par {agentName(item.requested_by)}, <Ago iso={item.requested_at} />
      </p>
      {item.summary && <Rich text={item.summary} className="prose" />}
      {item.deliverables?.length > 0 && (
        <ul className="files">
          {item.deliverables.map((d) => <li key={d}><FileText size={16} aria-hidden="true" /><code>{d}</code></li>)}
        </ul>
      )}
      {item.status === "en_attente" ? (
        <div className="decide">
          <label>
            Commentaire pour les agents <span>(facultatif)</span>
            <textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} />
          </label>
          <AttachPicker files={files} setFiles={setFiles} disabled={!!busy} />
          <div className="buttons">
            <button className="primary" disabled={!!busy} onClick={() => decide("valide")}>
              <Check size={18} aria-hidden="true" />{busy === "valide" ? "Validation…" : "Valider"}
            </button>
            <button className="danger" disabled={!!busy} onClick={() => decide("refuse")}>
              <X size={18} aria-hidden="true" />{busy === "refuse" ? "Refus…" : "Refuser"}
            </button>
          </div>
          {error && <Alert>{error}</Alert>}
        </div>
      ) : (
        <>
          <p className="meta">Le {fullDate(item.decided_at)}{item.decision_comment && ` : « ${item.decision_comment} »`}</p>
          <AttachmentList items={item.pieces_jointes} />
        </>
      )}
    </article>
  );
}

export function Projects({ projects }) {
  if (!projects.length)
    return (
      <div className="empty">
        <p>Aucun projet pour l'instant.</p>
        <p>Décris ton idée à Claude avec le bouton « Nouveau projet ».</p>
      </div>
    );
  return (
    <ul className="strips">
      {projects.map((p) => (
        <li key={p.slug}>
          <a className="strip" href={`#/projet/${p.slug}`}>
            <span>
              <strong>{p.name}</strong>
              <span className="strip-desc">{p.description}</span>
            </span>
            {p.status ? <ProjectStatus status={p.status} /> : <WorkState work={p.work} />}
            <PhaseTrack phase={p.phase} track={p.track} />
            {p.pending_validations > 0 && <span className="waiting"><Clock size={16} aria-hidden="true" />{p.pending_validations} à valider</span>}
            {p.open_requests > 0 && <span className="waiting"><Clock size={16} aria-hidden="true" />{p.open_requests} demande{p.open_requests > 1 ? "s" : ""} pour toi</span>}
          </a>
        </li>
      ))}
    </ul>
  );
}

export function Runs({ runs }) {
  if (!runs.length) return <p className="quiet">Aucune mission d'agent enregistrée.</p>;
  return (
    <ul className="rows">
      {runs.map((r) => (
        <li key={r.id}>
          <div>
            <strong>{agentName(r.agent_type)}</strong>
            <p className="clip">{r.summary || "Mission terminée"}</p>
            {r.cwd && <p className="meta">{folder(r.cwd)}</p>}
          </div>
          <Ago iso={r.created_at} />
        </li>
      ))}
    </ul>
  );
}
