# Missions autonomes : permissions communes à tous les projets

**Date :** 13/12/2026

## Problème

Sur archivizai, 8 missions sur 9 ont été bloquées par des refus de commandes (npm, Docker, git). Claude demandait alors à l'humain de pousser, d'installer les dépendances, de modifier `.claude/settings.local.json` ou de configurer Docker. L'humain devait donc aller sur le PC fixe.

Il y avait deux causes :

- **Profil des reprises automatiques.** Les missions « Reprendre » relancées après une décision ou une demande partaient avec le profil `docs`, qui n'autorise que la lecture et l'écriture de fichiers et des commits.
- **Profil `code` trop étroit.** Le push, `git merge`, `git checkout` et Docker en dehors de quelques sous-commandes étaient refusés, ainsi que `cd`, `cat`, etc.

## Changement

- **Profil par défaut selon le type de mission.** `reprendre` et `libre` sont en `code` ; `audit`, `etude` et `plan` restent en `docs`. Pour une mission libre, on peut encore décocher l'accès au code.
- **Permissions de l'exécutant (`runner/runner.py`) communes à tous les projets.** Il n'y a plus rien à régler dans le `settings.local.json` d'une appli.
  - **Lecture**, pour tous les profils : `cd`, `cat`, `head`, `grep`, `find`, `git show`, `git rev-parse`…
  - **Profil code :** npm, npx, node, pnpm, yarn, uv, pip, pytest, `curl` vers localhost, git checkout, switch, merge, fetch, pull, stash, tag et **push**, `wsl docker *` et `docker *`.
  - **Toujours refusé :** push forcé ou suppression de branche distante, `git reset --hard`, `git clean`, `git rebase`, `rm -r`, ssh, scp, rsync, effacement des volumes Docker (`down -v`, `volume rm`, `prune`), lecture des `.env`.
- **Règles des missions et skill `directeur-studio` (plugin 0.7.0).**
  - Claude installe, builde, teste, fusionne et pousse sa branche lui-même.
  - Il ne pousse sur `main` (déploiement) que si l'humain l'a demandé dans la tour : jalon `mise_en_prod` validé, ou réponse à une demande.
  - Il ne demande jamais de modifier `settings.local.json`. Docker passe par WSL et marche sans sudo.
- **Commandes refusées dans le compte rendu.** Le compte rendu de mission liste désormais les commandes exactes qui ont été refusées. On voit depuis la tour quoi ajouter à l'exécutant.

## À retenir

Une permission manque ? On l'ajoute dans `runner/runner.py`, pas dans le projet, puis on redémarre l'exécutant : il lit ses permissions au démarrage.

## Ajout : GitHub en lecture et PR (13/12/2026)

Une mission d'archivizai n'a pas pu vérifier son déploiement : la commande `gh run list` lui a été refusée. Le profil code autorise désormais :

- **Suivi des déploiements :** `gh run list`, `gh run view`, `gh run watch`, `gh workflow list` et `gh workflow view`.
- **Pull requests :** `gh pr list`, `view`, `checks`, `diff`, `status` et `create`.
- **Divers :** `gh repo view`, `gh auth status`.

Ni fusion, ni suppression, ni réglage du dépôt. L'exécutant ajoute aussi `C:\Program Files\GitHub CLI` au PATH des missions, au cas où il aurait démarré avant l'installation de `gh`.
