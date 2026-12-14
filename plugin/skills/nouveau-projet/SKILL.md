---
name: nouveau-projet
description: Démarre un projet du studio LOUK à partir d'une idée - crée le dossier depuis le modèle, la fiche idée et l'enregistrement dans la tour de contrôle.
disable-model-invocation: true
argument-hint: "<idée du projet en une phrase>"
---

Démarre un nouveau projet LOUK pour l'idée suivante : $ARGUMENTS

1. **Nom et slug.** Propose un nom court et un slug (minuscules, tirets). Si l'humain n'a pas donné de nom, choisis-en un provisoire et dis-le.
2. **Dossier.** Si tu n'es pas déjà dans le dossier du projet, crée-le à côté des autres projets de l'humain (convention : `D:\DATA\AAAA-MM-JJ_<slug>`), puis copies-y le contenu de `project-template/` du dépôt studio, puis renomme le dossier `github/` copié en `.github/` (GitHub Actions ne lit que ce nom). Remplace les `{{...}}` du `CLAUDE.md` copié. Initialise git.
3. **Tour de contrôle.** Regarde d'abord avec `lister_projets` si l'humain a déjà créé le projet depuis le chat de la tour : si oui, garde son slug, lis la décision « Cadrage de l'idée » avec `lire_projet`, ne le recrée pas, et note son dossier avec `definir_dossier`. Sinon, `creer_projet` avec le nom, une description d'une phrase, le chemin local et le `parcours` : `entreprise` (produit à vendre) ou `perso` (outil pour l'humain, présenté par lui sur LinkedIn) — demande-le s'il ne l'a pas dit. Puis `changer_phase` → `strategie` en parcours entreprise, `plan` en parcours perso.
4. **Fiche idée.** Lance l'agent `louk-studio:coach-idee` avec l'idée et tout ce que l'humain a dit.
5. **Suite.** Résume la fiche en 5 lignes, liste les hypothèses, et propose de lancer `/louk-studio:etude-strategique` (parcours entreprise) ou `/louk-studio:plan-produit` (parcours perso).
