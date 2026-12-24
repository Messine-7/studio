// Page d'un projet : sa route, ses jalons, puis tout ce que les agents ont déposé.
import { useEffect, useState } from "react";
import { ArrowLeft, Check, MessageSquareText, X } from "lucide-react";
import { AttachmentList, AttachPicker } from "./Attachments.jsx";
import { Ago, Alert, Milestone, MoreText, PhaseTrack, ProjectStatus, Rich, Section, Skeleton, WorkState } from "./components.jsx";
import Missions from "./Missions.jsx";
import Requests from "./Requests.jsx";
import SwipeTabs from "./Tabs.jsx";
import { agentName, api, BUG_LABELS, FEATURE_LABELS, fullDate, post, remove, TRACKS } from "./lib.js";

// Parcours du projet : « Entreprise » (toutes les étapes) ou « Perso » (sans stratégie ni croissance).
function TrackSwitch({ project, onChange }) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const current = project.track || "entreprise";

  async function choose(track) {
    if (track === current) return;
    setError("");
    setBusy(track);
    try {
      await post(`/projects/${project.slug}/track`, { track });
      onChange();
    } catch (e) {
      setError(e.message);
    }
    setBusy("");
  }

  return (
    <>
      <div className="track-switch" role="group" aria-label="Parcours du projet">
        <span>Parcours</span>
        {TRACKS.map(([key, label]) => (
          <button key={key} type="button" aria-pressed={key === current} disabled={!!busy} onClick={() => choose(key)}>
            {busy === key ? `${label}…` : label}
          </button>
        ))}
      </div>
      {error && <Alert>{error}</Alert>}
    </>
  );
}

// Une fonctionnalité proposée par un agent : la lire en entier, la trier, et laisser des observations
// que les agents liront (lire_projet). Le tri reste modifiable : « Refuser » n'est pas définitif.
function FeatureRow({ feature: f, onChange }) {
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(f.observations || "");
  const [files, setFiles] = useState([]); // fichiers choisis, pas encore envoyés
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  // Observation modifiée ailleurs (autre appareil) : on la reprend, sauf si tu es en train d'écrire.
  const [base, setBase] = useState(f.observations || "");
  if ((f.observations || "") !== base) {
    if (draft.trim() === base) setDraft(f.observations || "");
    setBase(f.observations || "");
  }
  const changed = draft.trim() !== (f.observations || "") || files.length > 0;
  const pieces = f.pieces_jointes || [];
  const fieldId = `obs-${f.id}`;

  async function act(kind, status) {
    setError("");
    setSaved(false);
    setBusy(kind);
    try {
      if (changed) {
        await post(`/features/${f.id}/observations`, { observations: draft, pieces_jointes: files });
        setFiles([]);
      }
      if (status) await post(`/features/${f.id}/status`, { status });
      setSaved(!status);
      onChange();
    } catch (e) {
      setError(e.message);
    }
    setBusy("");
  }

  // Une vidéo arrive avec toutes ses images : elles se retirent ensemble.
  async function drop(pieces, label) {
    if (!window.confirm(`Retirer ${label} ?`)) return;
    setError("");
    setBusy("drop");
    try {
      for (const piece of pieces) await remove(`/pieces-jointes/${piece.id}`);
      onChange();
    } catch (e) {
      setError(e.message);
    }
    setBusy("");
  }

  const decide = (status, label, Icon, cls) => (
    <button type="button" className={cls} disabled={!!busy} onClick={() => act(status, status)}>
      <Icon size={18} aria-hidden="true" />{busy === status ? `${label}…` : label}
    </button>
  );

  return (
    <li className="feature">
      <div className="feature-head">
        <div>
          <strong>{f.title}</strong>
          <p className="meta">Priorité {f.priority}{f.source && ` · ${agentName(f.source)}`}</p>
        </div>
        <span className={`tag ${f.status}`}>{FEATURE_LABELS[f.status] || f.status}</span>
      </div>
      {open ? f.description && <Rich text={f.description} className="more-body" /> : f.description && <p className="clip">{f.description}</p>}
      {f.observations && !open && (
        <p className="note"><MessageSquareText size={16} aria-hidden="true" /><span><span className="note-label">Ton observation : </span>{f.observations}</span></p>
      )}
      {!open && <AttachmentList items={pieces} />}
      {open && (
        <div className="feature-edit">
          <label htmlFor={fieldId}>
            Tes observations pour les agents <span>(facultatif)</span>
          </label>
          <textarea
            id={fieldId}
            name="observations"
            rows={3}
            placeholder="Par exemple : seulement après le banc de fidélité…"
            value={draft}
            onChange={(e) => { setDraft(e.target.value); setSaved(false); }}
          />
          <AttachmentList items={pieces} onRemove={drop} busy={!!busy} />
          <AttachPicker files={files} setFiles={(v) => { setFiles(v); setSaved(false); }} disabled={!!busy} />
          {f.observations_at && <p className="meta">Dernière observation le {fullDate(f.observations_at)}</p>}
          <div className="buttons">
            {f.status !== "acceptee" && decide("acceptee", f.status === "proposee" ? "Accepter" : "Accepter finalement", Check, "primary")}
            {f.status !== "refusee" && decide("refusee", f.status === "proposee" ? "Refuser" : "Refuser finalement", X, "danger")}
            {f.status !== "proposee" && (
              <button type="button" disabled={!!busy || !changed} onClick={() => act("note")}>
                {busy === "note" ? "Enregistrement…" : "Enregistrer l'observation"}
              </button>
            )}
          </div>
          <p className="meta" role="status">{saved && "Observation enregistrée : les agents la liront."}</p>
          {error && <Alert>{error}</Alert>}
        </div>
      )}
      <button type="button" className="link" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "Réduire" : f.status === "proposee" ? "Lire, commenter et trier" : f.observations || pieces.length ? "Lire et modifier ton observation" : "Lire et ajouter une observation"}
      </button>
    </li>
  );
}

const TAB_KEYS = ["jalons", "fonctionnalites", "bugs", "missions", "livrables", "decisions"];

// Onglet ouvert par défaut : ce qui attend l'humain d'abord.
function firstTab(data, status) {
  if (data.milestones.some((m) => m.status === "en_attente")) return "jalons";
  if (["relance", "echec"].includes(status?.code)) return "missions";
  if (data.features.some((f) => f.status === "proposee")) return "fonctionnalites";
  return "jalons";
}

export default function ProjectView({ slug, tab: routeTab, work, status, runner, refreshKey, onChange }) {
  const [data, setData] = useState(null);
  const [tab, setTab] = useState(TAB_KEYS.includes(routeTab) ? routeTab : null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    api(`/projects/${slug}`)
      .then((d) => {
        if (!alive) return;
        setData(d);
        setError("");
      })
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [slug, refreshKey]);

  const back = <a className="back" href="#/projets"><ArrowLeft size={18} aria-hidden="true" />Projets</a>;
  if (!data) return <>{back}{error ? <Alert onRetry={onChange}>{error}</Alert> : <Skeleton />}</>;
  const { project, milestones, features, bugs, deliverables, decisions } = data;

  // L'onglet vit dans l'adresse sans créer d'étape d'historique : « retour » ramène aux projets.
  function openTab(key) {
    setTab(key);
    window.history.replaceState(null, "", `#/projet/${slug}/${key}`);
  }

  const pending = milestones.filter((m) => m.status === "en_attente").length;
  const proposed = features.filter((f) => f.status === "proposee").length;
  const openBugs = bugs.filter((b) => b.status === "ouvert" || b.status === "en_cours").length;
  const tabs = [
    {
      key: "jalons",
      label: "Jalons",
      badge: pending,
      count: milestones.length,
      content: (
        <Section title="Jalons" count={milestones.length} empty="Aucun jalon demandé pour l'instant.">
          {[...milestones].sort((a, b) => (b.status === "en_attente") - (a.status === "en_attente")).map((m) => <Milestone key={m.id} item={m} onDecided={onChange} />)}
        </Section>
      ),
    },
    {
      key: "fonctionnalites",
      label: "Fonctionnalités",
      badge: proposed,
      count: features.length,
      content: (
        <Section title="Fonctionnalités" count={features.length} empty="Aucune fonctionnalité proposée.">
          <ul className="rows features">
            {[...features]
              .sort((a, b) => (b.status === "proposee") - (a.status === "proposee"))
              .map((f) => <FeatureRow key={f.id} feature={f} onChange={onChange} />)}
          </ul>
        </Section>
      ),
    },
    {
      key: "bugs",
      label: "Bugs",
      count: openBugs,
      content: (
        <Section title="Bugs" count={bugs.length} empty="Aucun bug signalé.">
          <ul className="rows">
            {[...bugs].sort((a, b) => ["ouvert", "en_cours"].includes(b.status) - ["ouvert", "en_cours"].includes(a.status)).map((b) => (
              <li key={b.id}>
                <div>
                  <strong>{b.title}</strong>
                  <MoreText text={b.description} />
                  <p className="meta">Gravité {b.severity}{b.source && ` · ${agentName(b.source)}`}</p>
                </div>
                <span className={`tag ${b.status}`}>{BUG_LABELS[b.status] || b.status}</span>
              </li>
            ))}
          </ul>
        </Section>
      ),
    },
    {
      key: "missions",
      label: "Missions",
      badge: ["relance", "echec"].includes(status?.code) ? 1 : 0,
      content: <Missions slug={slug} project={project} runner={runner} refreshKey={refreshKey} onChange={onChange} />,
    },
    {
      key: "livrables",
      label: "Livrables",
      count: deliverables.length,
      content: (
        <Section title="Livrables" count={deliverables.length} empty="Aucun livrable déposé.">
          <ul className="rows">
            {deliverables.map((d) => (
              <li key={d.id}>
                <div>
                  <strong>{d.title}</strong>
                  <MoreText text={d.summary} />
                  <p className="meta">{agentName(d.agent)}{d.path && <> · <code>{d.path}</code></>}</p>
                </div>
                <Ago iso={d.created_at} />
              </li>
            ))}
          </ul>
        </Section>
      ),
    },
    {
      key: "decisions",
      label: "Décisions",
      count: decisions.length,
      content: (
        <Section title="Décisions" count={decisions.length} empty="Aucune décision enregistrée.">
          <ul className="rows">
            {decisions.map((d) => (
              <li key={d.id}>
                <div>
                  <strong>{d.title}</strong>
                  <MoreText text={d.rationale} />
                  {d.author && <p className="meta">{agentName(d.author)}</p>}
                </div>
                <Ago iso={d.created_at} />
              </li>
            ))}
          </ul>
        </Section>
      ),
    },
  ];

  return (
    <>
      {back}
      <header className="page-head">
        <h1>{project.name}</h1>
        {project.description && <p className="lead">{project.description}</p>}
        {status ? <ProjectStatus status={status} detail /> : <WorkState work={work} idle />}
        <PhaseTrack phase={project.phase} track={project.track} />
        <TrackSwitch project={project} onChange={onChange} />
      </header>
      {error && <Alert onRetry={onChange}>{error}</Alert>}

      <Requests items={(data.demandes || []).filter((d) => d.status === "ouverte")} onDone={onChange} />

      <SwipeTabs label="Contenu du projet" tabs={tabs} active={tab || firstTab(data, status)} onChange={openTab} />
    </>
  );
}
