"""Tables de la tour de contrôle : la seule source de vérité des projets du studio."""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from .db import Base

# Phases d'un projet, dans l'ordre du cycle de vie.
PHASES = ["idee", "strategie", "plan", "usine", "croissance", "exploitation", "abandonne"]
# Parcours d'un projet. « entreprise » : produit à vendre, toutes les phases.
# « perso » : outil pour l'humain, sans étude de marché ni croissance (il le présente lui-même, sur LinkedIn).
TRACKS = ["entreprise", "perso"]
TRACK_PHASES = {
    "entreprise": ["idee", "strategie", "plan", "usine", "croissance", "exploitation"],
    "perso": ["idee", "plan", "usine", "exploitation"],
}
# Jalons qui exigent la validation de l'humain.
MILESTONE_KINDS = ["go_no_go", "stack", "mise_en_prod", "contenus", "budget_pub", "autre"]
MILESTONE_STATUSES = ["en_attente", "valide", "refuse"]
PRIORITIES = ["basse", "moyenne", "haute"]
FEATURE_STATUSES = ["proposee", "acceptee", "refusee", "planifiee", "livree"]
BUG_STATUSES = ["ouvert", "en_cours", "corrige", "ferme"]
# Demandes des agents à l'humain, hors jalons : une action à faire, ou une question.
REQUEST_KINDS = ["action", "question"]
REQUEST_STATUSES = ["ouverte", "faite", "repondue", "abandonnee"]
# Missions lancées par l'exécutant du PC fixe (claude -p).
MISSION_STATUSES = ["en_file", "en_cours", "terminee", "echec", "annulee"]


def now() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    phase: Mapped[str] = mapped_column(String(32), default="idee")
    track: Mapped[str] = mapped_column(String(16), default="entreprise")
    repo_url: Mapped[str] = mapped_column(String(300), default="")
    local_path: Mapped[str] = mapped_column(String(300), default="")
    budget_eur_month: Mapped[int] = mapped_column(Integer, default=0)
    ports: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    milestones: Mapped[list["Milestone"]] = relationship(back_populates="project", cascade="all, delete-orphan")


class Milestone(Base):
    """Un jalon = une demande de validation adressée à l'humain."""

    __tablename__ = "milestones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text, default="")
    deliverables: Mapped[list] = mapped_column(JSON, default=list)
    requested_by: Mapped[str] = mapped_column(String(100), default="directeur")
    status: Mapped[str] = mapped_column(String(16), default="en_attente", index=True)
    decision_comment: Mapped[str] = mapped_column(Text, default="")
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship(back_populates="milestones")
    pieces_jointes: Mapped[list["PieceJointe"]] = relationship(lazy="selectin", order_by="PieceJointe.id")


class Demande(Base):
    """Ce qu'un agent attend de l'humain en dehors d'un jalon : une action ou une réponse."""

    __tablename__ = "demandes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(16), default="action")
    title: Mapped[str] = mapped_column(String(300))
    detail: Mapped[str] = mapped_column(Text, default="")
    requested_by: Mapped[str] = mapped_column(String(100), default="directeur")
    status: Mapped[str] = mapped_column(String(16), default="ouverte", index=True)
    answer: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship()
    pieces_jointes: Mapped[list["PieceJointe"]] = relationship(lazy="selectin", order_by="PieceJointe.id")


class Feature(Base):
    __tablename__ = "features"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(100), default="")
    priority: Mapped[str] = mapped_column(String(16), default="moyenne")
    status: Mapped[str] = mapped_column(String(16), default="proposee")
    # Remarques de l'humain sur la proposition, lues par les agents (lire_projet).
    observations: Mapped[str] = mapped_column(Text, default="")
    observations_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    pieces_jointes: Mapped[list["PieceJointe"]] = relationship(lazy="selectin", order_by="PieceJointe.id")


class PieceJointe(Base):
    """Fichier joint par l'humain à un commentaire : décision sur un jalon, réponse à une demande,
    observation sur une fonctionnalité. Les agents le lisent avec l'outil MCP lire_piece_jointe."""

    __tablename__ = "pieces_jointes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    milestone_id: Mapped[int | None] = mapped_column(ForeignKey("milestones.id"), index=True, nullable=True)
    demande_id: Mapped[int | None] = mapped_column(ForeignKey("demandes.id"), index=True, nullable=True)
    feature_id: Mapped[int | None] = mapped_column(ForeignKey("features.id"), index=True, nullable=True)
    nom: Mapped[str] = mapped_column(String(200))
    media_type: Mapped[str] = mapped_column(String(100))
    taille: Mapped[int] = mapped_column(Integer)
    # Chargé seulement quand on lit le fichier : les listes de pièces jointes restent légères.
    data: Mapped[bytes] = deferred(mapped_column(LargeBinary))
    # Image extraite d'une vidéo par l'interface : nom de la vidéo (l'instant est dans `nom`).
    video: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Bug(Base):
    __tablename__ = "bugs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(16), default="moyenne")
    source: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(String(16), default="ouvert")
    pr_url: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Deliverable(Base):
    """Un livrable d'agent : étude, PRD, benchmark… Le fichier vit dans le dépôt du projet."""

    __tablename__ = "deliverables"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    agent: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(200))
    path: Mapped[str] = mapped_column(String(300), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    rationale: Mapped[str] = mapped_column(Text, default="")
    author: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class WorkSession(Base):
    """Une session Claude Code et ce qu'elle fait, alimentée par les hooks du plugin."""

    __tablename__ = "work_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(String(100), unique=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), index=True, nullable=True)
    folder: Mapped[str] = mapped_column(String(300), default="")
    state: Mapped[str] = mapped_column(String(16))  # actif, attente ou fini
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ChatMessage(Base):
    """Un message du chat de l'interface. Sans projet : le fil « nouveau projet »."""

    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id"), index=True, nullable=True)
    role: Mapped[str] = mapped_column(String(16))  # "user" ou "assistant"
    content: Mapped[str] = mapped_column(Text)
    # Proposition de projet affichée sous la réponse : nom, description, resume.
    proposal: Mapped[dict | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    # Images jointes par l'humain : [{"media_type": "image/jpeg", "data": base64}], réduites par l'interface.
    # Une image extraite d'une vidéo porte aussi "video" (nom), "t" et "duree" (secondes).
    images: Mapped[list | None] = mapped_column(JSON(none_as_null=True), nullable=True)
    # Mission lancée par cette réponse de Claude, à la demande de l'humain.
    mission_id: Mapped[int | None] = mapped_column(ForeignKey("missions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    mission: Mapped["Mission | None"] = relationship()


class AgentRun(Base):
    """Journal d'activité des agents, alimenté par le hook SubagentStop du plugin."""

    __tablename__ = "agent_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_type: Mapped[str] = mapped_column(String(100), default="")
    session_id: Mapped[str] = mapped_column(String(100), default="")
    cwd: Mapped[str] = mapped_column(String(300), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Mission(Base):
    """Un travail confié à Claude Code, exécuté sans fenêtre par l'exécutant du PC fixe."""

    __tablename__ = "missions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    instructions: Mapped[str] = mapped_column(Text, default="")
    profile: Mapped[str] = mapped_column(String(16), default="docs")  # docs ou code
    status: Mapped[str] = mapped_column(String(16), default="en_file", index=True)
    created_by: Mapped[str] = mapped_column(String(16), default="humain")  # humain ou auto
    reason: Mapped[str] = mapped_column(String(300), default="")
    activity: Mapped[str] = mapped_column(Text, default="")  # dernière chose faite, en direct
    result: Mapped[str] = mapped_column(Text, default="")
    session_id: Mapped[str] = mapped_column(String(100), default="")
    cancel_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped[Project] = relationship()


class RunnerStatus(Base):
    """Dernier signe de vie de l'exécutant (une seule ligne)."""

    __tablename__ = "runner_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    host: Mapped[str] = mapped_column(String(100), default="")
    mission_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
