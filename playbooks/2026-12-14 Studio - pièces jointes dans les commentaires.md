# Pièces jointes dans les commentaires

**Date :** 14/12/2026

## Constat

L'humain avait demandé à pouvoir joindre des fichiers à ses commentaires, mais n'y arrivait pas : seul le chat acceptait des images.

## Cause

La demande avait été traitée pour le chat seulement (13/12). Les trois endroits où l'humain commente n'acceptaient que du texte : la décision sur un jalon, la réponse à une demande de Claude et l'observation sur une fonctionnalité.

## Changement appliqué au studio

- **Interface :** le lien « Joindre un fichier » est ajouté sous le commentaire d'un jalon, la réponse ou la remarque d'une demande, et l'observation d'une fonctionnalité. Pour une action, il apparaît avec « Ajouter une remarque ou un fichier ». Une question peut recevoir un fichier pour seule réponse. Les fichiers envoyés s'affichent sous le commentaire, en vignette pour une image et en lien sinon, et s'ouvrent dans un nouvel onglet. Les pièces jointes d'une observation peuvent être retirées. Celles d'une décision ou d'une réponse ne le peuvent pas, car les agents ont pu les lire. Fichiers : `frontend/src/Attachments.jsx`, `components.jsx`, `Requests.jsx`, `ProjectView.jsx`.
- **Formats acceptés :** images, PDF, texte, Markdown, CSV et JSON, jusqu'à 5 fichiers par envoi et 10 Mo par fichier. Les images sont réduites à 2 048 px en JPEG avant l'envoi. Le SVG est refusé.
- **Stockage :** table `pieces_jointes` (contenu en base, chargé seulement à la lecture). Les jalons, les demandes et les fonctionnalités l'exposent dans le champ `pieces_jointes`, qui donne l'id, le nom, le type et la taille de chaque fichier. Fichiers : `app/models.py` et `app/services.py`.
- **API :** les routes `decision`, `close` et `observations` acceptent `pieces_jointes`. `GET /api/pieces-jointes/{id}` sert le fichier sans jeton, comme le reste des lectures de la tour. `DELETE` exige le jeton et ne s'applique qu'aux observations. Fichier : `app/api.py`.
- **Agents :** le nouvel outil MCP `lire_piece_jointe` renvoie une image telle quelle, et le texte pour un PDF (via `pypdf`) ou un fichier texte. Il signale un PDF scanné, dont aucun texte ne peut être extrait. Les consignes du serveur MCP, `lire_projet`, `lire_validation` et le skill `reprendre` (plugin 0.7.1) demandent de lire les pièces jointes. Fichiers : `app/mcp_server.py`, `plugin/skills/reprendre/SKILL.md`.
- **Tests :** `test_pieces_jointes_aux_commentaires` et `test_piece_jointe_pdf_lue_en_texte`.
