"""Missions : du travail confié à Claude Code, lancé sans fenêtre par l'exécutant du PC fixe.

Le cycle d'une mission : en_file (créée par l'humain, ou automatiquement après une décision
sur un jalon) → en_cours (l'exécutant l'a prise et lance `claude -p`) → terminee, echec ou annulee.
La tour ne lance rien elle-même : elle tient la file, l'exécutant vient chercher le travail.
"""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from . import services as s

# Type de mission → (libellé, commande passée à Claude Code).
KINDS: dict[str, tuple[str, str]] = {
    "reprendre": ("Reprendre après ta décision", "/louk-studio:reprendre"),
    "audit": ("Audit stratégique", "/louk-studio:etude-strategique audit"),
    "etude": ("Étude stratégique", "/louk-studio:etude-strategique"),
    "plan": ("Plan produit", "/louk-studio:plan-produit"),
    "libre": ("Mission libre", ""),
}
PROFILES = ["docs", "code"]
# Profil par défaut : reprendre et une mission libre font avancer le projet (code, tests, Docker,
# push de la branche) ; les études n'écrivent que des documents. Sans ça, chaque reprise
# automatique après une décision était bloquée sur npm, Docker ou git.
DEFAULT_PROFILE = {"reprendre": "code", "libre": "code", "audit": "docs", "etude": "docs", "plan": "docs"}
ACTIVE = ["en_file", "en_cours"]
# L'exécutant envoie un signe de vie toutes les 10 s : au-delà de 45 s, il est tenu pour arrêté.
RUNNER_ONLINE = timedelta(seconds=45)
# Une mission en cours sans nouvelle depuis ce délai est déclarée perdue (PC éteint, exécutant tué).
MISSION_LOST = timedelta(minutes=30)

HEADLESS_RULES = """Tu travailles sans fenêtre, lancé par l'exécutant du studio LOUK (mission n° {id}, projet « {slug} »).
Personne ne peut te répondre pendant la mission :
- ne pose aucune question à l'humain ; prends l'hypothèse la plus raisonnable, note-la, et liste tes questions dans le résumé du prochain jalon ;
- à un jalon, appelle demander_validation puis termine : l'humain décidera dans la tour, ce qui relancera une mission ;
- chaque action que l'humain doit faire lui-même (vérifier un serveur, fusionner, pousser, payer…) et chaque question à laquelle il doit répondre : un appel à demander_a_l_humain par demande, en plus du compte rendu. Quand il les aura toutes traitées, une mission te relancera ;
- tes permissions viennent de l'exécutant du studio, les mêmes pour tous les projets : ne demande jamais à l'humain de modifier .claude/settings.local.json. Si une commande t'est refusée, cherche une variante autorisée ; sinon, une demande à l'humain qui cite la commande exacte, pour que le studio l'autorise ;
- Docker tourne dans WSL et marche sans sudo : wsl docker compose … ;
- pousse ta branche de travail quand c'est utile. Pousser sur main, fusionner une PR vers main (gh pr merge) ou déployer en production, seulement si l'humain l'a demandé dans la tour (jalon mise_en_prod validé ou réponse à une demande) ; jamais de push forcé ni de gh pr merge --admin ;
- termine par un compte rendu de 5 lignes au plus : ce qui est fait, ce qui attend, et qui attend quoi."""


def _active_for(db: Session, project_id: int) -> m.Mission | None:
    query = select(m.Mission).where(m.Mission.project_id == project_id, m.Mission.status.in_(ACTIVE))
    return db.scalar(query.order_by(m.Mission.created_at))


def create(
    db: Session,
    slug: str,
    kind: str,
    instructions: str = "",
    profile: str = "",
    created_by: str = "humain",
    reason: str = "",
    queue: bool = False,
) -> m.Mission:
    """`queue` : accepte d'attendre derrière la mission déjà active du projet (demandes du chat)."""
    project = s.get_project(db, slug)
    s._check(kind, list(KINDS), "kind")
    profile = profile or DEFAULT_PROFILE[kind]
    s._check(profile, PROFILES, "profile")
    if not project.local_path.strip():
        raise s.Invalid("Indique d'abord le dossier du projet sur le PC fixe : l'exécutant doit savoir où lancer Claude.")
    if kind == "libre" and not instructions.strip():
        raise s.Invalid("Une mission libre a besoin d'instructions.")
    if not queue and _active_for(db, project.id):
        raise s.Invalid("Une mission est déjà en file ou en cours sur ce projet : attends qu'elle finisse ou annule-la.")
    mission = m.Mission(
        project_id=project.id,
        kind=kind,
        instructions=instructions.strip(),
        profile=profile,
        created_by=created_by,
        reason=reason[:300],
    )
    db.add(mission)
    db.commit()
    return mission


def after_decision(db: Session, milestone: m.Milestone) -> m.Mission | None:
    """Après une décision de l'humain, relance le directeur pour qu'il en tienne compte."""
    project = milestone.project
    if not project.local_path.strip() or _active_for(db, project.id):
        return None
    verdict = "validé" if milestone.status == "valide" else "refusé"
    return create(
        db,
        project.slug,
        "reprendre",
        instructions=milestone.decision_comment,
        created_by="auto",
        reason=f"Jalon « {milestone.title} » {verdict}",
    )


def open_requests(db: Session, project_id: int) -> int:
    query = select(m.Demande).where(m.Demande.project_id == project_id, m.Demande.status == "ouverte")
    return len(list(db.scalars(query)))


def after_requests(db: Session, project: m.Project) -> m.Mission | None:
    """Dernière demande traitée : le directeur reprend avec les réponses de l'humain."""
    if open_requests(db, project.id) or not project.local_path.strip() or _active_for(db, project.id):
        return None
    last = db.scalar(select(m.Mission).where(m.Mission.project_id == project.id).order_by(m.Mission.created_at.desc()))
    since = s._utc(last.created_at) if last else None
    closed = [
        d for d in db.scalars(select(m.Demande).where(m.Demande.project_id == project.id, m.Demande.status != "ouverte"))
        if since is None or s._utc(d.closed_at) >= since
    ]
    lines = []
    for d in closed:
        verdict = {"faite": "fait", "repondue": "réponse", "abandonnee": "plus d'actualité"}[d.status]
        lines.append(f"- {d.title} ({verdict})" + (f" : {d.answer}" if d.answer else ""))
    return create(
        db,
        project.slug,
        "reprendre",
        instructions="L'humain a traité tes demandes :\n" + "\n".join(lines),
        created_by="auto",
        reason=f"Tu as traité les demandes de Claude ({len(closed)})",
    )


def get(db: Session, mission_id: int) -> m.Mission:
    mission = db.get(m.Mission, mission_id)
    if mission is None:
        raise s.NotFound(f"Mission inconnue : {mission_id}")
    return mission


def listing(db: Session, slug: str | None = None, active: bool = False, limit: int = 30) -> list[m.Mission]:
    query = select(m.Mission).order_by(m.Mission.created_at.desc()).limit(limit)
    if slug:
        query = query.where(m.Mission.project_id == s.get_project(db, slug).id)
    if active:
        query = query.where(m.Mission.status.in_(ACTIVE))
    return list(db.scalars(query))


def cancel(db: Session, mission_id: int) -> m.Mission:
    mission = get(db, mission_id)
    if mission.status == "en_file":
        mission.status = "annulee"
        mission.finished_at = m.now()
        mission.result = "Annulée avant son lancement."
    elif mission.status == "en_cours":
        mission.cancel_requested = True  # l'exécutant arrête Claude à son prochain signe de vie
    else:
        raise s.Invalid(f"Cette mission est déjà {mission.status}.")
    mission.updated_at = m.now()
    db.commit()
    return mission


# --- Côté exécutant -----------------------------------------------------------

def heartbeat(db: Session, host: str, mission_id: int | None) -> dict[str, Any]:
    runner = db.get(m.RunnerStatus, 1) or m.RunnerStatus(id=1)
    runner.host = host[:100]
    runner.mission_id = mission_id
    runner.last_seen = m.now()
    db.add(runner)
    cancel_requested = False
    if mission_id:
        mission = db.get(m.Mission, mission_id)
        if mission and mission.status == "en_cours":
            mission.updated_at = m.now()
            cancel_requested = mission.cancel_requested
    db.commit()
    return {"cancel": cancel_requested}


def runner_state(db: Session) -> dict[str, Any]:
    runner = db.get(m.RunnerStatus, 1)
    if runner is None:
        return {"online": False, "last_seen": None, "host": "", "mission_id": None}
    seen = s._utc(runner.last_seen)
    return {
        "online": m.now() - seen < RUNNER_ONLINE,
        "last_seen": seen.isoformat(),
        "host": runner.host,
        "mission_id": runner.mission_id,
    }


def _expire_lost(db: Session) -> None:
    lost = db.scalars(select(m.Mission).where(m.Mission.status == "en_cours"))
    for mission in lost:
        if m.now() - s._utc(mission.updated_at) > MISSION_LOST:
            mission.status = "echec"
            mission.finished_at = m.now()
            mission.result = "Plus aucune nouvelle de l'exécutant depuis 30 minutes (PC éteint ou exécutant arrêté)."
    db.commit()


def _human_session_open(db: Session, project_id: int) -> bool:
    """Une session Claude Code ouverte à la main travaille ou attend une réponse sur ce projet."""
    mission_sessions = set(db.scalars(select(m.Mission.session_id).where(m.Mission.session_id != "")))
    for work in s.recent_work(db):
        if work["project_id"] == project_id and work["state"] in ("actif", "attente") and work["session_id"] not in mission_sessions:
            return True
    return False


def claim(db: Session, host: str) -> dict[str, Any] | None:
    """Donne à l'exécutant la plus ancienne mission en file qu'il peut lancer maintenant."""
    _expire_lost(db)
    heartbeat(db, host, None)
    if db.scalar(select(m.Mission).where(m.Mission.status == "en_cours")):
        return None  # une mission à la fois, pour ne pas épuiser l'abonnement
    queue = db.scalars(select(m.Mission).where(m.Mission.status == "en_file").order_by(m.Mission.created_at))
    for mission in queue:
        if _human_session_open(db, mission.project_id):
            mission.activity = "En attente : une session Claude Code est ouverte sur ce projet."
            mission.updated_at = m.now()
            continue
        mission.status = "en_cours"
        mission.started_at = mission.updated_at = m.now()
        mission.activity = "Lancement de Claude Code…"
        db.commit()
        heartbeat(db, host, mission.id)
        return to_runner(mission)
    db.commit()
    return None


def to_runner(mission: m.Mission) -> dict[str, Any]:
    project = mission.project
    label, command = KINDS[mission.kind]
    rules = HEADLESS_RULES.format(id=mission.id, slug=project.slug)
    if mission.instructions:
        rules += f"\n\nConsigne de l'humain pour cette mission :\n{mission.instructions}"
    return {
        "id": mission.id,
        "kind": mission.kind,
        "label": label,
        "profile": mission.profile,
        "project": project.slug,
        "local_path": project.local_path,
        "prompt": command or "Exécute la mission décrite dans les consignes de l'humain.",
        "system": rules,
    }


def progress(db: Session, mission_id: int, activity: str = "", session_id: str = "") -> dict[str, Any]:
    mission = get(db, mission_id)
    if mission.status != "en_cours":
        raise s.Invalid(f"Cette mission est {mission.status}.")
    if activity:
        mission.activity = activity[:500]
    if session_id:
        mission.session_id = session_id[:100]
    mission.updated_at = m.now()
    db.commit()
    return {"cancel": mission.cancel_requested}


def finish(db: Session, mission_id: int, status: str, result: str = "") -> m.Mission:
    mission = get(db, mission_id)
    s._check(status, ["terminee", "echec", "annulee"], "status")
    if mission.status not in ACTIVE:
        return mission  # déjà clôturée (annulée, ou déclarée perdue)
    mission.status = status
    mission.result = result[:4000]
    mission.finished_at = mission.updated_at = m.now()
    runner = db.get(m.RunnerStatus, 1)
    if runner and runner.mission_id == mission.id:
        runner.mission_id = None
    db.commit()
    return mission


# --- État d'un projet, en une ligne ---------------------------------------------

def project_status(db: Session, project: m.Project, work: dict | None, pending: int, runner: dict) -> dict[str, Any]:
    """Ce que l'humain doit savoir d'un coup d'œil : qui a la main sur ce projet, et depuis quand."""
    mission = _active_for(db, project.id)
    if mission and mission.status == "en_cours":
        label = KINDS[mission.kind][0]
        return {"code": "mission", "label": f"Claude travaille : {label.lower()}", "detail": mission.activity, "since": s._utc(mission.started_at).isoformat()}
    if work and work["state"] == "attente":
        return {"code": "attente", "label": "Claude attend ta réponse dans Claude Code", "detail": "", "since": work["updated_at"]}
    if work and work["state"] == "actif":
        return {"code": "actif", "label": "Claude travaille (session ouverte)", "detail": "", "since": work["started_at"]}
    if pending:
        return {"code": "validation", "label": f"Attend ta validation ({pending})", "detail": "", "since": None}
    asked = open_requests(db, project.id)
    if asked:
        label = "Attend une action ou une réponse de ta part" + (f" ({asked})" if asked > 1 else "")
        return {"code": "demande", "label": label, "detail": "", "since": None}
    if mission:  # en file
        detail = mission.activity or (mission.reason or "")
        if not runner["online"]:
            detail = "L'exécutant du PC fixe est arrêté : la mission partira quand il sera relancé."
        return {"code": "file", "label": f"En file : {KINDS[mission.kind][0].lower()}", "detail": detail, "since": s._utc(mission.created_at).isoformat()}
    if work and work["state"] == "pret":
        return {"code": "pret", "label": "Session ouverte, Claude attend ta demande", "detail": "", "since": work["updated_at"]}
    last = db.scalar(select(m.Mission).where(m.Mission.project_id == project.id).order_by(m.Mission.created_at.desc()))
    decided = db.scalar(
        select(m.Milestone)
        .where(m.Milestone.project_id == project.id, m.Milestone.decided_at.is_not(None))
        .order_by(m.Milestone.decided_at.desc())
    )
    after = s._utc(decided.decided_at) if decided else None
    resumed = (
        after is None
        or (last is not None and s._utc(last.created_at) >= after)
        or (work is not None and datetime.fromisoformat(work["updated_at"]) >= after)
    )
    if not resumed:
        # Décision prise, mais ni mission ni session Claude Code depuis : personne n'a repris le travail.
        detail = "Lance « Reprendre après ta décision » dans l’onglet Missions pour que Claude en tienne compte."
        if not runner["online"]:
            detail += " L'exécutant du PC fixe doit aussi être lancé."
        return {"code": "relance", "label": "Ta décision attend que Claude la reprenne", "detail": detail, "since": after.isoformat()}
    if last and last.status == "echec":
        return {"code": "echec", "label": "La dernière mission a échoué", "detail": last.result[:300], "since": s._utc(last.finished_at or last.updated_at).isoformat()}
    return {"code": "repos", "label": "Au repos", "detail": "", "since": None}


def to_dict(mission: m.Mission) -> dict[str, Any]:
    data = s.to_dict(mission)
    data["label"] = KINDS.get(mission.kind, (mission.kind, ""))[0]
    data["project_slug"] = mission.project.slug
    return data
