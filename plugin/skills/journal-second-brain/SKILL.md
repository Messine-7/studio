---
name: journal-second-brain
description: Met à jour directement le second brain Obsidian de l'humain (LLM Wiki) avec l'avancement d'un projet LOUK, à chaque jalon demandé ou décidé - source archivée, fiche source, page projet, pages liées, index, log.
---

Le second brain de l'humain est un coffre Obsidian tenu selon le pattern LLM Wiki : `G:\Mon Drive\second-brain\` (sous WSL : `/mnt/g/Mon Drive/second-brain/`). Le studio y écrit **directement**, en appliquant lui-même les règles du coffre. Si le dossier est introuvable (lecteur Google Drive pas monté), saute cette étape et signale-le à l'humain.

**Ne dépose jamais rien dans `raw/inbox/`** : ce dossier est réservé aux fichiers que l'humain y met lui-même, sans passer par Claude.

## 1. Lire les règles du coffre
- Lis `CLAUDE.md` à la racine du coffre : il fait foi (arborescence, règles d'or, frontmatter, conventions). En cas d'écart avec ce skill, suis `CLAUDE.md`.
- Lis `wiki/index.md` pour connaître les pages existantes et leurs alias, et `templates/` pour les modèles.

## 2. Écrire la source
Crée dans `raw/archive/` le fichier `AAAA-MM-JJ Journal projet <Nom> (<jalon>).md`. Une fois écrit, il ne sera plus jamais modifié (règle d'or n° 1) : pour corriger, écris une nouvelle source.

```markdown
---
source_type: journal-projet
projet: <Nom>
date: "AAAA-MM-JJ"
---
# Journal — Projet <Nom> (<jalon>)

Écrit par le directeur de studio LOUK le AAAA-MM-JJ. Ce qui est supposé est marqué comme tel.

## Ce que j'ai fait
- <livrables produits, avec leur chemin dans le dépôt du projet>

## Ce qui a marché / ce qui a bloqué
- <constats principaux, chacun relié à son livrable>

## Décisions prises
- <décisions de l'humain sur les jalons, avec son commentaire ; « aucune » sinon>

## Prochaine étape
- <ce qui attend, et qui attend quoi>
```

## 3. Intégrer dans le wiki
1. **Fiche source** : `wiki/sources/Journal projet <Nom> (<jalon>).md`, depuis `templates/source.md` (`source_type: journal-projet`, `auteur: directeur de studio LOUK`, `raw` qui pointe vers le fichier de `raw/archive/`).
2. **Page projet** `wiki/projets/Projet <Nom>.md` : mets à jour l'état actuel (cases à cocher), les décisions datées, les problèmes et solutions, les pistes ; ajoute la fiche dans `sources:` et change `updated:`. Crée la page depuis `templates/projet.md` si elle n'existe pas.
3. **Pages liées** : pour chaque concept, outil ou acteur important du journal, mets à jour sa page (info sourcée, `sources:`, `updated:`) ou crée-la si la notion est centrale ; une notion secondaire reçoit juste un lien. Relie aussi la page projet au [[Projet Studio LOUK]].
4. **Règles** : chaque fait renvoie à sa fiche source ; ce qui vient de connaissances générales est marqué `(connaissance générale, à confirmer)` ; une contradiction donne un callout `> [!warning] Contradiction` citant les deux sources, sans effacer l'ancienne version ; pas de page orpheline ; une notion = une page.

## 4. Index, log, vue d'ensemble
- `wiki/index.md` : ajoute ou mets à jour la ligne de chaque page créée ou modifiée (ordre alphabétique dans chaque section).
- `wiki/log.md` : ajoute en bas une entrée `## [AAAA-MM-JJ] ingest | Journal projet <Nom> (<jalon>)` avec la source, les pages créées, les pages modifiées, les contradictions et les questions ouvertes.
- `wiki/overview.md` : mets à jour la ligne du projet si son état a changé.

## 5. Vérifier
Frontmatter présent sur chaque page touchée, index à jour, liens sans faute, rien dans `raw/inbox/`. Dis à l'humain en une phrase quelles pages ont été créées ou modifiées.
