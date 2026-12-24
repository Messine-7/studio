// Accès à l'API, libellés et dates.

export const KIND_LABELS = {
  go_no_go: "Go / no-go",
  stack: "Stack",
  mise_en_prod: "Mise en prod",
  contenus: "Contenus",
  budget_pub: "Budget pub",
  autre: "Autre",
};
export const PHASES = [
  ["idee", "Idée"],
  ["strategie", "Stratégie"],
  ["plan", "Plan"],
  ["usine", "Usine"],
  ["croissance", "Croissance"],
  ["exploitation", "Exploitation"],
];
// Parcours : un projet perso saute l'étude de marché et la croissance (même liste côté serveur).
export const TRACKS = [
  ["entreprise", "Entreprise"],
  ["perso", "Perso"],
];
const PERSO = ["idee", "plan", "usine", "exploitation"];
export function trackPhases(track) {
  return track === "perso" ? PHASES.filter(([key]) => PERSO.includes(key)) : PHASES;
}
export const MISSION_KINDS = [
  ["reprendre", "Reprendre après ta décision"],
  ["audit", "Audit stratégique (produit existant)"],
  ["etude", "Étude stratégique (nouvelle idée)"],
  ["plan", "Plan produit"],
  ["libre", "Mission libre"],
];
export const MISSION_STATUS = { en_file: "En file", en_cours: "En cours", terminee: "Terminée", echec: "Échec", annulee: "Annulée" };
export const FEATURE_LABELS = { proposee: "Proposée", acceptee: "Acceptée", refusee: "Refusée", planifiee: "Planifiée", livree: "Livrée" };
export const BUG_LABELS = { ouvert: "Ouvert", en_cours: "En cours", corrige: "Corrigé", ferme: "Fermé" };
const AGENT_LABELS = {
  "coach-idee": "Coach idée",
  "avocat-du-diable": "Avocat du diable",
  "veilleur-marche": "Veilleur marché",
  "analyste-marche": "Analyste marché",
  "analyste-finance": "Analyste finance",
  "juriste-rgpd": "Juriste RGPD",
  "product-owner": "Product owner",
  directeur: "Directeur",
};

export function agentName(type) {
  const key = (type || "").replace(/^louk-studio:/, "");
  if (!key || key === "inconnu") return "Agent non identifié";
  return AGENT_LABELS[key] || key;
}

// Dernier dossier d'un chemin Windows ou Linux.
export function folder(path) {
  return (path || "").split(/[\\/]/).filter(Boolean).pop() || "";
}

// Le jeton reste aussi en mémoire : en navigation privée, le stockage peut être refusé.
let token = "";
try {
  token = localStorage.getItem("louk-tower-token") || "";
} catch {
  /* stockage indisponible */
}
export const getToken = () => token;
export function saveToken(value) {
  token = value;
  try {
    localStorage.setItem("louk-tower-token", value);
  } catch {
    /* stockage indisponible */
  }
}

async function request(path, options = {}) {
  let res;
  // Adresse relative : la tour marche à la racine (localhost:8010) comme sous /tower (Tailscale).
  try {
    res = await fetch(`api${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", "X-Tower-Token": token },
    });
  } catch {
    throw new Error("La tour ne répond pas. Vérifie que le PC fixe est allumé et Tailscale connecté.");
  }
  if (!res.ok) {
    if (res.status === 401) throw new Error("Jeton admin manquant ou faux : corrige-le dans Réglages.");
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : `Erreur ${res.status}`);
  }
  return res;
}
export const api = async (path, options) => (await request(path, options)).json();
export const post = (path, body) => api(path, { method: "POST", body: JSON.stringify(body) });
export const remove = (path) => request(path, { method: "DELETE" });

// Réponse de Claude au fil de l'eau : une ligne JSON par événement.
export async function streamChat(project, message, images, onEvent) {
  const res = await request("/chat", { method: "POST", body: JSON.stringify({ project, message, images }) });
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let rest = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    const lines = (rest + decoder.decode(value, { stream: true })).split("\n");
    rest = lines.pop();
    for (const line of lines) onEvent(JSON.parse(line));
  }
}

// Depuis combien de temps, sans « il y a ».
export function since(iso) {
  const min = Math.max(0, Math.floor((Date.now() - new Date(iso)) / 60000));
  return min < 1 ? "moins d'une minute" : min < 60 ? `${min} min` : `${Math.floor(min / 60)} h`;
}

export function fullDate(iso) {
  return iso ? new Date(iso).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" }) : "";
}
export function ago(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const min = Math.floor((Date.now() - d) / 60000);
  if (min < 1) return "à l'instant";
  if (min < 60) return `il y a ${min} min`;
  if (min < 1440) return `il y a ${Math.floor(min / 60)} h`;
  return d.toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
}

// Fichiers collés (Ctrl+V). Si le presse-papiers contient aussi du texte (Word, Excel), c'est le texte qu'on colle.
export function pastedFiles(event) {
  const data = event.clipboardData;
  return data && !data.types.includes("text/plain") ? [...data.files] : [];
}

// Bouton « Coller » : indispensable sur iPhone, où un champ de texte n'accepte pas une image collée.
export const canReadClipboard = !!navigator.clipboard?.read;
export async function clipboardImages() {
  let items;
  try {
    items = await navigator.clipboard.read();
  } catch {
    throw new Error("Le navigateur n'a pas donné accès au presse-papiers. Réessaie en autorisant le collage.");
  }
  const files = [];
  for (const item of items) {
    const type = item.types.find((t) => t.startsWith("image/"));
    if (type) files.push(new File([await item.getType(type)], "image-collee", { type }));
  }
  if (!files.length) throw new Error("Aucune image à coller : copie d'abord une image ou une capture.");
  return files;
}

// Photo de l'iPhone ou capture : réduite et convertie en JPEG avant l'envoi (quelques centaines de Ko).
// 1568 px : au-delà, l'API de Claude réduit l'image de toute façon.
export async function shrink(file, maxSide = 1568) {
  const bitmap = await createImageBitmap(file).catch(() => null);
  if (!bitmap) throw new Error(`Image illisible : ${file.name || "sans nom"}`);
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(bitmap.width * scale);
  canvas.height = Math.round(bitmap.height * scale);
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#fff"; // fond blanc pour les PNG transparents
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  bitmap.close?.();
  const url = canvas.toDataURL("image/jpeg", 0.85);
  if (!url.startsWith("data:image/jpeg")) throw new Error(`Image impossible à convertir : ${file.name || "sans nom"}`);
  return { media_type: "image/jpeg", data: url.slice(url.indexOf(",") + 1) };
}

// Vidéo jointe au chat : Claude ne lit pas une vidéo, l'interface en extrait donc des images
// réparties sur toute la durée (une toutes les 3 s environ, 8 au plus), envoyées comme des photos.
// La vidéo elle-même ne quitte pas le téléphone.
export const FRAMES_PER_VIDEO = 8;
export async function videoFrames(file, maxSide = 1024) {
  const url = URL.createObjectURL(file);
  const video = document.createElement("video");
  video.muted = true;
  video.playsInline = true;
  video.preload = "auto";
  const unreadable = () => new Error(`Vidéo illisible par ce navigateur : ${file.name || "sans nom"}`);
  const wait = (event) => new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(unreadable()), 15000);
    video.addEventListener(event, () => { clearTimeout(timer); resolve(); }, { once: true });
    video.addEventListener("error", () => { clearTimeout(timer); reject(unreadable()); }, { once: true });
  });
  try {
    video.src = url;
    await wait("loadeddata");
    let duration = video.duration;
    if (!Number.isFinite(duration)) {
      // Vidéo enregistrée par un navigateur (WebM) : la durée n'est connue qu'en allant à la fin.
      video.currentTime = 1e7;
      await wait("seeked");
      duration = video.duration;
      if (!Number.isFinite(duration)) duration = video.currentTime;
    }
    if (!video.videoWidth || !(duration > 0)) throw unreadable();
    const count = Math.min(FRAMES_PER_VIDEO, Math.max(2, Math.ceil(duration / 3)));
    const scale = Math.min(1, maxSide / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    const ctx = canvas.getContext("2d");
    const frames = [];
    for (let i = 0; i < count; i++) {
      const t = ((i + 0.5) * duration) / count;
      video.currentTime = t;
      await wait("seeked");
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const data = canvas.toDataURL("image/jpeg", 0.8);
      if (!data.startsWith("data:image/jpeg")) throw unreadable();
      frames.push({ media_type: "image/jpeg", data: data.slice(data.indexOf(",") + 1), video: file.name || "video", t: Math.round(t * 10) / 10, duree: Math.round(duration * 10) / 10 });
    }
    return frames;
  } finally {
    video.removeAttribute("src");
    video.load();
    URL.revokeObjectURL(url);
  }
}

// « 1 min 05 s » : durée d'une vidéo jointe.
export function seconds(t) {
  const s = Math.round(t);
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`;
}
