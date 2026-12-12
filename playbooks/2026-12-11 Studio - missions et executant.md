# Missions et exécutant

**Constat**
- Après la validation du go/no-go d'ArchivizAI dans la tour, rien n'a avancé : le directeur s'était arrêté au jalon, et personne ne l'a relancé.
- La tour ne distinguait pas une session qui attend la prochaine demande d'une session fermée.

**Cause**
- La tour enregistrait les décisions mais ne pouvait rien déclencher : Claude Code ne tourne que sur le PC fixe, hors du conteneur de la tour.
- Le hook `Stop` (fin d'un tour de Claude) était traité comme la fin de la session.

**Changement appliqué au studio**
- Missions (`control-tower/app/missions.py`) : file tenue par la tour, une mission active par projet, une seule en cours à la fois. Bouton « Lancer une mission » sur chaque projet (reprendre, audit, étude, plan produit, mission libre avec ou sans droit de modifier le code).
- Relance automatique : après chaque décision sur un jalon, une mission « Reprendre » est mise en file avec le commentaire de l'humain (`TOWER_AUTO_RESUME`).
- Exécutant (`runner/`) : côté Windows, il prend les missions et lance `claude -p` dans le dossier du projet, avec des permissions fixées par profil (jamais de push ni de déploiement), envoie ce que Claude fait toutes les 10 s, et le compte rendu à la fin. Annulation depuis la tour.
- État d'un projet calculé par la tour : mission en cours, session active, attend ta réponse, attend ta validation, en file, session ouverte qui attend ta demande, échec, repos. Hook `Stop` → `pause` (session ouverte), `SessionEnd` → `fin`.
- Une mission attend si une session Claude Code ouverte à la main travaille sur le même projet.
