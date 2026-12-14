// Ce que les agents attendent de toi en dehors des jalons : une action à faire, une question.
// Affiché en tête du projet, au-dessus des onglets, et sur la page « À valider ».
import { useState } from "react";
import { Check, ChevronDown, ListChecks, MessageCircleQuestionMark, Send } from "lucide-react";
import { AttachPicker } from "./Attachments.jsx";
import { Ago, Alert, Rich } from "./components.jsx";
import { agentName, post } from "./lib.js";

function RequestCard({ item, projectName, onDone }) {
  const [answer, setAnswer] = useState("");
  const [files, setFiles] = useState([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState(false); // remarque facultative d'une action, dépliée à la demande
  const question = item.kind === "question";
  const Icon = question ? MessageCircleQuestionMark : ListChecks;
  const fieldId = `reponse-${item.id}`;

  async function close(status) {
    if (status === "abandonnee" && !window.confirm("Retirer cette demande ? Claude saura qu'elle n'est plus d'actualité.")) return;
    setError("");
    setBusy(status);
    try {
      // « Plus d'actualité » n'emporte pas les fichiers : ils ne servent plus.
      await post(`/requests/${item.id}/close`, { status, answer, pieces_jointes: status === "abandonnee" ? [] : files });
      onDone();
    } catch (e) {
      setError(e.message);
      setBusy("");
    }
  }

  return (
    <li className={`request ${item.kind}`}>
      <p className="request-kind"><Icon size={18} aria-hidden="true" />{question ? "Question" : "À faire"}</p>
      <h3>{item.title}</h3>
      <p className="meta">
        {projectName && <><a href={`#/projet/${item.project_slug}`}>{projectName}</a> · </>}
        {agentName(item.requested_by)}, <Ago iso={item.created_at} />
      </p>
      {item.detail && <Rich text={item.detail} className="request-detail" />}
      <form className="request-form" onSubmit={(e) => { e.preventDefault(); close(question ? "repondue" : "faite"); }}>
        {(question || note) && (
          <>
            <label htmlFor={fieldId}>
              {question ? "Ta réponse" : "Remarque pour Claude"} {!question && <span>(facultatif)</span>}
            </label>
            <textarea id={fieldId} name="reponse" rows={question ? 3 : 2} value={answer} onChange={(e) => setAnswer(e.target.value)} autoFocus={note && !question} />
            <AttachPicker files={files} setFiles={setFiles} disabled={!!busy} />
          </>
        )}
        <div className="buttons">
          <button className="primary" type="submit" disabled={!!busy || (question && !answer.trim() && !files.length)}>
            {question ? <Send size={18} aria-hidden="true" /> : <Check size={18} aria-hidden="true" />}
            {question ? (busy === "repondue" ? "Envoi…" : "Répondre") : busy === "faite" ? "Enregistrement…" : "C'est fait"}
          </button>
          {!question && !note && <button type="button" className="link" onClick={() => setNote(true)}>Ajouter une remarque ou un fichier</button>}
          <button type="button" className="link" disabled={!!busy} onClick={() => close("abandonnee")}>Plus d'actualité</button>
        </div>
        {error && <Alert>{error}</Alert>}
      </form>
    </li>
  );
}

// « 3 actions et 2 questions »
function countText(items) {
  const questions = items.filter((d) => d.kind === "question").length;
  const actions = items.length - questions;
  return [actions && `${actions} action${actions > 1 ? "s" : ""}`, questions && `${questions} question${questions > 1 ? "s" : ""}`].filter(Boolean).join(" et ");
}

// Les actions d'abord : elles débloquent souvent la suite.
const byPriority = (a, b) => (a.kind === "question") - (b.kind === "question") || a.id - b.id;

// Page « À valider » : un bloc repliable par projet, pour ne pas noyer la page sous les demandes.
export function RequestsByProject({ items, nameOf, onDone }) {
  if (!items.length) return null;
  const groups = new Map();
  for (const d of [...items].sort(byPriority)) {
    if (!groups.has(d.project_slug)) groups.set(d.project_slug, []);
    groups.get(d.project_slug).push(d);
  }
  return (
    <section className="requests" aria-labelledby="requests-title">
      <div className="requests-head">
        <h2 id="requests-title">Demandes de Claude</h2>
        <p className="meta">{countText(items)} · touche un projet pour les voir</p>
      </div>
      <ul className="request-groups">
        {[...groups].map(([slug, list]) => (
          <li key={slug}>
            <details className="request-group">
              <summary>
                <span className="group-name">{nameOf?.(slug) || slug}</span>
                <span className="meta">{countText(list)}</span>
                <ChevronDown size={20} aria-hidden="true" className="chevron" />
              </summary>
              <ul>
                {list.map((d) => <RequestCard key={d.id} item={d} onDone={onDone} />)}
              </ul>
              <p className="group-link"><a href={`#/projet/${slug}`}>Ouvrir le projet</a></p>
            </details>
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Requests({ items, nameOf, onDone, title = "À faire de ton côté" }) {
  if (!items.length) return null;
  return (
    <section className="requests" aria-labelledby="requests-title">
      <div className="requests-head">
        <h2 id="requests-title">{title}</h2>
        <p className="meta">{countText(items)} · Claude reprend quand tout est traité</p>
      </div>
      <ul>
        {[...items].sort(byPriority).map((d) => (
          <RequestCard key={d.id} item={d} projectName={nameOf?.(d.project_slug)} onDone={onDone} />
        ))}
      </ul>
    </section>
  );
}
