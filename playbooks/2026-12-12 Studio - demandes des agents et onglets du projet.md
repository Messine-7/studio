# Demandes des agents et onglets du projet

**Constat**
- Après le jalon n° 3 d'ArchivizAI, ce que l'humain devait faire (vérifier `SECRET_KEY`, plafond Google, fusionner et pousser) et deux questions bloquantes n'existaient que dans le compte rendu de mission. Rien ne les mettait en avant dans la tour.
- Sur téléphone, la page projet était une longue colonne de blocs.

**Changements**
- Nouvel objet de la tour, la **demande** (table `demandes`) : une action que l'humain doit faire lui-même, ou une question. Les agents la créent avec l'outil MCP `demander_a_l_humain` (une demande par appel). Elle ne valide rien : les jalons restent réservés à `demander_validation`.
- Dans la tour, les demandes ouvertes s'affichent **en tête du projet, au-dessus des onglets**, et sur la page « À valider ». Une action se ferme par « C'est fait » (remarque facultative), une question par une réponse écrite ; « Plus d'actualité » retire une demande. Chaque fermeture est tracée dans les décisions.
- Quand la dernière demande ouverte d'un projet est traitée, une mission « Reprendre » part automatiquement avec les réponses.
- Nouvel état de projet `demande` : « Attend une action ou une réponse de ta part ».
- Page projet en **onglets au même niveau** (Jalons, Fonctionnalités, Bugs, Missions, Livrables, Décisions) : on glisse de l'un à l'autre au doigt, ou on touche l'onglet. Barre d'onglets collée en haut, onglet noté dans l'adresse.
- Missions sans fenêtre, `directeur-studio` et `reprendre` : toute action ou question pour l'humain passe par `demander_a_l_humain`, jamais seulement par le compte rendu (plugin 0.6.0).

## Page « À valider » : demandes regroupées par projet

Pour ne pas surcharger la page, les demandes ouvertes y sont regroupées par projet, dans un bloc repliable. Ce bloc affiche le nom du projet et le nombre d'actions et de questions. On le déplie pour traiter les demandes sur place, ou on ouvre le projet. Dans le projet, les demandes restent dépliées au-dessus des onglets.
