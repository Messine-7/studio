"""API REST utilisée par l'interface de la tour de contrôle."""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import chat, missions
from . import services as s
from .config import settings
from .db import get_session

router = APIRouter(prefix="/api")
DB = Annotated[Session, Depends(get_session)]


def require_admin(x_tower_token: Annotated[str, Header()] = "") -> None:
    if settings.admin_token and x_tower_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="Jeton de la tour de contrôle manquant ou faux")


def handle(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except s.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except s.Invalid as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except chat.Busy as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


class ProjectIn(BaseModel):
    name: str
    description: str = ""
    slug: str = ""
    repo_url: str = ""
    local_path: str = ""
    phase: str = "idee"
    ports: str = ""
    track: str = "entreprise"


class TrackIn(BaseModel):
    track: str  # « entreprise » ou « perso »


class PieceJointeIn(BaseModel):
    nom: str = Field(default="", max_length=300)
    media_type: str = Field(max_length=100)
    data: str = Field(max_length=14_000_000)  # base64 d'au plus 10 Mo
    video: str = Field(default="", max_length=200)  # image extraite de cette vidéo par l'interface


# 5 fichiers, dont chaque vidéo compte pour un (8 images au plus) : services._attachments contrôle.
Pieces = Annotated[list[PieceJointeIn], Field(default_factory=list, max_length=40)]


class DecisionIn(BaseModel):
    status: str  # "valide" ou "refuse"
    comment: str = ""
    pieces_jointes: Pieces


class StatusIn(BaseModel):
    status: str
    pr_url: str = ""


class CloseRequestIn(BaseModel):
    status: str  # faite, repondue ou abandonnee
    answer: str = Field("", max_length=10000)
    pieces_jointes: Pieces


class ObservationsIn(BaseModel):
    observations: str = Field("", max_length=10000)
    pieces_jointes: Pieces


class AgentRunIn(BaseModel):
    agent_type: str = ""
    session_id: str = ""
    cwd: str = ""
    summary: str = ""


class ChatImageIn(BaseModel):
    media_type: str
    data: str = Field(max_length=7_000_000)  # base64 d'au plus 5 Mo
    # Image extraite d'une vidéo par l'interface : nom de la vidéo, instant et durée en secondes.
    video: str = Field(default="", max_length=200)
    t: float = Field(default=0, ge=0)
    duree: float = Field(default=0, ge=0)


class ChatIn(BaseModel):
    project: str = ""  # vide = fil « nouveau projet »
    message: str = Field(default="", max_length=20000)
    images: list[ChatImageIn] = Field(default_factory=list, max_length=20)  # 4 photos + 2 vidéos de 8 images


class ChatProjectIn(BaseModel):
    name: str = Field(max_length=200)
    description: str = ""
    summary: str = ""


class WorkIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    event: str  # debut, activite, attente, pause ou fin
    folder: str = ""


class LocationIn(BaseModel):
    local_path: str = Field(min_length=3, max_length=300)
    repo_url: str = ""


class MissionIn(BaseModel):
    kind: str
    instructions: str = Field(default="", max_length=10000)
    profile: str = ""  # vide : le profil par défaut du type de mission


class RunnerIn(BaseModel):
    host: str = ""
    mission_id: int | None = None


class ProgressIn(BaseModel):
    activity: str = ""
    session_id: str = ""


class FinishIn(BaseModel):
    status: str  # terminee, echec ou annulee
    result: str = ""


def require_runner(x_runner_token: Annotated[str, Header()] = "") -> None:
    if not settings.runner_token:
        raise HTTPException(status_code=503, detail="Missions désactivées : définis TOWER_RUNNER_TOKEN dans control-tower/.env")
    if x_runner_token != settings.runner_token:
        raise HTTPException(status_code=401, detail="Jeton de l'exécutant manquant ou faux")


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/projects")
def list_projects(db: DB):
    projects = s.list_projects(db)
    pending = s.list_milestones(db, status="en_attente")
    counts: dict[int, int] = {}
    for milestone in pending:
        counts[milestone.project_id] = counts.get(milestone.project_id, 0) + 1
    work: dict[int, dict] = {}
    for session in s.recent_work(db):
        work.setdefault(session["project_id"], session)  # la plus importante vient en premier
    runner = missions.runner_state(db)
    return [
        {
            **s.to_dict(p),
            "pending_validations": counts.get(p.id, 0),
            "open_requests": missions.open_requests(db, p.id),
            "work": work.get(p.id),
            "status": missions.project_status(db, p, work.get(p.id), counts.get(p.id, 0), runner),
        }
        for p in projects
    ]


@router.post("/projects", dependencies=[Depends(require_admin)], status_code=201)
def create_project(body: ProjectIn, db: DB):
    return s.to_dict(handle(s.create_project, db, **body.model_dump()))


@router.get("/projects/{slug}")
def project_overview(slug: str, db: DB):
    return handle(s.project_overview, db, slug)


@router.post("/projects/{slug}/location", dependencies=[Depends(require_admin)])
def set_location(slug: str, body: LocationIn, db: DB):
    return s.to_dict(handle(s.set_location, db, slug, body.local_path.strip(), body.repo_url.strip()))


@router.post("/projects/{slug}/track", dependencies=[Depends(require_admin)])
def set_track(slug: str, body: TrackIn, db: DB):
    return s.to_dict(handle(s.set_track, db, slug, body.track))


# --- Missions : l'humain les crée, l'exécutant du PC fixe les lance ---

@router.get("/missions")
def list_missions(db: DB, project: str | None = None, active: bool = False, limit: int = 30):
    return [missions.to_dict(x) for x in handle(missions.listing, db, project, active, min(limit, 100))]


@router.post("/projects/{slug}/missions", dependencies=[Depends(require_admin)], status_code=201)
def create_mission(slug: str, body: MissionIn, db: DB):
    return missions.to_dict(handle(missions.create, db, slug, body.kind, body.instructions, body.profile))


@router.post("/missions/{mission_id}/cancel", dependencies=[Depends(require_admin)])
def cancel_mission(mission_id: int, db: DB):
    return missions.to_dict(handle(missions.cancel, db, mission_id))


@router.get("/runner")
def runner_state(db: DB):
    return missions.runner_state(db)


@router.post("/runner/heartbeat", dependencies=[Depends(require_runner)])
def runner_heartbeat(body: RunnerIn, db: DB):
    return missions.heartbeat(db, body.host, body.mission_id)


@router.post("/runner/claim", dependencies=[Depends(require_runner)])
def runner_claim(body: RunnerIn, db: DB):
    return {"mission": missions.claim(db, body.host)}


class ChatTextIn(BaseModel):
    text: str = Field(default="", max_length=200_000)


class ChatFinishIn(BaseModel):
    text: str = Field(default="", max_length=200_000)
    error: str = Field(default="", max_length=2000)


# Chat par l'abonnement : l'exécutant attend une question (jusqu'à 25 s), puis renvoie la réponse.
@router.post("/runner/chat/claim", dependencies=[Depends(require_runner)])
async def runner_chat_claim():
    return {"chat": await chat.runner_claim()}


@router.post("/runner/chat/{job_id}/text", dependencies=[Depends(require_runner)])
async def runner_chat_text(job_id: str, body: ChatTextIn):
    handle(chat.runner_text, job_id, body.text)
    return {"status": "ok"}


@router.post("/runner/chat/{job_id}/finish", dependencies=[Depends(require_runner)])
async def runner_chat_finish(job_id: str, body: ChatFinishIn):
    handle(chat.runner_finish, job_id, body.text, body.error)
    return {"status": "ok"}


@router.post("/missions/{mission_id}/progress", dependencies=[Depends(require_runner)])
def mission_progress(mission_id: int, body: ProgressIn, db: DB):
    return handle(missions.progress, db, mission_id, body.activity, body.session_id)


@router.post("/missions/{mission_id}/finish", dependencies=[Depends(require_runner)])
def mission_finish(mission_id: int, body: FinishIn, db: DB):
    return missions.to_dict(handle(missions.finish, db, mission_id, body.status, body.result))


@router.get("/milestones")
def list_milestones(db: DB, status: str | None = None, project: str | None = None):
    return [s.to_dict(x) for x in handle(s.list_milestones, db, status=status, slug=project)]


@router.post("/milestones/{milestone_id}/decision", dependencies=[Depends(require_admin)])
def decide(milestone_id: int, body: DecisionIn, db: DB):
    files = [x.model_dump() for x in body.pieces_jointes]
    return s.to_dict(handle(s.decide_milestone, db, milestone_id, body.status, body.comment, files))


@router.post("/features/{feature_id}/status", dependencies=[Depends(require_admin)])
def feature_status(feature_id: int, body: StatusIn, db: DB):
    return s.to_dict(handle(s.update_feature_status, db, feature_id, body.status))


@router.get("/requests")
def list_requests(db: DB, status: str | None = None, project: str | None = None):
    return [s.to_dict(x) for x in handle(s.list_requests, db, slug=project, status=status)]


@router.post("/requests/{request_id}/close", dependencies=[Depends(require_admin)])
def close_request(request_id: int, body: CloseRequestIn, db: DB):
    files = [x.model_dump() for x in body.pieces_jointes]
    return s.to_dict(handle(s.close_request, db, request_id, body.status, body.answer, files))


@router.post("/features/{feature_id}/observations", dependencies=[Depends(require_admin)])
def feature_observations(feature_id: int, body: ObservationsIn, db: DB):
    files = [x.model_dump() for x in body.pieces_jointes]
    return s.to_dict(handle(s.annotate_feature, db, feature_id, body.observations, files))


# Lecture libre comme le reste de la tour (une image ou un lien s'ouvre ainsi sur l'iPhone) ;
# l'envoi et le retrait exigent le jeton.
@router.get("/pieces-jointes/{attachment_id}")
def attachment_file(attachment_id: int, db: DB, telecharger: bool = False):
    piece = handle(s.get_attachment, db, attachment_id)
    mode = "attachment" if telecharger else "inline"
    return Response(
        piece.data,
        media_type=piece.media_type,  # Starlette ajoute charset=utf-8 aux textes
        headers={
            "Content-Disposition": f"{mode}; filename*=UTF-8''{quote(piece.nom)}",
            # Formats acceptés : images (sans SVG), PDF et textes ; nosniff empêche d'en faire du HTML.
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=86400",
        },
    )


@router.delete("/pieces-jointes/{attachment_id}", dependencies=[Depends(require_admin)], status_code=204)
def attachment_delete(attachment_id: int, db: DB):
    handle(s.delete_attachment, db, attachment_id)


@router.post("/bugs/{bug_id}/status", dependencies=[Depends(require_admin)])
def bug_status(bug_id: int, body: StatusIn, db: DB):
    return s.to_dict(handle(s.update_bug, db, bug_id, body.status, body.pr_url))


@router.post("/agent-runs", status_code=201)
def log_agent_run(body: AgentRunIn, db: DB):
    """Appelé par le hook SubagentStop du plugin, depuis le PC fixe.
    Un sous-agent qui n'est pas du studio est ignoré (réponse null)."""
    run = s.log_agent_run(db, **body.model_dump())
    return s.to_dict(run) if run else None


@router.post("/work", status_code=204)
def log_work(body: WorkIn, db: DB):
    """Appelé par les hooks du plugin : dit si une session Claude Code travaille, et dans quel dossier."""
    handle(s.log_work, db, body.session_id, body.event, body.folder)


@router.get("/work")
def current_work(db: DB):
    return [x for x in s.recent_work(db) if x["state"] != "fini"]


@router.get("/agent-runs")
def agent_runs(db: DB, limit: int = 50):
    return [s.to_dict(x) for x in s.recent_agent_runs(db, min(limit, 200))]


# --- Chat avec Claude : toujours protégé, car chaque message coûte de l'argent ---

@router.get("/chat", dependencies=[Depends(require_admin)])
def chat_read(db: DB, project: str = ""):
    return handle(chat.read, db, project)


@router.post("/chat", dependencies=[Depends(require_admin)])
async def chat_send(body: ChatIn, db: DB):
    images = [x.model_dump() for x in body.images]
    queue = handle(chat.start, db, body.project, body.message, images)
    db.close()  # la réponse peut durer : on ne garde pas la connexion ouverte
    return StreamingResponse(chat.events(queue), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache"})


@router.delete("/chat", dependencies=[Depends(require_admin)])
def chat_clear(db: DB, project: str = ""):
    handle(chat.clear, db, project)
    return {"status": "ok"}


@router.post("/chat/project", dependencies=[Depends(require_admin)], status_code=201)
def chat_create_project(body: ChatProjectIn, db: DB):
    return s.to_dict(handle(chat.create_project, db, body.name, body.description, body.summary))
