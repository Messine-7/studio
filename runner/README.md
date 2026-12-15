# Exécutant LOUK

Petit programme qui tourne sur le PC fixe, **côté Windows**, là où Claude Code est installé et connecté à ton abonnement. Toutes les 10 secondes, il demande à la tour de contrôle s'il y a une mission ; s'il y en a une, il lance Claude Code sans fenêtre (`claude -p`) dans le dossier du projet, envoie à la tour ce que Claude fait, puis le compte rendu.

Les missions viennent :
- du bouton **Lancer une mission** d'un projet, dans la tour ;
- du **chat d'un projet**, quand tu y demandes une modification ;
- **automatiquement** après chaque décision sur un jalon : une mission « Reprendre » relance le directeur, qui tient compte de ta décision et de ton commentaire.

Il fait aussi **répondre Claude au chat de la tour**, en parallèle des missions : il attend les questions en continu, lance `claude -p` sans outils, sans MCP ni plugins, depuis un dossier vide et sans garder la session, puis renvoie la réponse au fil de l'eau. C'est ton abonnement qui est utilisé, pas une clé API. Si l'exécutant est arrêté, le chat le dit. Réglages facultatifs dans `config.json` : `chat_model` (`opus` par défaut), `chat_effort` (`medium`) et `chat_max_seconds` (540).

## Installation (une fois)

1. Dans `control-tower/.env`, ajoute un jeton aléatoire, puis relance la tour :
   ```
   TOWER_RUNNER_TOKEN=<une longue valeur aléatoire>
   ```
   `docker compose up -d` dans `control-tower/`.
2. Dans ce dossier, copie `config.example.json` en `config.json` et mets la même valeur dans `runner_token`.
3. Vérifie : double-clic sur `start-runner.cmd`… ou, dans un terminal : `start-runner.cmd --check`. Il doit dire « Claude Code : … » et « Tour de contrôle joignable ».
4. Pour qu'il démarre avec Windows : double-clic sur `installer-demarrage.cmd` (raccourci réduit dans le dossier Démarrage).

Python 3.10+ ou `uv` suffit : aucune dépendance.

## Ce que Claude peut faire pendant une mission

Personne n'est là pour dire oui : tout ce qui n'est pas autorisé est refusé, et le compte rendu liste les actions refusées.

| Profil | Autorisé |
| --- | --- |
| docs (par défaut) | lire et écrire dans le projet et le second brain, recherche web, agents et skills du studio, outils de la tour, `python`, `uv run`, `git status/log/diff/add/commit` |
| code (missions libres « peut modifier le code ») | en plus : `npm`, `node`, `pytest`, `uv`, `pip`, `docker` (dans WSL), branches git, `git push`, `gh` (suivre les déploiements, créer et fusionner une PR). Vers `main`, seulement si tu l'as demandé dans la tour |
| jamais | push forcé, `gh pr merge --admin`, `ssh`, `scp`, `rsync`, `rm -rf`, `git reset --hard`, `docker compose down -v`, lecture des `.env` |

Une seule mission à la fois. Une mission attend si tu as une session Claude Code ouverte sur le même projet. Elle est arrêtée au bout de 2 heures (`max_minutes`).

## Dépannage
- Journal : `runner.log` dans ce dossier.
- « Tour injoignable » : la tour tourne-t-elle (`docker compose ps`) ?
- Mission en échec « Dossier introuvable » : corrige le dossier du projet dans la tour (chemin Windows, par ex. `D:\DATA\2025-11-24_archivizai\archivizai`).
