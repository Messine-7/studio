# Le chat de la tour réalise les demandes

**Date :** 15/12/2026

## Constat

Dans le chat d'un projet, Claude répondait aux demandes de modification par un prompt à coller dans Claude Code. L'humain veut que le travail soit fait directement, comme pour ArchivizAI.

## Cause

Le chat n'avait aucun moyen d'agir, et ses consignes lui disaient de renvoyer vers Claude Code. Sur ArchivizAI, le travail partait tout seul parce que les réponses aux demandes et les décisions sur les jalons créent une mission ; un message du chat n'en créait pas.

## Changement appliqué au studio

- **Une demande lance une mission (`control-tower/app/chat.py`) :** quand l'humain demande une action ou donne son accord, Claude termine sa réponse par une balise `<mission>consigne</mission>`. La tour la retire du texte affiché et crée une mission libre, profil code. Une question ne lance rien.
- **Ce que reçoit la mission :** la consigne de Claude, le dernier message de l'humain mot pour mot, et les images envoyées depuis la mission précédente du fil (au plus 4, lues avec `lire_piece_jointe`).
- **Suivi dans le fil :** sous la réponse, une carte montre l'état, l'activité en direct, un bouton « Arrêter », puis le compte rendu. Claude connaît ce compte rendu au message suivant.
- **Plusieurs demandes :** elles attendent leur tour. Une mission attend aussi qu'une session Claude Code ouverte sur le même projet soit finie.
- **Si la mission ne peut pas partir** (dossier du projet absent, consigne coupée), la réponse le dit.
- **Inchangé :** les jalons se valident seulement dans l'interface, et la mise en production passe toujours par un jalon. Le fil « Nouveau projet » ne lance pas de mission.
- **Base :** colonne `chat_messages.mission_id`, ajoutée au démarrage de la tour. L'exécutant n'a pas changé.
- **Tests :** `test_demande_dans_le_chat_lance_une_mission`, `test_chat_dit_quand_la_mission_ne_part_pas`.

## Correction du même jour : images vides dans le chat

Toute première image jointe au chat arrivait vide : « Le travail n'a pas pu être lancé. chat-1.jpeg : fichier vide ». `files.map(shrink)` passait le numéro de l'image comme taille maximale, donc 0 pixel pour la première, 1 pour la deuxième, etc. Les pièces jointes des jalons et des demandes n'étaient pas touchées.

- L'interface appelle `shrink` avec le fichier seul et signale une image qu'elle ne sait pas convertir.
- La tour refuse une image vide, et ignore celles déjà enregistrées dans un fil.
- Test : `test_image_vide_deja_enregistree_ne_bloque_pas_la_mission`.
