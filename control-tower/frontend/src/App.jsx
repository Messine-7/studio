import { useCallback, useEffect, useState } from "react";

const KIND_LABELS = {
  go_no_go: "Go / no-go",
  stack: "Stack",
  mise_en_prod: "Mise en prod",
  contenus: "Contenus",
  budget_pub: "Budget pub",
  autre: "Autre",
};
const PHASE_LABELS = {
  idee: "Idée",
  strategie: "Stratégie",
  plan: "Plan",
  usine: "Usine",
  croissance: "Croissance",
  exploitation: "Exploitation",
  abandonne: "Abandonné",
};

function getToken() {
  try {
    return localStorage.getItem("louk-tower-token") || "";
  } catch {
    return "";
  }
}

function saveToken(value) {
  try {
    localStorage.setItem("louk-tower-token", value);
  } catch {
    /* stockage indisponible : le jeton reste en mémoire */
  }
}

async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", "X-Tower-Token": getToken(), ...(options.headers || {}) },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Erreur ${res.status}`);
  }
  return res.json();
}

function date(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" });
}

function Milestone({ item, onDecided }) {
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const pending = item.status === "en_attente";

  async function decide(status) {
    setError("");
    try {
      await api(`/milestones/${item.id}/decision`, { method: "POST", body: JSON.stringify({ status, comment }) });
      onDecided();
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <article className={`card milestone ${item.status}`}>
      <header>
        <span className="tag accent">{KIND_LABELS[item.kind] || item.kind}</span>
        <span className="tag">{item.project_slug}</span>
        <span className="muted">{date(item.requested_at)} · {item.requested_by}</span>
      </header>
      <h3>{item.title}</h3>
      <p className="summary">{item.summary}</p>
      {item.deliverables?.length > 0 && (
        <ul className="files">
          {item.deliverables.map((d) => (
            <li key={d}>
              <code>{d}</code>
            </li>
          ))}
        </ul>
      )}
      {pending ? (
        <div className="decide">
          <textarea
            placeholder="Commentaire pour les agents (facultatif)"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <div className="buttons">
            <button className="primary" onClick={() => decide("valide")}>Valider</button>
            <button onClick={() => decide("refuse")}>Refuser</button>
          </div>
          {error && <p className="error">{error}</p>}
        </div>
      ) : (
        <p className="verdict">
          {item.status === "valide" ? "Validé" : "Refusé"} le {date(item.decided_at)}
          {item.decision_comment && ` — ${item.decision_comment}`}
        </p>
      )}
    </article>
  );
}

function Table({ rows, columns, empty }) {
  if (!rows.length) return <p className="muted">{empty}</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>{columns.map((c) => <th key={c.key}>{c.label}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>{columns.map((c) => <td key={c.key}>{c.render ? c.render(r) : r[c.key]}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ProjectView({ slug, refreshKey, onChange }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api(`/projects/${slug}`).then(setData).catch((e) => setError(e.message));
  }, [slug, refreshKey]);

  async function setFeature(id, status) {
    try {
      await api(`/features/${id}/status`, { method: "POST", body: JSON.stringify({ status }) });
      onChange();
    } catch (e) {
      setError(e.message);
    }
  }

  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="muted">Chargement…</p>;
  const { project, milestones, features, bugs, deliverables, decisions } = data;

  return (
    <section>
      <div className="project-head">
        <h2>{project.name}</h2>
        <span className="tag accent">{PHASE_LABELS[project.phase] || project.phase}</span>
      </div>
      {project.description && <p className="muted">{project.description}</p>}

      <h3 className="section">Jalons</h3>
      {milestones.length ? (
        milestones.map((m) => <Milestone key={m.id} item={{ ...m, project_slug: slug }} onDecided={onChange} />)
      ) : (
        <p className="muted">Aucun jalon pour l'instant.</p>
      )}

      <h3 className="section">Features proposées</h3>
      <Table
        rows={features}
        empty="Aucune feature."
        columns={[
          { key: "title", label: "Feature" },
          { key: "priority", label: "Priorité" },
          { key: "source", label: "Source" },
          {
            key: "status",
            label: "Statut",
            render: (f) =>
              f.status === "proposee" ? (
                <span className="inline-buttons">
                  <button className="small primary" onClick={() => setFeature(f.id, "acceptee")}>Accepter</button>
                  <button className="small" onClick={() => setFeature(f.id, "refusee")}>Refuser</button>
                </span>
              ) : (
                f.status
              ),
          },
        ]}
      />

      <h3 className="section">Bugs</h3>
      <Table
        rows={bugs}
        empty="Aucun bug signalé."
        columns={[
          { key: "title", label: "Bug" },
          { key: "severity", label: "Gravité" },
          { key: "status", label: "Statut" },
          { key: "source", label: "Source" },
        ]}
      />

      <h3 className="section">Livrables</h3>
      <Table
        rows={deliverables}
        empty="Aucun livrable."
        columns={[
          { key: "title", label: "Livrable" },
          { key: "agent", label: "Agent" },
          { key: "path", label: "Fichier", render: (d) => <code>{d.path}</code> },
          { key: "created_at", label: "Date", render: (d) => date(d.created_at) },
        ]}
      />

      <h3 className="section">Décisions</h3>
      <Table
        rows={decisions}
        empty="Aucune décision."
        columns={[
          { key: "title", label: "Décision" },
          { key: "author", label: "Auteur" },
          { key: "created_at", label: "Date", render: (d) => date(d.created_at) },
        ]}
      />
    </section>
  );
}

export default function App() {
  const [projects, setProjects] = useState([]);
  const [pending, setPending] = useState([]);
  const [runs, setRuns] = useState([]);
  const [selected, setSelected] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [token, setToken] = useState(getToken());
  const [error, setError] = useState("");

  const refresh = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    Promise.all([api("/projects"), api("/milestones?status=en_attente"), api("/agent-runs?limit=15")])
      .then(([p, m, r]) => {
        setProjects(p);
        setPending(m);
        setRuns(r);
        setError("");
      })
      .catch((e) => setError(e.message));
  }, [refreshKey]);

  useEffect(() => {
    const timer = setInterval(refresh, 30000);
    return () => clearInterval(timer);
  }, [refresh]);

  return (
    <div className="layout">
      <aside>
        <div className="brand">
          LOUK<span>Tour de contrôle</span>
        </div>
        <button className={`nav ${selected === null ? "active" : ""}`} onClick={() => setSelected(null)}>
          À valider {pending.length > 0 && <span className="badge">{pending.length}</span>}
        </button>
        <p className="nav-title">Projets</p>
        {projects.map((p) => (
          <button
            key={p.slug}
            className={`nav ${selected === p.slug ? "active" : ""}`}
            onClick={() => setSelected(p.slug)}
          >
            {p.name}
            {p.pending_validations > 0 && <span className="badge">{p.pending_validations}</span>}
          </button>
        ))}
        {!projects.length && <p className="muted small-text">Les agents créent les projets.</p>}
        <label className="token">
          Jeton admin
          <input
            type="password"
            value={token}
            onChange={(e) => {
              setToken(e.target.value);
              saveToken(e.target.value);
            }}
            placeholder="TOWER_ADMIN_TOKEN"
          />
        </label>
      </aside>

      <main>
        {error && <p className="error">{error}</p>}
        {selected === null ? (
          <section>
            <h2>À valider</h2>
            {pending.length ? (
              pending.map((m) => <Milestone key={m.id} item={m} onDecided={refresh} />)
            ) : (
              <p className="muted">Rien à valider : les agents travaillent.</p>
            )}
            <h3 className="section">Activité récente des agents</h3>
            <Table
              rows={runs}
              empty="Aucune activité enregistrée."
              columns={[
                { key: "agent_type", label: "Agent" },
                { key: "summary", label: "Dernier message", render: (r) => <span className="clip">{r.summary}</span> },
                { key: "created_at", label: "Date", render: (r) => date(r.created_at) },
              ]}
            />
          </section>
        ) : (
          <ProjectView slug={selected} refreshKey={refreshKey} onChange={refresh} />
        )}
      </main>
    </div>
  );
}
