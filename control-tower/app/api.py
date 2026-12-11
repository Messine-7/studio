"""API REST utilisée par l'interface de la tour de contrôle."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import chat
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


class DecisionIn(BaseModel):
    status: str  # "valide" ou "refuse"
    comment: str = ""


class StatusIn(BaseModel):
    status: str
    pr_url: str = ""


class AgentRunIn(BaseModel):
    agent_type: str = ""
    session_id: str = ""
    cwd: str = ""
    summary: str = ""


class ChatIn(BaseModel):
    project: str = ""  # vide = fil « nouveau projet »
    message: str = Field(max_length=20000)


class ChatProjectIn(BaseModel):
    name: str = Field(max_length=200)
    description: str = ""
    summary: str = ""


class WorkIn(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    event: str  # debut, activite, attente ou fin
    folder: str = ""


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
    return [{**s.to_dict(p), "pending_validations": counts.get(p.id, 0), "work": work.get(p.id)} for p in projects]


@router.post("/projects", dependencies=[Depends(require_admin)], status_code=201)
def create_project(body: ProjectIn, db: DB):
    return s.to_dict(handle(s.create_project, db, **body.model_dump()))


@router.get("/projects/{slug}")
def project_overview(slug: str, db: DB):
    return handle(s.project_overview, db, slug)


@router.get("/milestones")
def list_milestones(db: DB, status: str | None = None, project: str | None = None):
    return [s.to_dict(x) for x in handle(s.list_milestones, db, status=status, slug=project)]


@router.post("/milestones/{milestone_id}/decision", dependencies=[Depends(require_admin)])
def decide(milestone_id: int, body: DecisionIn, db: DB):
    return s.to_dict(handle(s.decide_milestone, db, milestone_id, body.status, body.comment))


@router.post("/features/{feature_id}/status", dependencies=[Depends(require_admin)])
def feature_status(feature_id: int, body: StatusIn, db: DB):
    return s.to_dict(handle(s.update_feature_status, db, feature_id, body.status))


@router.post("/bugs/{bug_id}/status", dependencies=[Depends(require_admin)])
def bug_status(bug_id: int, body: StatusIn, db: DB):
    return s.to_dict(handle(s.update_bug, db, bug_id, body.status, body.pr_url))


@router.post("/agent-runs", status_code=201)
def log_agent_run(body: AgentRunIn, db: DB):
    """Appelé par le hook SubagentStop du plugin, depuis le PC fixe."""
    return s.to_dict(s.log_agent_run(db, **body.model_dump()))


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
    queue = handle(chat.start, db, body.project, body.message)
    db.close()  # la réponse peut durer : on ne garde pas la connexion ouverte
    return StreamingResponse(chat.events(queue), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache"})


@router.delete("/chat", dependencies=[Depends(require_admin)])
def chat_clear(db: DB, project: str = ""):
    handle(chat.clear, db, project)
    return {"status": "ok"}


@router.post("/chat/project", dependencies=[Depends(require_admin)], status_code=201)
def chat_create_project(body: ChatProjectIn, db: DB):
    return s.to_dict(handle(chat.create_project, db, body.name, body.description, body.summary))
