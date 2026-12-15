# Les missions peuvent fusionner une PR

**Date :** 15/12/2026

## Constat

Une mission ne pouvait pas fusionner une PR : `gh pr merge` n'était pas autorisé par l'exécutant, et l'humain devait le faire.

## Changement appliqué au studio

- **Exécutant (`runner/runner.py`) :** `gh pr merge` est autorisé dans le profil code, pour tous les projets. `gh pr merge --admin`, qui contourne les protections de la branche, est refusé.
- **Consignes des missions (`control-tower/app/missions.py`) :** fusionner vers `main` suit la même règle que pousser sur `main` : seulement si l'humain l'a demandé dans la tour (jalon `mise_en_prod` validé ou réponse à une demande). C'est une consigne, pas un blocage technique.
- **À savoir :** sur ArchivizAI, tout ce qui arrive sur `main` part en production.
- **Pour l'appliquer :** relancer l'exécutant (`runner\start-runner.cmd`) quand aucune mission ne tourne.
