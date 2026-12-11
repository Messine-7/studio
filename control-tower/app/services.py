"""Logique métier partagée par l'API (interface) et le serveur MCP (agents).

Règle d'or : aucune fonction appelée par les agents ne peut valider un jalon.
Seule `decide_milestone`, exposée par l'API et protégée par le jeton admin, le fait.
"""

import re
from typing import Any

from sqlalchemy import select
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
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:64] or "projet"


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
) -> m.Project:
    slug = slugify(slug or name)
    if db.scalar(select(m.Project).where(m.Project.slug == slug)):
        raise Invalid(f"Un projet {slug!r} existe déjà")
    project = m.Project(
        slug=slug,
        name=name,
        description=description,
        repo_url=repo_url,
        local_path=local_path,
        phase=_check(phase, m.PHASES, "phase"),
        ports=ports,
    )
    db.add(project)
    db.commit()
    return project


def set_phase(db: Session, slug: str, phase: str) -> m.Project:
    project = get_project(db, slug)
    project.phase = _check(phase, m.PHASES, "phase")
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


def decide_milestone(db: Session, milestone_id: int, status: str, comment: str = "") -> m.Milestone:
    """Réservé à l'humain (API protégée). Enregistre aussi la décision au journal."""
    milestone = get_milestone(db, milestone_id)
    if milestone.status != "en_attente":
        raise Invalid(f"Ce jalon est déjà {milestone.status}")
    milestone.status = _check(status, ["valide", "refuse"], "status")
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


def log_agent_run(db: Session, agent_type: str, session_id: str = "", cwd: str = "", summary: str = "") -> m.AgentRun:
    run = m.AgentRun(agent_type=agent_type, session_id=session_id, cwd=cwd, summary=summary[:4000])
    db.add(run)
    db.commit()
    return run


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
    }


def recent_agent_runs(db: Session, limit: int = 50) -> list[m.AgentRun]:
    return list(db.scalars(select(m.AgentRun).order_by(m.AgentRun.created_at.desc()).limit(limit)))


def to_dict(obj) -> dict[str, Any]:
    data = {}
    for column in obj.__table__.columns:
        value = getattr(obj, column.name)
        data[column.name] = value.isoformat() if hasattr(value, "isoformat") else value
    if isinstance(obj, m.Milestone):
        data["project_slug"] = obj.project.slug
    return data
