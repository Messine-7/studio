"""Logique métier partagée par l'API (interface) et le serveur MCP (agents).

Règle d'or : aucune fonction appelée par les agents ne peut valider un jalon.
Seule `decide_milestone`, exposée par l'API et protégée par le jeton admin, le fait.
"""

import base64
import binascii
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models as m


class NotFound(Exception):
    pass


class Invalid(Exception):
    pass


def _check(value: str, allowed: list[str], field: str) -> str:
    if value not in allowed:
        raise Invalid(f"{field} doit valoir l'une de ces valeurs : {', '.join(allowed)} (reçu : {value!r})")
    return value


def slugify(text: str) -> str:
    # « Suivi santé animale » → suivi-sante-animale (les accents ne sont plus perdus)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:64] or "projet"


# --- Pièces jointes de l'humain ---------------------------------------------

# Images (réduites par l'interface), PDF et textes : ce que les agents savent lire.
ATTACHMENT_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp",
    "application/pdf",
    "text/plain", "text/markdown", "text/csv", "application/json",
}
ATTACHMENT_MAX_BYTES = 10 * 1024 * 1024
ATTACHMENTS_PER_COMMENT = 5
# Une vidéo arrive en images extraites par l'interface (Claude ne lit pas la vidéo) : elle compte
# pour un seul fichier, avec 8 images au plus.
VIDEO_FRAMES_MAX = 8


def _attachments(files: list[dict] | None, limit: int = ATTACHMENTS_PER_COMMENT, **target) -> list[m.PieceJointe]:
    """Pièces jointes envoyées par l'interface ({nom, media_type, data en base64}), contrôlées.
    `limit` : plus élevée pour les images du chat confiées à une mission."""
    files = files or []
    videos: dict[str, int] = {}
    for f in files:
        if f.get("video"):
            videos[f["video"]] = videos.get(f["video"], 0) + 1
    if sum(1 for f in files if not f.get("video")) + len(videos) > limit:
        raise Invalid(f"{limit} pièces jointes au plus par commentaire")
    if any(n > VIDEO_FRAMES_MAX for n in videos.values()):
        raise Invalid(f"{VIDEO_FRAMES_MAX} images au plus par vidéo")
    out = []
    for f in files:
        nom = (f.get("nom") or "").strip().replace("/", "_").replace("\\", "_")[:200] or "piece-jointe"
        media_type = (f.get("media_type") or "").split(";")[0].strip().lower()
        video = (f.get("video") or "").strip()[:200] or None
        if media_type not in ATTACHMENT_TYPES or (video and not media_type.startswith("image/")):
            raise Invalid(f"{nom} : format non pris en charge (images, vidéos, PDF, texte, Markdown, CSV ou JSON)")
        try:
            data = base64.b64decode(f.get("data") or "", validate=True)
        except (binascii.Error, ValueError):
            raise Invalid(f"{nom} : fichier illisible") from None
        if not data:
            raise Invalid(f"{nom} : fichier vide")
        if len(data) > ATTACHMENT_MAX_BYTES:
            raise Invalid(f"{nom} : trop lourd, 10 Mo au plus")
        out.append(m.PieceJointe(nom=nom, media_type=media_type, taille=len(data), data=data, video=video, **target))
    return out


def get_attachment(db: Session, attachment_id: int) -> m.PieceJointe:
    piece = db.get(m.PieceJointe, attachment_id)
    if piece is None:
        raise NotFound(f"Pièce jointe inconnue : {attachment_id}")
    return piece


def delete_attachment(db: Session, attachment_id: int) -> None:
    """Réservé à l'humain : seules les pièces d'une observation se retirent (une décision ou une
    réponse envoyée est définitive, les agents ont pu la lire)."""
    piece = get_attachment(db, attachment_id)
    if piece.feature_id is None:
        raise Invalid("Seules les pièces jointes d'une observation peuvent être retirées.")
    db.delete(piece)
    db.commit()


def get_project(db: Session, slug: str) -> m.Project:
    project = db.scalar(select(m.Project).where(m.Project.slug == slug))
    if project is None:
        raise NotFound(f"Projet inconnu : {slug!r}")
    return project


# --- Projets ---------------------------------------------------------------

def list_projects(db: Session) -> list[m.Project]:
    return list(db.scalars(select(m.Project).order_by(m.Project.created_at)))


def create_project(
    db: Session,
    name: str,
    description: str = "",
    slug: str = "",
    repo_url: str = "",
    local_path: str = "",
    phase: str = "idee",
    ports: str = "",
    track: str = "entreprise",
) -> m.Project:
    slug = slugify(slug or name)
    if db.scalar(select(m.Project).where(m.Project.slug == slug)):
        raise Invalid(f"Un projet {slug!r} existe déjà")
    track = _check(track, m.TRACKS, "parcours")
    project = m.Project(
        slug=slug,
        name=name,
        description=description,
        repo_url=repo_url,
        local_path=local_path,
        phase=_check_phase(phase, track),
        track=track,
        ports=ports,
    )
    db.add(project)
    db.commit()
    return project


def _check_phase(phase: str, track: str) -> str:
    """Une phase doit exister dans le parcours du projet (« abandonne » vaut pour tous)."""
    allowed = m.TRACK_PHASES[track] + ["abandonne"]
    if phase not in allowed:
        raise Invalid(f"Phase {phase!r} absente du parcours {track} : {', '.join(allowed)}")
    return phase


def set_phase(db: Session, slug: str, phase: str) -> m.Project:
    project = get_project(db, slug)
    project.phase = _check_phase(phase, project.track)
    db.commit()
    return project


def set_track(db: Session, slug: str, track: str) -> m.Project:
    project = get_project(db, slug)
    track = _check(track, m.TRACKS, "parcours")
    if project.phase not in m.TRACK_PHASES[track] + ["abandonne"]:
        raise Invalid(f"Le parcours {track} n'a pas de phase {project.phase!r} : change d'abord la phase")
    project.track = track
    db.commit()
    return project


def set_location(db: Session, slug: str, local_path: str, repo_url: str = "") -> m.Project:
    project = get_project(db, slug)
    project.local_path = local_path
    if repo_url:
        project.repo_url = repo_url
    db.commit()
    return project


# --- Jalons ----------------------------------------------------------------

def request_validation(
    db: Session,
    slug: str,
    kind: str,
    title: str,
    summary: str,
    deliverables: list[str] | None = None,
    requested_by: str = "directeur",
) -> m.Milestone:
    project = get_project(db, slug)
    milestone = m.Milestone(
        project_id=project.id,
        kind=_check(kind, m.MILESTONE_KINDS, "kind"),
        title=title,
        summary=summary,
        deliverables=deliverables or [],
        requested_by=requested_by,
    )
    db.add(milestone)
    db.commit()
    return milestone


def get_milestone(db: Session, milestone_id: int) -> m.Milestone:
    milestone = db.get(m.Milestone, milestone_id)
    if milestone is None:
        raise NotFound(f"Jalon inconnu : {milestone_id}")
    return milestone


def list_milestones(db: Session, status: str | None = None, slug: str | None = None) -> list[m.Milestone]:
    query = select(m.Milestone).order_by(m.Milestone.requested_at.desc())
    if status:
        query = query.where(m.Milestone.status == _check(status, m.MILESTONE_STATUSES, "status"))
    if slug:
        query = query.where(m.Milestone.project_id == get_project(db, slug).id)
    return list(db.scalars(query))


def decide_milestone(
    db: Session, milestone_id: int, status: str, comment: str = "", files: list[dict] | None = None
) -> m.Milestone:
    """Réservé à l'humain (API protégée). Enregistre aussi la décision au journal."""
    milestone = get_milestone(db, milestone_id)
    if milestone.status != "en_attente":
        raise Invalid(f"Ce jalon est déjà {milestone.status}")
    _check(status, ["valide", "refuse"], "status")
    milestone.pieces_jointes.extend(_attachments(files, project_id=milestone.project_id))
    milestone.status = status
    milestone.decision_comment = comment
    milestone.decided_at = m.now()
    verdict = "validé" if status == "valide" else "refusé"
    db.add(
        m.Decision(
            project_id=milestone.project_id,
            title=f"Jalon {milestone.kind} {verdict} : {milestone.title}",
            rationale=comment,
            author="humain",
        )
    )
    db.commit()
    from .config import settings

    if settings.auto_resume:  # relance le directeur, qui tiendra compte de la décision
        from . import missions

        missions.after_decision(db, milestone)
    return milestone


# --- Features, bugs, livrables, décisions -----------------------------------

def propose_feature(
    db: Session, slug: str, title: str, description: str = "", source: str = "", priority: str = "moyenne"
) -> m.Feature:
    project = get_project(db, slug)
    feature = m.Feature(
        project_id=project.id,
        title=title,
        description=description,
        source=source,
        priority=_check(priority, m.PRIORITIES, "priority"),
    )
    db.add(feature)
    db.commit()
    return feature


def update_feature_status(db: Session, feature_id: int, status: str) -> m.Feature:
    feature = db.get(m.Feature, feature_id)
    if feature is None:
        raise NotFound(f"Feature inconnue : {feature_id}")
    feature.status = _check(status, m.FEATURE_STATUSES, "status")
    db.commit()
    return feature


def annotate_feature(db: Session, feature_id: int, observations: str, files: list[dict] | None = None) -> m.Feature:
    """Réservé à l'humain (API protégée) : ses observations sur une fonctionnalité proposée,
    avec d'éventuelles pièces jointes (ajoutées à celles déjà là)."""
    feature = db.get(m.Feature, feature_id)
    if feature is None:
        raise NotFound(f"Feature inconnue : {feature_id}")
    observations = observations.strip()
    pieces = _attachments(files, project_id=feature.project_id)
    if observations == feature.observations and not pieces:
        return feature
    feature.pieces_jointes.extend(pieces)
    feature.observations_at = m.now() if observations or feature.pieces_jointes else None
    noms = ", ".join(p.nom for p in pieces)
    title = f"Observation sur la fonctionnalité « {feature.title} »" if observations or pieces else f"Observation retirée : « {feature.title} »"
    db.add(
        m.Decision(
            project_id=feature.project_id,
            title=title[:200],
            rationale=observations + (f"\n\nPièces jointes : {noms}" if noms else ""),
            author="humain",
        )
    )
    feature.observations = observations
    db.commit()
    return feature


def ask_human(
    db: Session, slug: str, kind: str, title: str, detail: str = "", requested_by: str = "directeur"
) -> m.Demande:
    """Un agent demande à l'humain une action ou une réponse ; elle s'affiche en tête du projet."""
    project = get_project(db, slug)
    if not title.strip():
        raise Invalid("Une demande a besoin d'un titre.")
    demande = m.Demande(
        project_id=project.id,
        kind=_check(kind, m.REQUEST_KINDS, "type"),
        title=title.strip()[:300],
        detail=detail.strip(),
        requested_by=requested_by or "directeur",
    )
    db.add(demande)
    db.commit()
    return demande


def list_requests(db: Session, slug: str | None = None, status: str | None = None) -> list[m.Demande]:
    query = select(m.Demande).order_by(m.Demande.created_at)
    if slug:
        query = query.where(m.Demande.project_id == get_project(db, slug).id)
    if status:
        query = query.where(m.Demande.status == status)
    return list(db.scalars(query))


def close_request(
    db: Session, request_id: int, status: str, answer: str = "", files: list[dict] | None = None
) -> m.Demande:
    """Réservé à l'humain (API protégée) : action faite, question répondue, ou demande abandonnée."""
    demande = db.get(m.Demande, request_id)
    if demande is None:
        raise NotFound(f"Demande inconnue : {request_id}")
    if demande.status != "ouverte":
        raise Invalid(f"Cette demande est déjà {demande.status}.")
    _check(status, ["faite", "repondue", "abandonnee"], "status")
    answer = answer.strip()
    pieces = _attachments(files, project_id=demande.project_id)
    if status == "repondue" and not answer and not pieces:
        raise Invalid("Écris ta réponse (ou joins un fichier) avant de l'envoyer.")
    demande.pieces_jointes.extend(pieces)
    demande.status = status
    demande.answer = answer
    demande.closed_at = m.now()
    label = {"faite": "Fait", "repondue": "Réponse", "abandonnee": "Plus d'actualité"}[status]
    db.add(m.Decision(project_id=demande.project_id, title=f"{label} : {demande.title}"[:200], rationale=answer, author="humain"))
    db.commit()
    from .config import settings

    if settings.auto_resume:  # tout est traité : Claude reprend avec tes réponses
        from . import missions

        missions.after_requests(db, demande.project)
    return demande


def report_bug(
    db: Session, slug: str, title: str, description: str = "", severity: str = "moyenne", source: str = ""
) -> m.Bug:
    project = get_project(db, slug)
    bug = m.Bug(
        project_id=project.id,
        title=title,
        description=description,
        severity=_check(severity, m.PRIORITIES, "severity"),
        source=source,
    )
    db.add(bug)
    db.commit()
    return bug


def update_bug(db: Session, bug_id: int, status: str, pr_url: str = "") -> m.Bug:
    bug = db.get(m.Bug, bug_id)
    if bug is None:
        raise NotFound(f"Bug inconnu : {bug_id}")
    bug.status = _check(status, m.BUG_STATUSES, "status")
    if pr_url:
        bug.pr_url = pr_url
    db.commit()
    return bug


def add_deliverable(db: Session, slug: str, agent: str, title: str, path: str = "", summary: str = "") -> m.Deliverable:
    project = get_project(db, slug)
    deliverable = m.Deliverable(project_id=project.id, agent=agent, title=title, path=path, summary=summary)
    db.add(deliverable)
    db.commit()
    return deliverable


def record_decision(db: Session, slug: str, title: str, rationale: str = "", author: str = "") -> m.Decision:
    project = get_project(db, slug)
    decision = m.Decision(project_id=project.id, title=title, rationale=rationale, author=author)
    db.add(decision)
    db.commit()
    return decision


STUDIO_AGENT_PREFIX = "louk-studio:"


def is_studio_agent(agent_type: str) -> bool:
    """Seuls les agents du plugin comptent : les sous-agents internes de Claude Code
    (résumés de conversation, recherches) n'ont pas de nom et encombraient le journal."""
    return agent_type.startswith(STUDIO_AGENT_PREFIX)


def log_agent_run(db: Session, agent_type: str, session_id: str = "", cwd: str = "", summary: str = "") -> m.AgentRun | None:
    if not is_studio_agent(agent_type):
        return None
    run = m.AgentRun(agent_type=agent_type, session_id=session_id, cwd=cwd, summary=summary[:4000])
    db.add(run)
    db.commit()
    return run


# --- Sessions Claude Code en cours -------------------------------------------

# Sans nouvelle depuis ce délai, la session est tenue pour arrêtée (PC éteint, fenêtre fermée d'un coup).
WORK_TIMEOUT = {"actif": timedelta(minutes=20), "attente": timedelta(hours=12), "pret": timedelta(hours=12)}
# Le signal d'un outil part en arrière-plan : il peut arriver juste après la fin du tour.
LATE_SIGNAL = timedelta(seconds=10)


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite perd le fuseau


def _norm_path(path: str) -> str:
    """Chemin comparable entre Windows (D:\\X) et WSL (/mnt/d/X)."""
    path = re.sub(r"^/mnt/([a-z])(?=/|$)", r"\1:", path.strip().replace("\\", "/").lower())
    return path.rstrip("/")


def project_of_folder(db: Session, folder: str) -> m.Project | None:
    """Projet dont le dossier contient `folder` ; le plus précis s'il y en a plusieurs."""
    target = _norm_path(folder) + "/"
    paths = [(_norm_path(p.local_path), p) for p in list_projects(db) if p.local_path.strip()]
    found = [(path, p) for path, p in paths if path and target.startswith(path + "/")]
    return max(found, key=lambda x: len(x[0]))[1] if found else None


def log_work(db: Session, session_id: str, event: str, folder: str = "") -> None:
    """event : debut (message de l'humain), activite (outil terminé), attente (question à l'humain),
    pause (Claude a fini son tour, la session reste ouverte) ou fin (session fermée)."""
    _check(event, ["debut", "activite", "attente", "pause", "fin"], "event")
    work = db.scalar(select(m.WorkSession).where(m.WorkSession.session_id == session_id))
    if work is None:
        if event in ("fin", "pause"):
            return
        work = m.WorkSession(session_id=session_id, state="fini", updated_at=m.now() - LATE_SIGNAL)
        db.add(work)
    if event == "activite" and work.state in ("fini", "pret") and m.now() - _utc(work.updated_at) < LATE_SIGNAL:
        return
    if event == "debut" or (work.state in ("fini", "pret") and event not in ("fin", "pause")):
        work.started_at = m.now()
    work.state = {"debut": "actif", "activite": "actif", "attente": "attente", "pause": "pret", "fin": "fini"}[event]
    work.updated_at = m.now()
    if folder:
        work.folder = folder[:300]
        project = project_of_folder(db, folder)
        work.project_id = project.id if project else None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # deux signaux simultanés de la même session : le premier suffit


def recent_work(db: Session, limit: int = 100) -> list[dict[str, Any]]:
    """Sessions récentes, celles qui attendent l'humain puis celles qui travaillent en tête."""
    rows = db.scalars(select(m.WorkSession).order_by(m.WorkSession.updated_at.desc()).limit(limit))
    out = []
    for work in rows:
        state = work.state
        if state in WORK_TIMEOUT and m.now() - _utc(work.updated_at) > WORK_TIMEOUT[state]:
            state = "fini"
        out.append({
            "session_id": work.session_id,
            "project_id": work.project_id,
            "folder": work.folder,
            "state": state,
            "started_at": _utc(work.started_at).isoformat(),
            "updated_at": _utc(work.updated_at).isoformat(),
        })
    return sorted(out, key=lambda x: ["attente", "actif", "pret", "fini"].index(x["state"]))


# --- Vues complètes ----------------------------------------------------------

def _rows(db: Session, model, project_id: int, order=None) -> list:
    query = select(model).where(model.project_id == project_id)
    query = query.order_by((order or model.created_at).desc())
    return list(db.scalars(query))


def project_overview(db: Session, slug: str) -> dict[str, Any]:
    """Tout ce qu'un agent ou l'interface doit savoir d'un projet, en un appel."""
    project = get_project(db, slug)
    return {
        "project": to_dict(project),
        "milestones": [to_dict(x) for x in _rows(db, m.Milestone, project.id, m.Milestone.requested_at)],
        "features": [to_dict(x) for x in _rows(db, m.Feature, project.id)],
        "bugs": [to_dict(x) for x in _rows(db, m.Bug, project.id)],
        "deliverables": [to_dict(x) for x in _rows(db, m.Deliverable, project.id)],
        "decisions": [to_dict(x) for x in _rows(db, m.Decision, project.id)],
        "demandes": [to_dict(x) for x in _rows(db, m.Demande, project.id, m.Demande.created_at)],
    }


def recent_agent_runs(db: Session, limit: int = 50) -> list[m.AgentRun]:
    query = select(m.AgentRun).where(m.AgentRun.agent_type.startswith(STUDIO_AGENT_PREFIX))
    return list(db.scalars(query.order_by(m.AgentRun.created_at.desc()).limit(limit)))


def to_dict(obj) -> dict[str, Any]:
    if isinstance(obj, m.PieceJointe):
        return attachment_info(obj)  # jamais le contenu, qui n'est pas chargé
    data = {}
    for column in obj.__table__.columns:
        value = getattr(obj, column.name)
        if isinstance(value, datetime):
            value = _utc(value)  # SQLite perd le fuseau : sans lui, l'heure affichée serait décalée
        data[column.name] = value.isoformat() if hasattr(value, "isoformat") else value
    if isinstance(obj, (m.Milestone, m.Demande)):
        data["project_slug"] = obj.project.slug
    if isinstance(obj, (m.Milestone, m.Demande, m.Feature)):
        data["pieces_jointes"] = [attachment_info(p) for p in obj.pieces_jointes]
    return data


def attachment_info(piece: m.PieceJointe) -> dict[str, Any]:
    """Ce qu'on montre d'une pièce jointe sans son contenu (lisible avec lire_piece_jointe)."""
    info = {"id": piece.id, "nom": piece.nom, "media_type": piece.media_type, "taille": piece.taille}
    if piece.video:
        info["video"] = piece.video  # image extraite de cette vidéo, à l'instant indiqué dans son nom
    return info
