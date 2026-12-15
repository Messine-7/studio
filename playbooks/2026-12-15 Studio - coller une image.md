# Coller une image dans les commentaires et le chat

**Date :** 15/12/2026

## Constat

Pour joindre une capture à un jalon ou à une demande, il fallait l'enregistrer puis la choisir comme fichier. L'humain veut la coller directement.

## Changement appliqué au studio

- **Jalons, demandes et observations (`Attachments.jsx`) :** Ctrl+V dans le champ de commentaire joint l'image. Un bouton « Coller une image » fait la même chose, notamment sur iPhone, où un champ de texte n'accepte pas d'image.
- **Chat :** Ctrl+V marchait déjà sur ordinateur ; un bouton « Coller une image » s'ajoute sur téléphone.
- **Texte et image à la fois** (copie depuis Word ou Excel) : c'est le texte qui est collé.
- **Limite :** le bouton n'apparaît que si la tour est ouverte en HTTPS ou sur `localhost`, seule situation où le navigateur donne accès au presse-papiers. Ctrl+V marche partout.
