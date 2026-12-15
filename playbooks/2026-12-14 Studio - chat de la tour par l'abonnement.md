# Chat de la tour par l'abonnement Claude

**Date :** 14/12/2026

## Constat

Le chat de la tour affichait « Le chat n'est pas encore activé » et demandait une clé API Claude (`TOWER_ANTHROPIC_API_KEY`), facturée à l'usage. L'humain veut que le chat utilise son forfait Claude Max, comme les missions lancées pour ArchivizAI.

## Cause

Le chat appelait directement l'API Claude depuis le conteneur de la tour. Seul l'exécutant du PC fixe passe par Claude Code, qui est connecté à l'abonnement.

## Changement appliqué au studio

- **Tour (`control-tower/app/chat.py`, `api.py`) :** sans clé API, le chat passe en mode `abonnement`. La tour met la question en attente. L'exécutant la prend par `POST /api/runner/chat/claim`, qui attend jusqu'à 25 s. Il renvoie le texte au fil de l'eau (`/text`), puis la réponse complète (`/finish`). Ces trois routes demandent le jeton de l'exécutant. Si l'exécutant est arrêté, la tour refuse la question avec un message clair. S'il ne prend pas la question dans les 45 s, ou si la réponse n'arrive pas dans les 10 min, la question est retirée et l'humain reçoit une erreur. Si une clé API est définie, le chat repasse par l'API.
- **Proposition de projet :** Claude Code n'a pas d'outils dans ce mode. Il termine donc sa réponse par une balise `<proposition>{JSON}</proposition>`, que la tour retire du texte et transforme en formulaire « Créer le projet ». Le texte envoyé au fil de l'eau ne montre jamais cette balise.
- **Exécutant (`runner/runner.py`) :** un fil à part, en parallèle des missions. Il lance `claude -p` en `stream-json`, sans outils (`--tools ""`), sans serveur MCP (`--strict-mcp-config`), sans plugins ni hooks (`--setting-sources local` depuis un dossier temporaire vide, `disableAllHooks`) et sans garder la session. Les images du fil sont passées comme blocs image. Réglages facultatifs : `chat_model`, `chat_effort` et `chat_max_seconds`.
- **Après une mise à jour de `runner.py` :** relancer l'exécutant (`runner\start-runner.cmd`).
- **Vérifié en réel :** une question sur le RAG local, puis une image et une proposition de projet dans le fil « Nouveau projet ». Les fils de test ont été effacés.
- **Test :** `test_chat_par_l_abonnement_via_l_executant`.
