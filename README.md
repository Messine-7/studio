# LOUK — studio agentique

Une agence dev + marketing simulée par des agents Claude Code, qui sert de socle à toutes les applis du studio LOUK. Toi, tu décides aux jalons ; les agents font le reste. Plan complet : le blueprint « Studio agentique — Blueprint du système ».

## Ce que contient la V1

| Dossier | Rôle |
| --- | --- |
| `control-tower/` | Tour de contrôle : API FastAPI + PostgreSQL, serveur MCP pour les agents, interface web (PC fixe et iPhone) |
| `plugin/` | Plugin Claude Code `louk-studio` : 7 agents du département Stratégie, skills du directeur, hooks |
| `project-template/` | Modèle de dépôt pour chaque nouvelle appli (CLAUDE.md, docs/, CI GitHub Actions) |
| `runner/` | Exécutant du PC fixe : prend les missions de la tour et les lance avec Claude Code (`claude -p`) |
| `playbooks/` | Retours d'expérience entre projets |
| `.claude-plugin/marketplace.json` | Marketplace locale pour installer le plugin |

Agents de la V1 : `coach-idee`, `avocat-du-diable`, `veilleur-marche`, `analyste-marche`, `analyste-finance`, `juriste-rgpd`, `product-owner`. Le directeur, c'est la session Claude Code principale (skill `directeur-studio`).

## Installation sur le PC fixe

### 0. Une fois : finir la mise en place du dépôt

Le dossier a été déposé sans historique git, et les outils distants n'ont pas le droit d'écrire dans `.github/`. Dans `D:\DATA\2026-12-11_studio` :

```bash
Remove-Item -Recurse -Force _git-partiel-a-supprimer, _venv-a-supprimer   # restes de l'installation à distance
ren github .github                             # active la CI du studio
git init -b main
git remote add origin https://github.com/Messine-7/studio.git
git pull origin main                           # récupère la LICENSE
git add . && git commit -m "Studio LOUK V1 : tour de contrôle, plugin Stratégie, modèle de projet"
git push -u origin main
```

### 1. Lancer la tour de contrôle (Docker dans WSL)

```bash
cd control-tower
cp .env.example .env        # puis change les valeurs
docker compose up -d --build
```

- Interface : http://localhost:8010 (saisis ton `TOWER_ADMIN_TOKEN` dans Réglages pour pouvoir valider).
- Chat avec Claude : il répond avec ton abonnement Claude, par l'exécutant du PC fixe (voir 1 bis), sans clé API. Une clé dans `TOWER_ANTHROPIC_API_KEY` (facturée à l'usage) le ferait passer par l'API à la place. Dans le chat d'un projet, une demande de modification lance directement une mission ; son avancement et son compte rendu s'affichent dans la conversation.
- Depuis l'iPhone : lance une fois `tailscale serve --bg --set-path=/tower http://127.0.0.1:8010` sur le PC, puis ouvre https://<nom-complet-tailscale-du-pc>/tower (la racine reste au RAG local).
- Ports : 8010 (API, MCP, interface) et 5435 (base, local uniquement), choisis pour ne pas gêner le RAG local (8000, 5433) ni ArchivizAI en dev (8001, 5434).

### 1 bis. Lancer l'exécutant (missions déclenchées depuis la tour)

1. Ajoute `TOWER_RUNNER_TOKEN=<valeur aléatoire>` dans `control-tower/.env`, puis `docker compose up -d`.
2. Dans `runner/`, copie `config.example.json` en `config.json` et mets la même valeur dans `runner_token`.
3. `runner\start-runner.cmd --check`, puis `runner\installer-demarrage.cmd` pour qu'il démarre avec Windows.

Après chaque décision sur un jalon, la tour met en file une mission « Reprendre » que l'exécutant lance tout seul. Détails : `runner/README.md`.

### 2. Installer le plugin dans Claude Code

```bash
claude plugin marketplace add D:\DATA\2026-12-11_studio
claude plugin install louk-studio@louk
```

Dans une session Claude Code, `/mcp` doit montrer `louk-tower` connecté (la tour doit tourner). Après une modification du plugin : `claude plugin update louk-studio@louk`, ou `/reload-plugins`.

### 3. Première mission : l'audit d'ArchivizAI

```bash
cd D:\DATA\2025-11-24_archivizai\archivizai
claude
```

Puis dans Claude Code : `/louk-studio:etude-strategique audit`. Les agents écrivent leurs livrables dans `docs/strategie/` du dépôt ArchivizAI, puis le directeur demande le jalon go/no-go. Tu le valides ou le refuses dans la tour de contrôle, puis `/louk-studio:reprendre`.

## Commandes du studio

| Commande | Effet |
| --- | --- |
| `/louk-studio:nouveau-projet <idée>` | Crée le projet depuis le modèle, la fiche idée, l'entrée dans la tour |
| `/louk-studio:etude-strategique [audit]` | Étude complète ou audit, jusqu'au jalon go/no-go |
| `/louk-studio:plan-produit` | PRD et backlog après un go validé |
| `/louk-studio:reprendre` | Relit tes décisions et reprend le travail |

## Garde-fous
- Aucun outil MCP ne permet aux agents de valider un jalon : seule l'interface le fait, avec ton jeton.
- Hook `PreToolUse` : refuse l'écriture d'un fichier `.env` et son ajout à git.
- Hooks de session : la tour affiche sur chaque projet si Claude travaille, attend ta réponse ou s'est arrêté.
- Hook `SubagentStop` : chaque fin de mission d'agent est journalisée dans la tour (« Activité récente »).
- Rien n'est publié, dépensé ni déployé sans jalon validé.

## Développer la tour de contrôle

```bash
cd control-tower
uv sync
uv run pytest -q                      # tests (SQLite en mémoire)
cd frontend && npm install && npm run dev   # interface sur http://localhost:5180
```

## Feuille de route
- **V1 (ici)** : tour de contrôle, directeur, département Stratégie.
- **V2** : Usine — architecte, devs, relecteur, QA, sécurité, DevOps.
- **V3** : Croissance — charte, contenus réseaux, SEO, plan pub, tracking.
- **V4** : Exploitation — veille planifiée, support, monitoring, tableau de bord revenus / utilisateurs / coûts / retour pub.
