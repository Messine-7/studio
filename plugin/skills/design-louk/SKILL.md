---
name: design-louk
description: Règles de design des applis du studio LOUK. À appliquer avant de créer, refaire ou relire une interface (écran d'appli, tableau de bord, site vitrine, page d'accueil, composant, animation) ; choisit le bon skill de design du plugin.
---

Aucune interface LOUK ne se code sans être passée par un de ces skills, tous inclus dans le plugin :

| Ce que tu fais | Skill à lire en premier |
| --- | --- |
| Écran d'appli, tableau de bord, formulaire, outil | `louk-studio:impeccable`, avec ses références `mode-operate.md` et `craft-floor.md` |
| Page d'accueil, site vitrine, page de vente | `louk-studio:design-taste-frontend` |
| Boutons, transitions, finitions d'un composant | `louk-studio:emil-design-eng` |
| Plusieurs éléments animés ensemble | `louk-studio:choreograph` |

Un seul skill mène chaque page. En cas de conflit : la demande de l'humain, puis la charte du projet, puis le skill qui mène.

## Limites de ces copies
- Les scripts et kits des skills (`impeccable/scripts`, `design-taste-frontend/scripts` et `assets`) ne sont **pas** inclus. Ne les cherche pas et ne les lance pas : applique les règles écrites. La `GATE` de `design-taste-frontend` n'est donc jamais passée ; ne prétends pas le contraire.
- Vérifie plutôt toi-même par des captures d'écran : 1440 et 390 px, thèmes clair et sombre si l'appli les gère.

## Minimum pour toute appli LOUK
- Interface en français, utilisable sur iPhone : aucun défilement horizontal, cibles tactiles de 44 px, champs en 16 px, marges `safe-area`.
- Couleurs en variables CSS ; une couleur d'accent, et des couleurs d'état qui ne servent qu'aux états.
- Police hébergée avec l'appli, icônes d'une seule bibliothèque (pas d'emoji).
- États prévus : chargement, vide, erreur, désactivé, focus clavier ; `prefers-reduced-motion` respecté.
- Exemple de référence : `control-tower/frontend/` du dépôt studio.
