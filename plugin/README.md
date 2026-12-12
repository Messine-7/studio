# Plugin louk-studio

Agents, skills et hooks du studio LOUK pour Claude Code. Il se connecte à la tour de contrôle (serveur MCP `louk-tower`, http://localhost:8010/mcp/), qui doit tourner sur la même machine.

- `agents/` : département Stratégie (V1).
- `skills/` : règles du directeur et commandes `/louk-studio:*`.
- `skills/design-louk` et les skills de design qu'il choisit : `impeccable` et `frontend-design` (Apache 2.0), `design-taste-frontend`, `emil-design-eng`, `choreograph`, `ui-ux-pro-max` et `web-design-guidelines` (MIT). Copies tierces, licence dans chaque dossier ; règles écrites seulement, sans scripts.
- `hooks/` + `scripts/` : journal des agents et état de Claude (au travail, en attente, arrêté) dans la tour, protection des fichiers `.env`. Les scripts tournent avec Node, déjà présent avec Claude Code.

Installation et usage : voir le README à la racine du dépôt studio.
