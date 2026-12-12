# Observations, reprise après décision et skills UI/UX

**Constat (12/12/2026)**
- Le jalon « mise en prod » d'ArchivizAI a été validé à 12 h 05 ; ensuite, rien. La tour affichait « Au repos » : impossible de savoir si Claude travaillait ou attendait.
- Les fonctionnalités proposées ne pouvaient qu'être acceptées ou refusées, sans remarque, et leur description était coupée à deux lignes.

**Causes**
- L'exécutant du PC fixe n'avait jamais été configuré : pas de `TOWER_RUNNER_TOKEN` dans `control-tower/.env`, pas de `runner/config.json`. Personne ne pouvait prendre une mission.
- Aucune mission « Reprendre » n'a été créée à 12 h 05 : la tour qui tournait datait sans doute d'avant le code des missions.
- La tour ne distinguait pas « au repos » de « ta décision n'a été reprise par personne ».

**Changements**
- Exécutant : jeton créé dans `control-tower/.env` et `runner/config.json` (fichiers non versionnés) ; `start-runner.cmd --check` répond « jeton accepté ». Reste à le lancer, puis `installer-demarrage.cmd` pour qu'il démarre avec Windows.
- Nouvel état de projet `relance` : un jalon a été décidé et aucune mission ni session Claude Code n'a suivi. La tour dit quoi faire (« Reprendre après ta décision ») et si l'exécutant est arrêté.
- Page « À valider » : avertissement quand l'exécutant est arrêté.
- Fonctionnalités : champ `observations` écrit par l'humain dans la tour (API `POST /api/features/{id}/observations`, réservée à l'humain), tracé dans les décisions, lu par les agents dans `lire_projet`. Le tri reste modifiable (« Accepter finalement », « Refuser finalement »). Le skill `reprendre` en tient compte (plugin 0.5.0).
- Base : `init_db` ajoute les colonnes manquantes (`ADDED_COLUMNS` dans `app/db.py`) en attendant Alembic.
- Textes longs (livrables, décisions, fonctionnalités) : « Lire la suite » au lieu d'une coupure définitive.

**Skills UI/UX ajoutés au plugin** (les plus installés fin 2026, à côté d'Impeccable et taste-skill déjà présents)
- `frontend-design` (Anthropic) : direction visuelle d'une nouvelle appli.
- `ui-ux-pro-max` : priorités et règles UX (accessibilité, tactile, mise en page) ; règles écrites seulement, sans ses scripts ni sa base CSV.
- `web-design-guidelines` (Vercel) : revue du code au format `fichier:ligne`.
- `design-louk` impose les deux derniers comme contrôles avant toute livraison d'interface.
- Appliqués à la tour : lien « Aller au contenu », cibles tactiles de 44 px sur les volets repliables, surbrillance de tap iOS retirée, ligne de l'exécutant qui ne se casse plus sur téléphone.

**Déploiement de la tour** : après une modification, `docker compose up -d --build --force-recreate api` ; sans `--force-recreate`, l'ancien processus a continué de tourner une fois.

**Missions de test en local (ajout du 12/12, après-midi)**
- Sur le PC fixe, Docker n'existe que dans WSL : les missions « code » ont droit à `wsl docker compose build/run/ps/logs` (jamais `down`).
- Les ports 5433 et 8000 sont déjà pris par le RAG local. Une appli qui veut être testée par une mission fournit un `docker-compose.test.yml` (projet séparé, `ports: !reset []`) ; seule la commande `wsl docker compose -f docker-compose.yml -f docker-compose.test.yml …` est autorisée pour lui. Premier cas : ArchivizAI.
- Après une modification de `runner/runner.py`, relancer l'exécutant : les autorisations sont lues au démarrage.
