# Chat avec Claude et suivi du travail

**Constat**
- Pour parler d'un projet ou en lancer un, il fallait ouvrir Claude Code sur le PC fixe.
- Rien ne disait, depuis l'iPhone, si Claude travaillait, attendait une réponse ou s'était arrêté.

**Cause**
- La tour ne montrait que ce que les agents y déposent, et seulement à la fin de leurs missions.

**Changement appliqué au studio**
- Chat dans la tour (`control-tower/app/chat.py`, `control-tower/frontend/src/Chat.jsx`) : un fil par projet, un fil « nouveau projet ». Il passe par l'API Claude (`TOWER_ANTHROPIC_API_KEY`, facturée à l'usage). Claude y propose seulement ; l'humain crée le projet avec un bouton, et aucun jalon ne s'y décide.
- Suivi : les hooks du plugin (`plugin/scripts/log-work.mjs`) signalent à la tour le début, l'activité, l'attente et la fin de chaque session, sans le contenu des messages. Une session muette depuis 20 minutes est tenue pour arrêtée.
- Une session est rattachée au projet par son dossier local. Outil MCP `definir_dossier` ajouté pour les projets créés depuis le chat, et `plugin/skills/nouveau-projet/SKILL.md` mis à jour.
