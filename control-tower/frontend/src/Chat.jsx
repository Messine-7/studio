// Fenêtre de chat avec Claude : sur un projet (slug), ou pour en préparer un nouveau (slug vide).
import { useEffect, useRef, useState } from "react";
import { ArrowUp, ClipboardPaste, Eraser, Film, ImagePlus, Square, X } from "lucide-react";
import { Alert, Rich } from "./components.jsx";
import { api, canReadClipboard, clipboardImages, MISSION_STATUS, pastedFiles, post, seconds, shrink, streamChat, videoFrames } from "./lib.js";

const PHONE = window.matchMedia("(max-width: 760px)");
const MAX_IMAGES = 4;
const MAX_VIDEOS = 2;
const imageSrc = (image) => `data:${image.media_type};base64,${image.data}`;
const isMedia = (f) => f.type.startsWith("image/") || f.type.startsWith("video/");

// Photos et vidéos d'un message : les images extraites d'une même vidéo sont regroupées.
function groups(images = []) {
  const out = [];
  for (const image of images) {
    const last = out[out.length - 1];
    if (image.video && last?.video === image.video) last.frames.push(image);
    else out.push(image.video ? { video: image.video, duree: image.duree, frames: [image] } : { photo: image });
  }
  return out;
}
const countPhotos = (images) => images.filter((x) => !x.video).length;
const countVideos = (images) => new Set(images.filter((x) => x.video).map((x) => x.video)).size;

// Bulle de l'humain : ses images et vidéos, puis son texte.
function Mine({ text, images }) {
  return (
    <div className="mine">
      {images?.length > 0 && (
        <div className="mine-images">
          {groups(images).map((g, i) => g.photo ? <img key={i} src={imageSrc(g.photo)} alt={`Image jointe ${i + 1}`} /> : (
            <figure key={i} className="mine-video">
              <div>{g.frames.map((f, j) => <img key={j} src={imageSrc(f)} alt={`${g.video}, à ${seconds(f.t)}`} />)}</div>
              <figcaption><Film size={14} aria-hidden="true" />{g.video} · {seconds(g.duree)} · {g.frames.length} images</figcaption>
            </figure>
          ))}
        </div>
      )}
      {text && <p>{text}</p>}
    </div>
  );
}

// Réponse de Claude, rendue en Markdown.
function Answer({ text }) {
  return <Rich text={text} className="answer" />;
}

const isActive = (mission) => mission?.status === "en_file" || mission?.status === "en_cours";

// Travail lancé par une réponse : son état en direct, puis son compte rendu.
function Work({ mission, onStop }) {
  const active = isActive(mission);
  return (
    <div className="chat-work" role="group" aria-label={`Mission n° ${mission.id}`}>
      <div className="chat-work-head">
        <strong>Mission n° {mission.id}</strong>
        <span className={`tag ${mission.status}`}>{active && mission.cancel_requested ? "Arrêt demandé" : MISSION_STATUS[mission.status] || mission.status}</span>
      </div>
      {active && <p className="clip">{mission.activity || "En attente de l'exécutant du PC fixe…"}</p>}
      {!active && mission.result && <Rich text={mission.result} />}
      {active && !mission.cancel_requested && (
        <button className="danger" onClick={() => onStop(mission.id)}><Square size={16} aria-hidden="true" />Arrêter</button>
      )}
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
  const sending = useRef(false);
  const [thread, setThread] = useState(null); // { configured, busy, messages }
  const [live, setLive] = useState(null); // réponse en cours : { question, text }
  const [draft, setDraft] = useState("");
  const [pics, setPics] = useState([]); // images (et images extraites des vidéos) du message en cours d'écriture
  const [reading, setReading] = useState(false); // vidéo en cours de découpage
  const [error, setError] = useState("");
  const picker = useRef(null);

  async function attach(files) {
    const all = [...files];
    const photos = all.filter((f) => f.type.startsWith("image/"));
    const videos = all.filter((f) => f.type.startsWith("video/"));
    if (!photos.length && !videos.length) return;
    const photoRoom = MAX_IMAGES - countPhotos(pics);
    const videoRoom = MAX_VIDEOS - countVideos(pics);
    const notes = [];
    if (photos.length > photoRoom) notes.push(`${MAX_IMAGES} images au plus par message : les suivantes sont ignorées.`);
    if (videos.length > videoRoom) notes.push(`${MAX_VIDEOS} vidéos au plus par message : les suivantes sont ignorées.`);
    setError(notes.join(" "));
    setReading(true);
    try {
      const added = await Promise.all(photos.slice(0, Math.max(photoRoom, 0)).map((file) => shrink(file)));
      for (const file of videos.slice(0, Math.max(videoRoom, 0))) {
        try {
          const frames = await videoFrames(file);
          // Deux vidéos du même nom resteraient confondues : la seconde reçoit un numéro.
          const taken = new Set([...pics, ...added].map((x) => x.video));
          let name = frames[0].video;
          for (let n = 2; taken.has(name); n++) name = `${frames[0].video} (${n})`;
          added.push(...frames.map((f) => ({ ...f, video: name })));
        } catch (e) {
          notes.push(e.message);
        }
      }
      if (alive.current) {
        setPics((p) => [...p, ...added]);
        setError(notes.join(" "));
      }
    } catch (e) {
      if (alive.current) setError(e.message);
    }
    if (alive.current) setReading(false);
  }

  async function paste() {
    setError("");
    try {
      await attach(await clipboardImages());
    } catch (e) {
      if (alive.current) setError(e.message);
    }
  }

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

  // Mission lancée depuis le fil : on suit son avancement jusqu'au compte rendu.
  const working = !live && !waiting && !!thread?.messages.some((m) => isActive(m.mission));
  useEffect(() => {
    if (!working) return;
    const timer = setInterval(async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const data = await api(`/chat?project=${encodeURIComponent(slug)}`);
        if (alive.current && !sending.current) setThread(data);
      } catch {
        /* la tour ne répond pas : on réessaie au prochain passage */
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [working]);

  async function stop(id) {
    if (!window.confirm("Arrêter ce travail ?")) return;
    try {
      await post(`/missions/${id}/cancel`, {});
      await load();
    } catch (e) {
      setError(e.message);
    }
  }

  const follow = useRef(true);
  useEffect(() => {
    if (follow.current && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [thread, live, error]);

  const messages = thread?.messages || [];
  const busy = !!live || waiting;

  async function send() {
    const question = draft.trim();
    const images = pics;
    if ((!question && !images.length) || busy || reading || !thread?.configured) return;
    follow.current = true;
    sending.current = true;
    setDraft("");
    setPics([]);
    setError("");
    setLive({ question, images, text: "" });
    try {
      let finished = false;
      await streamChat(slug, question, images, (event) => {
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
        setPics((p) => (p.length ? p : images));
        setError(e.message);
      }
    }
    sending.current = false;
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
    ? "Pose une question ou demande une modification : Claude la réalise directement dans le projet, sur le PC fixe, et son compte rendu arrive ici."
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
            <p>Claude répond avec ton abonnement, par l'exécutant du PC fixe : ajoute <code>TOWER_RUNNER_TOKEN</code> dans <code>control-tower/.env</code>, relance la tour, puis lance <code>runner\start-runner.cmd</code>.</p>
          </div>
        )}
        {thread?.configured && !messages.length && !live && <p className="quiet">{intro}</p>}
        {messages.map((m) => (m.role === "user" ? <Mine key={m.id} text={m.content} images={m.images} /> : (
          <div key={m.id} className="chat-reply">
            <Answer text={m.content} />
            {m.mission && <Work mission={m.mission} onStop={stop} />}
          </div>
        )))}
        {!slug && !busy && last?.proposal && <Proposal key={last.id} proposal={last.proposal} onCreated={onCreated} />}
        {live && <Mine text={live.question} images={live.images} />}
        {live?.text && <Answer text={live.text} />}
        {busy && !live?.text && <p className="quiet thinking" role="status">Claude réfléchit…</p>}
        {error && <Alert onRetry={thread ? undefined : load}>{error}</Alert>}
      </div>

      <form className="chat-form" onSubmit={(e) => { e.preventDefault(); send(); }}>
        {(pics.length > 0 || reading) && (
          <ul className="chat-pics" aria-label="Images et vidéos jointes">
            {groups(pics).map((g, i) => (
              <li key={g.video || i} className={g.video ? "is-video" : undefined}>
                <img src={imageSrc(g.photo || g.frames[0])} alt={g.video ? `Vidéo ${g.video}` : `Image jointe ${i + 1}`} />
                {g.video && <span className="chat-pic-badge"><Film size={12} aria-hidden="true" />{seconds(g.duree)}</span>}
                <button
                  type="button"
                  className="icon"
                  onClick={() => setPics((p) => (g.video ? p.filter((x) => x.video !== g.video) : p.filter((x) => x !== g.photo)))}
                  aria-label={g.video ? `Retirer la vidéo ${g.video}` : `Retirer l'image ${i + 1}`}
                  title="Retirer"
                ><X size={16} aria-hidden="true" /></button>
              </li>
            ))}
            {reading && <li className="chat-pic-reading" role="status">Préparation…</li>}
          </ul>
        )}
        <input
          ref={picker}
          type="file"
          accept="image/*,video/*"
          multiple
          hidden
          onChange={(e) => { attach(e.target.files); e.target.value = ""; }}
        />
        <button
          type="button"
          className="icon attach"
          onClick={() => picker.current?.click()}
          disabled={busy || reading || (countPhotos(pics) >= MAX_IMAGES && countVideos(pics) >= MAX_VIDEOS) || !thread?.configured}
          aria-label="Joindre une image ou une vidéo"
          title="Joindre une image ou une vidéo (ou Ctrl+V dans le message)"
        >
          <ImagePlus size={20} aria-hidden="true" />
        </button>
        {PHONE.matches && canReadClipboard && (
          <button
            type="button"
            className="icon attach"
            onClick={paste}
            disabled={busy || reading || countPhotos(pics) >= MAX_IMAGES || !thread?.configured}
            aria-label="Coller une image"
            title="Coller une image"
          >
            <ClipboardPaste size={20} aria-hidden="true" />
          </button>
        )}
        <textarea
          ref={field}
          rows={1}
          maxLength={20000}
          aria-label="Message pour Claude"
          placeholder={slug ? "Ta question ou ta demande" : "Ton idée de projet"}
          value={draft}
          disabled={!!thread && !thread.configured}
          onChange={(e) => setDraft(e.target.value)}
          onPaste={(e) => {
            // Capture d'écran ou vidéo collée (ordinateur) : jointe au message.
            const files = pastedFiles(e).filter(isMedia);
            if (files.length) { e.preventDefault(); attach(files); }
          }}
          onKeyDown={(e) => {
            // Sur ordinateur, Entrée envoie ; sur iPhone, elle va à la ligne.
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && !PHONE.matches) {
              e.preventDefault();
              send();
            }
          }}
        />
        <button className="primary icon" type="submit" disabled={(!draft.trim() && !pics.length) || busy || reading || !thread?.configured} aria-label="Envoyer" title="Envoyer"><ArrowUp size={20} aria-hidden="true" /></button>
      </form>
    </dialog>
  );
}
