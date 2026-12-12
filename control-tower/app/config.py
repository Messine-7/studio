"""Réglages de la tour de contrôle, lus dans l'environnement (ou un fichier .env)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="TOWER_", extra="ignore")

    # Base PostgreSQL du studio (port 5435 sur le PC fixe, voir docker-compose.yml).
    database_url: str = "postgresql+psycopg://louk:louk@localhost:5435/louk_tower"
    # Jeton exigé pour valider ou refuser un jalon depuis l'interface.
    # Vide = pas de contrôle (déconseillé hors du PC fixe).
    admin_token: str = ""
    # Clé API Claude du chat de l'interface. Vide = chat désactivé.
    anthropic_api_key: str = ""
    # Jeton de l'exécutant du PC fixe (runner/), qui vient chercher les missions. Vide = missions désactivées.
    runner_token: str = ""
    # Relancer le directeur automatiquement après chaque décision sur un jalon.
    auto_resume: bool = True
    # Noms d'hôte acceptés par le serveur MCP (protection contre le DNS rebinding).
    mcp_allowed_hosts: str = "localhost:*,127.0.0.1:*"


settings = Settings()
