# 2026-12-14 Studio - parcours perso et entreprise

## Constat
Le RAG local, ajouté à la tour, est un outil pour l'usage de l'humain, pas un produit à vendre. Le cycle unique de la tour (idée → stratégie → plan → usine → croissance → exploitation) lui imposait une étude de marché et une phase marketing sans objet. L'humain le présente lui-même sur LinkedIn.

## Cause
La tour ne connaissait qu'un type de projet : le SaaS à commercialiser.

## Changement appliqué au studio
- Tour (`control-tower/app/models.py`, `services.py`, `db.py`, `api.py`, `mcp_server.py`) : champ `track` sur les projets, `entreprise` (par défaut, toutes les phases) ou `perso` (idée → plan → usine → exploitation). `changer_phase` refuse une phase absente du parcours ; outil MCP `changer_parcours` ; route `POST /api/projects/{slug}/track` (jeton admin). `creer_projet` prend `parcours`.
- Interface (`frontend/src/lib.js`, `components.jsx`, `ProjectView.jsx`, `styles.css`) : la route du projet n'affiche que les étapes de son parcours ; boutons « Parcours : Entreprise / Perso » en tête de la page du projet.
- Plugin 0.8.0 : `directeur-studio` (règle 10, parcours), `nouveau-projet` (demande le parcours, phase `plan` en perso), `plan-produit` (pas de go/no-go exigé en perso).
- Test : `test_parcours_perso_sans_strategie_ni_croissance`.
