"""API REST utilisée par l'interface de la tour de contrôle."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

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
    return [{**s.to_dict(p), "pending_validations": counts.get(p.id, 0)} for p in projects]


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


@router.get("/agent-runs")
def agent_runs(db: DB, limit: int = 50):
    return [s.to_dict(x) for x in s.recent_agent_runs(db, min(limit, 200))]
