---
name: plan-produit
description: Après un jalon go/no-go validé (ou directement pour un projet perso), fait produire le PRD et le backlog priorisé du projet LOUK courant par le Product Owner.
disable-model-invocation: true
---

1. `lire_projet` : vérifie qu'un jalon `go_no_go` est **validé**. Sinon, arrête-toi et dis ce qui manque. Exception : un projet au parcours `perso` n'a pas de go/no-go ; pars de la fiche idée et de ce que l'humain a dit.
2. Lis le commentaire de l'humain sur ce jalon : il s'impose au plan.
3. `changer_phase` → `plan`.
4. Lance `louk-studio:product-owner` avec le chemin du projet, la synthèse stratégique et le commentaire de l'humain.
5. Résume le premier lot proposé (stories, tailles) et rappelle que le prochain jalon est `stack`, préparé par l'architecte à partir de la V2 du studio.
