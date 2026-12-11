# Playbooks — retours d'expérience entre projets

Après chaque projet (ou chaque version du studio), le directeur écrit ici une note courte : ce qui a marché, ce qui a coûté trop de temps ou de tokens, ce qu'il faut changer dans les agents, les skills ou le modèle de projet.

Format d'une note : `AAAA-MM-JJ <projet> - <sujet>.md`, avec trois rubriques : **Constat**, **Cause**, **Changement appliqué au studio** (avec le fichier modifié).

Leçons déjà connues, reprises des projets existants :
- Construire l'image une seule fois en CI et la faire tirer par le serveur (RAG local) plutôt que copier le code et construire sur le serveur (ArchivizAI).
- Chaque port publié sur le PC fixe peut entrer en conflit : réserver la plage de chaque projet dans la tour de contrôle.
- Une offre vendue à perte se voit dès que le coût unitaire est calculé : l'analyste finance passe avant l'activation du paiement.
