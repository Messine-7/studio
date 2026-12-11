# Dépôt studio LOUK

Ce dépôt contient le studio lui-même (tour de contrôle, plugin, modèle de projet). Les applis du studio vivent dans leurs propres dépôts.

- Langue : français partout (code commenté en français, messages d'interface, documents).
- Tour de contrôle (`control-tower/`) : FastAPI, SQLAlchemy 2, PostgreSQL, serveur MCP (SDK `mcp` 2.x, classe `MCPServer`), interface React + Vite servie par l'API. Lancer les tests avec `uv run pytest -q` avant chaque commit.
- Règle intangible : aucun outil MCP ne valide ni ne refuse un jalon. Un test le vérifie (`test_aucun_outil_mcp_ne_valide_un_jalon`).
- Plugin (`plugin/`) : vérifier avec `claude plugin validate ./plugin` après chaque modification ; incrémenter `version` dans `plugin/.claude-plugin/plugin.json` à chaque changement publié.
- Ports réservés sur le PC fixe : 8010 et 5435 pour la tour ; noter ceux de chaque nouvelle appli dans la tour.
- Chaque changement de fonctionnement du studio donne une note dans `playbooks/`.
