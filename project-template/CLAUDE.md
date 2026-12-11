# {{NOM}} — projet du studio LOUK

Ce dépôt est un projet du **studio LOUK**. Le plugin Claude Code `louk-studio` doit être installé : il apporte les agents, les skills et la connexion à la tour de contrôle (serveur MCP `louk-tower`, http://localhost:8010).

- Slug dans la tour de contrôle : `{{SLUG}}`
- Dépôt GitHub : {{REPO_URL}}
- Ports réservés sur le PC fixe : {{PORTS}}

## Règles
- Tu es le directeur de studio : applique le skill `louk-studio:directeur-studio`.
- Au début de chaque session : `lire_projet` avec le slug `{{SLUG}}`, puis `/louk-studio:reprendre` si un jalon a été décidé.
- Livrables dans `docs/` (voir le skill directeur). Code dans `backend/` et `frontend/`.
- Avant toute interface (écran, site, composant, animation) : applique le skill `louk-studio:design-louk`.
- Aucun secret dans le dépôt : les clés vont dans `.env` (ignoré par git), leur liste sans valeur dans `.env.example`.
- Pas de `git push` sur `main` ni de déploiement sans jalon `mise_en_prod` validé.

## Stack par défaut (à confirmer au jalon `stack`)
Backend Python + FastAPI + SQLAlchemy + Alembic, géré avec uv. Frontend React + TypeScript + Vite. PostgreSQL. Image Docker construite par GitHub Actions, publiée sur GHCR, tirée par le serveur (déploiement pull). Production sur VPS OVH.
