// Missions d'un projet : les lancer, suivre ce que Claude fait, les arrêter.
import { useEffect, useState } from "react";
import { Play, Server, Square } from "lucide-react";
import { Ago, Alert, Section } from "./components.jsx";
import { api, MISSION_KINDS, MISSION_STATUS, post, since } from "./lib.js";

export function RunnerState({ runner }) {
  if (!runner) return null;
  if (runner.online)
    return <p className="runner"><Server size={16} aria-hidden="true" />Exécutant en ligne{runner.host && ` sur ${runner.host}`}</p>;
  return (
    <p className="runner off">
      <Server size={16} aria-hidden="true" />
      <span>Exécutant arrêté{runner.last_seen && <> (vu <Ago iso={runner.last_seen} />)</>} : les missions attendront qu'il soit relancé sur le PC fixe.</span>
    </p>
  );
}

export function MissionRow({ mission, projectName, onCancel, busy }) {
  const active = mission.status === "en_file" || mission.status === "en_cours";
  return (
    <li>
      <div>
        <strong>{mission.label}</strong>
        {projectName && <p className="meta"><a href={`#/projet/${mission.project_slug}`}>{projectName}</a></p>}
        <p className="meta">
          {mission.reason || (mission.created_by === "auto" ? "Lancée automatiquement" : "Lancée par toi")}
          {" · "}
          <Ago iso={mission.created_at} />
          {mission.status === "en_cours" && mission.started_at && ` · depuis ${since(mission.started_at)}`}
        </p>
        {active && mission.activity && <p className="clip">{mission.activity}</p>}
        {mission.instructions && (
          <details>
            <summary>Consigne</summary>
            <pre>{mission.instructions}</pre>
          </details>
        )}
        {!active && mission.result && (
          <details open={mission.status === "echec"}>
            <summary>Compte rendu</summary>
            <pre>{mission.result}</pre>
          </details>
        )}
      </div>
      <div className="buttons">
        <span className={`tag ${mission.status}`}>
          {mission.status === "en_cours" && mission.cancel_requested ? "Arrêt demandé" : MISSION_STATUS[mission.status] || mission.status}
        </span>
        {active && onCancel && !mission.cancel_requested && (
          <button className="danger" disabled={busy} onClick={() => onCancel(mission.id)}>
            <Square size={16} aria-hidden="true" />Arrêter
          </button>
        )}
      </div>
    </li>
  );
}

function Location({ slug, onChange }) {
  const [path, setPath] = useState("");
  const [error, setError] = useState("");
  async function save(e) {
    e.preventDefault();
    setError("");
    try {
      await post(`/projects/${slug}/location`, { local_path: path.trim() });
      onChange();
    } catch (err) {
      setError(err.message);
    }
  }
  return (
    <form className="location" onSubmit={save}>
      <label htmlFor="local-path"><strong>Dossier du projet sur le PC fixe</strong></label>
      <p className="quiet">L'exécutant y lance Claude Code. Chemin Windows, par exemple <code>D:\DATA\2025-11-24_archivizai\archivizai</code>.</p>
      <input id="local-path" value={path} onChange={(e) => setPath(e.target.value)} autoComplete="off" />
      <div className="buttons"><button className="primary" type="submit" disabled={path.trim().length < 3}>Enregistrer le dossier</button></div>
      {error && <Alert>{error}</Alert>}
    </form>
  );
}

export default function Missions({ slug, project, runner, refreshKey, onChange }) {
  const [missions, setMissions] = useState([]);
  const [kind, setKind] = useState("reprendre");
  const [instructions, setInstructions] = useState("");
  const [code, setCode] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    api(`/missions?project=${encodeURIComponent(slug)}&limit=10`)
      .then((list) => alive && setMissions(list))
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [slug, refreshKey]);

  const active = missions.find((m) => m.status === "en_file" || m.status === "en_cours");

  async function launch(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await post(`/projects/${slug}/missions`, { kind, instructions, ...(kind === "libre" && !code ? { profile: "docs" } : {}) });
      setInstructions("");
      onChange();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  async function cancel(id) {
    setError("");
    setBusy(true);
    try {
      await post(`/missions/${id}/cancel`, {});
      onChange();
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <Section title="Missions" action={<RunnerState runner={runner} />}>
      {!project.local_path ? (
        <Location slug={slug} onChange={onChange} />
      ) : (
        !active && (
          <form className="mission-form" onSubmit={launch}>
            <label>
              Confier à Claude
              <select value={kind} onChange={(e) => setKind(e.target.value)}>
                {MISSION_KINDS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            <label>
              {kind === "libre" ? "Ce que Claude doit faire" : "Consigne pour Claude"} <span>{kind === "libre" ? "(obligatoire)" : "(facultatif)"}</span>
              <textarea rows={3} value={instructions} onChange={(e) => setInstructions(e.target.value)} />
            </label>
            {kind === "libre" && (
              <label className="check">
                <input type="checkbox" checked={code} onChange={(e) => setCode(e.target.checked)} />
                <span>Peut modifier le code, lancer les tests et Docker, et pousser sa branche (main seulement si tu l'as demandé)</span>
              </label>
            )}
            <div className="buttons">
              <button className="primary" type="submit" disabled={busy || (kind === "libre" && !instructions.trim())}>
                <Play size={18} aria-hidden="true" />Lancer la mission
              </button>
            </div>
          </form>
        )
      )}
      {error && <Alert>{error}</Alert>}
      {missions.length > 0 && (
        <ul className="rows missions">
          {missions.map((m) => <MissionRow key={m.id} mission={m} onCancel={cancel} busy={busy} />)}
        </ul>
      )}
    </Section>
  );
}
