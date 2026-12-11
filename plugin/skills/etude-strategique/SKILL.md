---
name: etude-strategique
description: Lance le département Stratégie du studio LOUK sur le projet courant - étude complète pour une nouvelle idée, ou audit pour un produit existant - puis demande le jalon go/no-go.
disable-model-invocation: true
argument-hint: "[audit] [précisions]"
---

Lance l'étude stratégique du projet courant. Mode : `audit` si `$ARGUMENTS` contient « audit » ou si le dossier contient déjà une application, sinon `nouvelle idée`. Précisions de l'humain : $ARGUMENTS

## 1. Préparer
- `lire_projet` pour l'état du projet ; s'il n'est pas dans la tour, `creer_projet`.
- Mode audit : lis le README, le code (structure, stack, modèles de données, appels d'API externes, offres et prix affichés), l'historique git récent et les notes existantes. Écris ou mets à jour `docs/00-fiche-idee.md` via l'agent `louk-studio:coach-idee` (il décrit le produit tel qu'il est, pas un nouveau produit).
- Mode nouvelle idée : la fiche idée doit exister, sinon lance d'abord `louk-studio:coach-idee`.

## 2. Analyser en parallèle
Lance **en même temps**, chacun avec le chemin du projet et la fiche idée :
- `louk-studio:veilleur-marche` → `docs/strategie/benchmark.md`
- `louk-studio:analyste-marche` → `docs/strategie/marche.md`
- `louk-studio:analyste-finance` → `docs/strategie/business-model.md` (mode audit : à partir des prix et des coûts réels du code et des notes)
- `louk-studio:juriste-rgpd` → `docs/strategie/conformite.md`

Puis lance `louk-studio:avocat-du-diable`, qui lit les quatre livrables et produit `docs/strategie/risques.md`.

## 3. Synthétiser
Écris toi-même `docs/strategie/synthese.md` (une page) :
- verdict proposé : go, go avec conditions, ou no-go ;
- les 5 constats qui comptent, avec le livrable d'où ils viennent ;
- les conditions et critères d'abandon retenus ;
- mode audit : les 5 premiers chantiers, classés par priorité ;
- les questions que seul l'humain peut trancher.

Dépose la synthèse (`deposer_livrable`, agent : `directeur`).

## 4. Demander le jalon
`demander_validation` avec `type_jalon` = `go_no_go`, un titre clair, un résumé de 10 lignes maximum (verdict, constats clés, conditions, questions) et la liste des 6 livrables. Applique `journal-second-brain`. **Arrête-toi** et dis à l'humain que la décision l'attend dans la tour de contrôle.
