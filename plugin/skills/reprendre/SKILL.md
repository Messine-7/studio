---
name: reprendre
description: Relit dans la tour de contrôle les décisions de l'humain sur les jalons d'un projet LOUK et reprend le travail là où il s'était arrêté. À utiliser en début de session ou quand l'humain dit avoir validé ou refusé un jalon.
---

1. `lire_projet` sur le projet courant (ou `lister_projets` si aucun n'est évident).
2. Pour chaque jalon récemment décidé :
   - **validé** : applique la suite prévue (après `go_no_go` → `/louk-studio:plan-produit` ; après `stack` → usine, V2), `changer_phase` si besoin, en tenant compte du commentaire ;
   - **refusé** : lis le commentaire, corrige les livrables concernés avec les agents compétents, puis redemande la validation avec un nouveau résumé qui dit ce qui a changé.
3. Pour chaque fonctionnalité dont le champ `observations` est rempli (remarques de l'humain, aussi tracées dans les décisions) : tiens-en compte dans le backlog et les prochains livrables ; une fonctionnalité `refusee` ne se repropose pas sans élément nouveau.
4. Lis les `demandes` : celles traitées depuis la dernière fois (réponse dans `answer`) orientent la suite ; s'il en reste d'ouvertes, ne fais rien qui en dépend.
   Partout où un jalon, une demande ou une fonctionnalité a des `pieces_jointes` (captures, PDF, notes jointes par l'humain à son commentaire), lis chacune avec `lire_piece_jointe` avant d'agir : elles font partie de sa réponse.
5. S'il reste des jalons `en_attente`, ne fais rien qui en dépend : dis à l'humain lesquels l'attendent.
6. Toute nouvelle action ou question pour l'humain : `demander_a_l_humain`.
7. Applique `journal-second-brain` si un jalon a été décidé depuis la dernière fois.
