// Pièces jointes des commentaires de l'humain (décision sur un jalon, réponse à une demande,
// observation sur une fonctionnalité). Les agents les lisent avec l'outil MCP lire_piece_jointe.
import { useEffect, useRef, useState } from "react";
import { ClipboardPaste, FileText, Paperclip, X } from "lucide-react";
import { canReadClipboard, clipboardImages, pastedFiles, shrink } from "./lib.js";

const MAX_FILES = 5;
const MAX_BYTES = 10 * 1024 * 1024;
// Images réduites un peu moins que dans le chat : l'humain peut avoir à relire une capture.
const MAX_SIDE = 2048;
// Le type donné par le navigateur manque souvent pour .md ou .csv : on le déduit de l'extension.
const BY_EXTENSION = { pdf: "application/pdf", txt: "text/plain", md: "text/markdown", csv: "text/csv", json: "application/json" };
const TEXT_TYPES = new Set(Object.values(BY_EXTENSION));
const ACCEPT = "image/*,.pdf,.txt,.md,.csv,.json";

const fileUrl = (piece) => `api/pieces-jointes/${piece.id}`;
const extension = (name) => (name.split(".").pop() || "").toLowerCase();

function size(bytes) {
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} Ko`;
  return `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} Mo`;
}

function readBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.slice(reader.result.indexOf(",") + 1));
    reader.onerror = () => reject(new Error(`Fichier illisible : ${file.name}`));
    reader.readAsDataURL(file);
  });
}

// Fichier choisi → { nom, media_type, data (base64), taille }, prêt pour l'API.
async function prepare(file) {
  if (file.type.startsWith("image/") && file.type !== "image/svg+xml") {
    const image = await shrink(file, MAX_SIDE);
    const nom = `${file.name.replace(/\.[^.]+$/, "") || "image"}.jpg`;
    return { nom, ...image, taille: Math.floor((image.data.length * 3) / 4) };
  }
  const media_type = TEXT_TYPES.has(file.type) ? file.type : BY_EXTENSION[extension(file.name)];
  if (!media_type) throw new Error(`${file.name} : format non pris en charge (images, PDF, texte, Markdown, CSV ou JSON).`);
  if (file.size > MAX_BYTES) throw new Error(`${file.name} : trop lourd, 10 Mo au plus.`);
  return { nom: file.name, media_type, data: await readBase64(file), taille: file.size };
}

// Boutons « Joindre un fichier » et « Coller une image », et liste des fichiers prêts à partir avec le commentaire.
// `files` / `setFiles` : état tenu par le parent, qui les envoie dans `pieces_jointes`.
// Un Ctrl+V dans le formulaire qui contient ce bloc (champ de commentaire compris) joint aussi l'image.
export function AttachPicker({ files, setFiles, disabled, already = 0 }) {
  const input = useRef(null);
  const box = useRef(null);
  const [error, setError] = useState("");
  const [reading, setReading] = useState(false);
  const room = MAX_FILES - already - files.length;

  async function add(list) {
    const chosen = [...list];
    if (!chosen.length) return;
    setError(chosen.length > room ? `${MAX_FILES} pièces jointes au plus : les suivantes sont ignorées.` : "");
    setReading(true);
    const ready = [];
    for (const file of chosen.slice(0, Math.max(room, 0))) {
      try {
        ready.push(await prepare(file));
      } catch (e) {
        setError(e.message);
      }
    }
    setFiles((f) => [...f, ...ready]);
    setReading(false);
  }

  useEffect(() => {
    const form = box.current.parentElement;
    const onPaste = (e) => {
      const pasted = pastedFiles(e);
      if (!pasted.length) return;
      e.preventDefault();
      if (!disabled && !reading) add(pasted);
    };
    form.addEventListener("paste", onPaste);
    return () => form.removeEventListener("paste", onPaste);
  });

  async function paste() {
    setError("");
    try {
      await add(await clipboardImages());
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <div className="attach-box" ref={box}>
      {files.length > 0 && (
        <ul className="attach-list" aria-label="Fichiers à joindre">
          {files.map((f, i) => (
            <li key={i}>
              {f.media_type.startsWith("image/")
                ? <img src={`data:${f.media_type};base64,${f.data}`} alt="" />
                : <FileText size={20} aria-hidden="true" />}
              <span className="attach-name">{f.nom}<small>{size(f.taille)}</small></span>
              <button type="button" className="icon" onClick={() => setFiles((all) => all.filter((_, j) => j !== i))} aria-label={`Retirer ${f.nom}`} title="Retirer">
                <X size={16} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <input ref={input} type="file" accept={ACCEPT} multiple hidden onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
      <div className="attach-actions">
        <button type="button" className="link attach-add" disabled={disabled || reading || room <= 0} onClick={() => input.current?.click()}>
          <Paperclip size={16} aria-hidden="true" />{reading ? "Préparation…" : "Joindre un fichier"}
        </button>
        {canReadClipboard && (
          <button type="button" className="link attach-add" disabled={disabled || reading || room <= 0} onClick={paste}>
            <ClipboardPaste size={16} aria-hidden="true" />Coller une image
          </button>
        )}
      </div>
      {error && <p className="attach-error" role="alert">{error}</p>}
    </div>
  );
}

// Pièces déjà envoyées : une image en vignette, un autre fichier en lien. Chacune s'ouvre dans un onglet.
// `onRemove` : seulement pour les observations, encore modifiables.
export function AttachmentList({ items, onRemove, busy }) {
  if (!items?.length) return null;
  return (
    <ul className="attach-list sent" aria-label="Pièces jointes">
      {items.map((p) => (
        <li key={p.id}>
          <a href={fileUrl(p)} target="_blank" rel="noreferrer">
            {p.media_type.startsWith("image/")
              ? <img src={fileUrl(p)} alt="" loading="lazy" />
              : <FileText size={20} aria-hidden="true" />}
            <span className="attach-name">{p.nom}<small>{size(p.taille)}</small></span>
          </a>
          {onRemove && (
            <button type="button" className="icon" disabled={busy} onClick={() => onRemove(p)} aria-label={`Retirer ${p.nom}`} title="Retirer">
              <X size={16} aria-hidden="true" />
            </button>
          )}
        </li>
      ))}
    </ul>
  );
}
