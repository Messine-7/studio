import { useCallback, useEffect, useState } from "react";
import { Activity, CircleCheck, Inbox, LayoutGrid, Settings, TowerControl } from "lucide-react";
import { Alert, Milestone, Projects, Runs, Section, Skeleton } from "./components.jsx";
import ProjectView from "./ProjectView.jsx";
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
    const [page = "", slug = ""] = window.location.hash.replace(/^#\/?/, "").split("/");
    return { page, slug };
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

function Head({ children }) {
  return <header className="page-head"><h1>{children}</h1></header>;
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
  const { page, slug } = useRoute();
  const [data, setData] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [error, setError] = useState("");
  const refresh = useCallback(() => setRefreshKey((k) => k + 1), []);

  useEffect(() => {
    let alive = true;
    Promise.all([api("/projects"), api("/milestones?status=en_attente"), api("/agent-runs?limit=50")])
      .then(([projects, pending, runs]) => {
        if (!alive) return;
        setData({ projects, pending, runs });
        setError("");
      })
      .catch((e) => alive && setError(e.message));
    return () => {
      alive = false;
    };
  }, [refreshKey]);

  // Rafraîchit toutes les 30 s, et dès que l'écran de l'iPhone se rallume.
  useEffect(() => {
    const onVisible = () => document.visibilityState === "visible" && refresh();
    const timer = setInterval(onVisible, 30000);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [refresh]);

  const { projects = [], pending = [], runs = [] } = data || {};
  // Le slug d'un jalon vient de l'API ; on l'affiche sous le nom du projet.
  const nameOf = (s) => projects.find((p) => p.slug === s)?.name || s;
  const active = page === "projet" ? "projets" : page;

  let view;
  if (page === "reglages") view = <SettingsView />;
  else if (page === "projet") view = <ProjectView key={slug} slug={slug} refreshKey={refreshKey} onChange={refresh} />;
  else if (!data) view = error ? null : <Skeleton />;
  else if (page === "projets") view = <><Head>Projets</Head><Projects projects={projects} /></>;
  else if (page === "activite") view = <><Head>Activité des agents</Head><Runs runs={runs} /></>;
  else
    view = (
      <>
        <Head>À valider</Head>
        {pending.length ? (
          pending.map((m) => <Milestone key={m.id} item={m} projectName={nameOf(m.project_slug)} onDecided={refresh} />)
        ) : (
          <div className="clear">
            <CircleCheck size={28} aria-hidden="true" />
            <div>
              <p><strong>Aucune décision en attente</strong></p>
              <p>Les agents te sollicitent ici au prochain jalon.</p>
            </div>
          </div>
        )}
        <Section title="Projets"><Projects projects={projects} /></Section>
        <Section title="Dernières missions"><Runs runs={runs.slice(0, 5)} /></Section>
      </>
    );

  return (
    <div className="layout">
      <nav className="rail" aria-label="Navigation principale">
        <a className="brand" href="#/"><TowerControl size={28} strokeWidth={1.75} aria-hidden="true" /><span>LOUK<small>Tour de contrôle</small></span></a>
        {PAGES.map(([key, label, Icon]) => (
          <a key={key} className="nav" href={`#/${key}`} aria-current={active === key ? "page" : undefined}>
            <span className="nav-icon">
              <Icon size={22} strokeWidth={1.75} aria-hidden="true" />
              {key === "" && pending.length > 0 && <span className="badge" aria-label={`${pending.length} en attente`}>{pending.length}</span>}
            </span>
            {label}
          </a>
        ))}
      </nav>
      <main>
        {error && page !== "projet" && page !== "reglages" && <Alert onRetry={refresh}>{error}</Alert>}
        {view}
      </main>
    </div>
  );
}
