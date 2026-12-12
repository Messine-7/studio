import { useCallback, useEffect, useState } from "react";
import { Activity, CircleCheck, Inbox, LayoutGrid, MessageCircle, Plus, Server, Settings, TowerControl } from "lucide-react";
import Chat from "./Chat.jsx";
import { Alert, Milestone, Projects, Runs, Section, Sessions, Skeleton } from "./components.jsx";
import ProjectView from "./ProjectView.jsx";
import { RequestsByProject } from "./Requests.jsx";
import { MissionRow, RunnerState } from "./Missions.jsx";
import { api, getToken, saveToken } from "./lib.js";

const PAGES = [
  ["", "À valider", Inbox],
  ["projets", "Projets", LayoutGrid],
  ["activite", "Activité", Activity],
  ["reglages", "Réglages", Settings],
];

// La page vit dans l'adresse (#/projet/slug) : le geste « retour » de l'iPhone fonctionne.
function useRoute() {
  const read = () => {
    const [page = "", slug = "", tab = ""] = window.location.hash.replace(/^#\/?/, "").split("/");
    return { page, slug, tab };
  };
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => {
      setRoute(read());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

function Head({ children, action }) {
  return <header className="page-head"><h1>{children}</h1>{action}</header>;
}

function SettingsView() {
  const [value, setValue] = useState(getToken());
  const [saved, setSaved] = useState(false);
  return (
    <>
      <Head>Réglages</Head>
      <form
        className="settings"
        onSubmit={(e) => {
          e.preventDefault();
          saveToken(value.trim());
          setSaved(true);
        }}
      >
        <label htmlFor="token">Jeton admin</label>
        <p className="quiet">Il te permet de valider les jalons depuis cet appareil. C'est la valeur de <code>TOWER_ADMIN_TOKEN</code> dans <code>control-tower/.env</code>, sur le PC fixe.</p>
        <input id="token" type="password" autoComplete="off" value={value} onChange={(e) => { setValue(e.target.value); setSaved(false); }} />
        <button className="primary" type="submit">Enregistrer le jeton</button>
        <p className="quiet" role="status">{saved && "Jeton enregistré sur cet appareil."}</p>
      </form>
    </>
  );
}

export default function App() {
  const { page, slug, tab } = useRoute();
  const [data, setData] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [error, setError] = useState("");
  const [chat, setChat] = useState(null); // fil ouvert : slug du projet, "" pour un nouveau, null si fermé
  const refresh = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    let alive = true;
    Promise.all([
      api("/projects"),
      api("/milestones?status=en_attente"),
      api("/agent-runs?limit=50"),
      api("/work"),
      api("/missions?limit=20"),
      api("/runner"),
      api("/requests?status=ouverte"),
    ])
      .then(([projects, pending, runs, sessions, missions, runner, requests]) => {
        if (!alive) return;
        setData({ projects, pending, runs, sessions, missions, runner, requests });
        setError("");
      })
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [refreshKey]);

  // Quitter un projet ferme sa conversation.
  useEffect(() => {
    setChat((open) => (open && (page !== "projet" || slug !== open) ? null : open));
  }, [page, slug]);

  // Rafraîchit toutes les 10 s (5 s quand Claude travaille), et dès que l'écran de l'iPhone se rallume.
  const busy = (data?.projects || []).some((p) => ["mission", "actif", "file"].includes(p.status?.code));
  useEffect(() => {
    const onVisible = () => document.visibilityState === "visible" && refresh();
    const timer = setInterval(onVisible, busy ? 5000 : 10000);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [refresh, busy]);

  const { projects = [], pending = [], runs = [], sessions = [], missions = [], runner = null, requests = [] } = data || {};
  const waiting = pending.length + requests.length;
  // Le slug d'un jalon vient de l'API ; on l'affiche sous le nom du projet.
  const nameOf = (s) => projects.find((p) => p.slug === s)?.name || s;
  const active = page === "projet" ? "projets" : page;

  const newProject = (
    <button className="primary" onClick={() => setChat("")}><Plus size={18} aria-hidden="true" />Nouveau projet</button>
  );

  let view;
  if (page === "reglages") view = <SettingsView />;
  else if (page === "projet") view = (
    <ProjectView
      key={slug}
      slug={slug}
      tab={tab}
      work={projects.find((p) => p.slug === slug)?.work}
      status={projects.find((p) => p.slug === slug)?.status}
      runner={runner}
      refreshKey={refreshKey}
      onChange={refresh}
    />
  );
  else if (!data) view = error ? null : <Skeleton />;
  else if (page === "projets") view = <><Head action={newProject}>Projets</Head><Projects projects={projects} /></>;
  else if (page === "activite") view = (
    <>
      <Head>Activité des agents</Head>
      <RunnerState runner={runner} />
      <Section title="Missions" count={missions.length} empty="Aucune mission lancée pour l'instant.">
        <ul className="rows missions">
          {missions.map((m) => <MissionRow key={m.id} mission={m} projectName={nameOf(m.project_slug)} />)}
        </ul>
      </Section>
      <Section title="Sessions Claude Code ouvertes" count={sessions.length} empty="Aucune session Claude Code ouverte."><Sessions sessions={sessions} projects={projects} /></Section>
      <Section title="Missions terminées"><Runs runs={runs} /></Section>
    </>
  );
  else
    view = (
      <>
        <Head>À valider</Head>
        {runner && !runner.online && (
          <div className="notice" role="status">
            <Server size={20} aria-hidden="true" />
            <p>
              <strong>L'exécutant du PC fixe est arrêté.</strong> Après tes décisions, Claude ne reprend pas le travail tant qu'il n'est pas lancé : double-clic sur <code>runner\start-runner.cmd</code> dans le dossier du studio.
            </p>
          </div>
        )}
        {pending.map((m) => <Milestone key={m.id} item={m} projectName={nameOf(m.project_slug)} onDecided={refresh} />)}
        <RequestsByProject items={requests} nameOf={nameOf} onDone={refresh} />
        {!waiting && (
          <div className="clear">
            <CircleCheck size={28} aria-hidden="true" />
            <div>
              <p><strong>Rien ne t'attend</strong></p>
              <p>Les agents te sollicitent ici au prochain jalon, ou quand ils ont besoin d'une action ou d'une réponse.</p>
            </div>
          </div>
        )}
        <Section title="Projets" action={newProject}><Projects projects={projects} /></Section>
        <Section title="Dernières missions"><Runs runs={runs.slice(0, 5)} /></Section>
      </>
    );

  return (
    <div className="layout">
      <a className="skip" href="#contenu" onClick={(e) => { e.preventDefault(); document.getElementById("contenu")?.focus(); }}>Aller au contenu</a>
      <nav className="rail" aria-label="Navigation principale">
        <a className="brand" href="#/"><TowerControl size={28} strokeWidth={1.75} aria-hidden="true" /><span>LOUK<small>Tour de contrôle</small></span></a>
        {PAGES.map(([key, label, Icon]) => (
          <a key={key} className="nav" href={`#/${key}`} aria-current={active === key ? "page" : undefined}>
            <span className="nav-icon">
              <Icon size={22} strokeWidth={1.75} aria-hidden="true" />
              {key === "" && waiting > 0 && <span className="badge" aria-label={`${waiting} en attente`}>{waiting}</span>}
            </span>
            {label}
          </a>
        ))}
      </nav>
      <main id="contenu" tabIndex={-1}>
        {error && page !== "projet" && page !== "reglages" && <Alert onRetry={refresh}>{error}</Alert>}
        {view}
      </main>
      {page === "projet" && chat === null && (
        <button className="primary chat-open" onClick={() => setChat(slug)}><MessageCircle size={20} aria-hidden="true" />Parler à Claude</button>
      )}
      {chat !== null && (
        <Chat
          key={chat}
          slug={chat}
          name={nameOf(chat)}
          onClose={() => setChat(null)}
          onCreated={(project) => {
            refresh();
            setChat(project.slug);
            window.location.hash = `#/projet/${project.slug}`;
          }}
        />
      )}
    </div>
  );
}
