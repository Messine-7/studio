# Journal des agents limité aux agents du studio

**Date :** 12/12/2026

## Problème

La section « Dernières missions » de la tour affichait des lignes « Agent non identifié », avec du texte brut comme `<analysis>…`. Le hook `SubagentStop` enregistrait tous les sous-agents. Il prenait donc aussi ceux de Claude Code lui-même, comme le résumé de conversation ou une recherche, qui n'ont pas de nom. On en comptait 49 sur 60 entrées.

## Changement

- Le hook `log-agent-run.mjs` n'envoie plus que les agents `louk-studio:*` (plugin 0.6.1).
- La tour refuse aussi les autres agents (`POST /api/agent-runs` renvoie `null`) et ne les affiche plus. Les 49 anciennes lignes ont été supprimées de la base le 12/12/2026.
