# Jalons lisibles sur téléphone

## Ce qui change

- Le résumé d'un jalon s'affiche maintenant en Markdown dans la tour : titres, gras, listes, citations et tableaux. Avant, il était affiché en texte brut (astérisques et barres verticales visibles).
- Les tableaux défilent horizontalement dans leur cadre sur téléphone, sans élargir la page.
- Les réponses du chat utilisent le même rendu, tableaux compris.
- L'outil MCP `demander_validation` indique aux agents d'écrire le résumé en Markdown, avec de petits tableaux de 2 à 4 colonnes.

## Pour les agents

Un résumé de jalon se lit sur un écran étroit : mettre le verdict en **gras** en première ligne, préférer les listes aux longs paragraphes, et garder les tableaux étroits (2 à 4 colonnes, cellules courtes).

## Technique

- Composant partagé `Rich` dans `control-tower/frontend/src/components.jsx` (`react-markdown` + `remark-gfm`, images refusées, liens dans un nouvel onglet).
- Styles communs sous la classe `.md` dans `styles.css`.
