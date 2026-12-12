---
name: design-louk
description: Règles de design des applis du studio LOUK. À appliquer avant de créer, refaire ou relire une interface (écran d'appli, tableau de bord, site vitrine, page d'accueil, composant, animation) ; choisit le bon skill de design du plugin.
---

Aucune interface LOUK ne se code sans être passée par un de ces skills, tous inclus dans le plugin :

| Ce que tu fais | Skill qui mène |
| --- | --- |
| Écran d'appli, tableau de bord, formulaire, outil | `louk-studio:impeccable`, avec ses références `mode-operate.md` et `craft-floor.md` |
| Page d'accueil, site vitrine, page de vente | `louk-studio:design-taste-frontend` |
| Direction visuelle d'une nouvelle appli (palette, typo, mise en page propres au sujet) | `louk-studio:frontend-design` (Anthropic) |
| Boutons, transitions, finitions d'un composant | `louk-studio:emil-design-eng` |
| Plusieurs éléments animés ensemble | `louk-studio:choreograph` |

Un seul skill mène chaque page. En cas de conflit : la demande de l'humain, puis la charte du projet, puis le skill qui mène.

## Deux contrôles avant de livrer, quel que soit le skill qui mène
1. **UX** : `louk-studio:ui-ux-pro-max`, sa table de priorités puis `references/quick-reference.md` sections 1 à 5 (accessibilité, tactile, performance, style, mise en page) ; `references/pro-rules.md` pour une interface pensée pour le téléphone.
2. **Revue du code** : `louk-studio:web-design-guidelines` sur les fichiers modifiés, au format `fichier:ligne`. Corrige chaque point, ou note pourquoi il ne s'applique pas (ex. : la règle « Title Case » ne vaut pas pour une interface en français, qui garde la majuscule en début de phrase seulement).

## Limites de ces copies
- Les scripts et kits des skills (`impeccable/scripts`, `design-taste-frontend/scripts` et `assets`, `ui-ux-pro-max/scripts` et `data`) ne sont **pas** inclus. Ne les cherche pas et ne les lance pas : applique les règles écrites. La `GATE` de `design-taste-frontend` n'est donc jamais passée, et `ui-ux-pro-max` ne fournit ni `--design-system` ni recherche par domaine ; ne prétends pas le contraire.
- Vérifie plutôt toi-même par des captures d'écran : 1440 et 390 px, thèmes clair et sombre si l'appli les gère.

## Minimum pour toute appli LOUK
- Interface en français, utilisable sur iPhone : aucun défilement horizontal de la page, cibles tactiles de 44 px, champs en 16 px, marges `safe-area`.
- Couleurs en variables CSS ; une couleur d'accent, et des couleurs d'état qui ne servent qu'aux états. Contraste du texte d'au moins 4,5:1 dans les deux thèmes.
- Police hébergée avec l'appli, icônes d'une seule bibliothèque (pas d'emoji).
- États prévus : chargement, vide, erreur, désactivé, focus clavier visible ; `prefers-reduced-motion` respecté ; jamais `transition: all`.
- Texte long écrit par un agent (résumé, description) : rendu en Markdown, tableaux défilant dans leur cadre.
- Typographie française : `…` et non `...`, guillemets « », espace insécable avant `:` `?` `!` quand c'est possible.
- Exemple de référence : `control-tower/frontend/` du dépôt studio.
