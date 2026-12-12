// Page d'un projet : sa route, ses jalons, puis tout ce que les agents ont déposé.
import { useEffect, useState } from "react";
import { ArrowLeft } from "lucide-react";
import { Ago, Alert, Milestone, PhaseTrack, ProjectStatus, Section, Skeleton, WorkState } from "./components.jsx";
import Missions from "./Missions.jsx";
import { agentName, api, BUG_LABELS, FEATURE_LABELS, post } from "./lib.js";

export default function ProjectView({ slug, work, status, runner, refreshKey, onChange }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(null);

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

  async function setFeature(id, status) {
    setActionError("");
    setBusy(id);
    try {
      await post(`/features/${id}/status`, { status });
      onChange();
    } catch (e) {
      setActionError(e.message);
    }
    setBusy(null);
  }

  const back = <a className="back" href="#/projets"><ArrowLeft size={18} aria-hidden="true" />Projets</a>;
  if (!data) return <>{back}{error ? <Alert onRetry={onChange}>{error}</Alert> : <Skeleton />}</>;
  const { project, milestones, features, bugs, deliverables, decisions } = data;

  return (
    <>
      {back}
      <header className="page-head">
        <h1>{project.name}</h1>
        {project.description && <p className="lead">{project.description}</p>}
        {status ? <ProjectStatus status={status} detail /> : <WorkState work={work} idle />}
        <PhaseTrack phase={project.phase} />
      </header>
      {error && <Alert onRetry={onChange}>{error}</Alert>}

      <Missions slug={slug} project={project} runner={runner} refreshKey={refreshKey} onChange={onChange} />

      <Section title="Jalons" count={milestones.length} empty="Aucun jalon demandé pour l'instant.">
        {[...milestones].sort((a, b) => (b.status === "en_attente") - (a.status === "en_attente")).map((m) => <Milestone key={m.id} item={m} onDecided={onChange} />)}
      </Section>

      <Section title="Fonctionnalités" count={features.length} empty="Aucune fonctionnalité proposée.">
        {actionError && <Alert>{actionError}</Alert>}
        <ul className="rows">
          {features.map((f) => (
            <li key={f.id}>
              <div>
                <strong>{f.title}</strong>
                {f.description && <p className="clip">{f.description}</p>}
                <p className="meta">Priorité {f.priority}{f.source && ` · ${agentName(f.source)}`}</p>
              </div>
              {f.status === "proposee" ? (
                <div className="buttons">
                  <button className="primary" disabled={busy === f.id} onClick={() => setFeature(f.id, "acceptee")}>Accepter</button>
                  <button className="danger" disabled={busy === f.id} onClick={() => setFeature(f.id, "refusee")}>Refuser</button>
                </div>
              ) : (
                <span className={`tag ${f.status}`}>{FEATURE_LABELS[f.status] || f.status}</span>
              )}
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Bugs" count={bugs.length} empty="Aucun bug signalé.">
        <ul className="rows">
          {bugs.map((b) => (
            <li key={b.id}>
              <div>
                <strong>{b.title}</strong>
                <p className="meta">Gravité {b.severity}{b.source && ` · ${agentName(b.source)}`}</p>
              </div>
              <span className={`tag ${b.status}`}>{BUG_LABELS[b.status] || b.status}</span>
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Livrables" count={deliverables.length} empty="Aucun livrable déposé.">
        <ul className="rows">
          {deliverables.map((d) => (
            <li key={d.id}>
              <div>
                <strong>{d.title}</strong>
                {d.summary && <p className="clip">{d.summary}</p>}
                <p className="meta">{agentName(d.agent)}{d.path && <> · <code>{d.path}</code></>}</p>
              </div>
              <Ago iso={d.created_at} />
            </li>
          ))}
        </ul>
      </Section>

      <Section title="Décisions" count={decisions.length} empty="Aucune décision enregistrée.">
        <ul className="rows">
          {decisions.map((d) => (
            <li key={d.id}>
              <div>
                <strong>{d.title}</strong>
                {d.rationale && <p className="clip">{d.rationale}</p>}
                {d.author && <p className="meta">{agentName(d.author)}</p>}
              </div>
              <Ago iso={d.created_at} />
            </li>
          ))}
        </ul>
      </Section>
    </>
  );
}
