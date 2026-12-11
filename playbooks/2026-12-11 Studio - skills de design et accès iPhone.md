# Skills de design et accès iPhone

**Constat**
- La tour de contrôle était fonctionnelle mais peu soignée, et chaque nouvelle appli risquait de repartir de la même base.
- La tour servait n'importe quel fichier du conteneur via une URL contenant `..` ou un chemin absolu.
- Le port 8010 n'est pas joignable par l'adresse Tailscale du PC, car Docker tourne dans WSL.

**Cause**
- Les skills de design n'existaient que dans le dépôt ArchivizAI.
- La route de l'interface ne vérifiait pas que le fichier demandé restait dans `frontend/dist`.

**Changement appliqué au studio**
- Skills `impeccable`, `design-taste-frontend`, `emil-design-eng` et `choreograph` copiés dans `plugin/skills/`, sans leurs scripts (absents d'ArchivizAI). `plugin/skills/design-louk/SKILL.md` dit lequel utiliser.
- Règle ajoutée dans `plugin/skills/directeur-studio/SKILL.md` et `project-template/CLAUDE.md`.
- Interface refaite dans `control-tower/frontend/`.
- Faille corrigée dans `control-tower/app/main.py` (`safe_file`), avec un test. À reprendre dans toute appli qui sert son interface par l'API.
- `control-tower/.dockerignore` : les `node_modules` de Windows n'entrent plus dans l'image.
- Accès iPhone : `tailscale serve --bg --set-path=/tower http://127.0.0.1:8010` ; les chemins de l'interface sont relatifs (`base: "./"` dans `vite.config.js`).
