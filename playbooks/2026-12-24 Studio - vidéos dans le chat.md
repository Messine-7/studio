# Vidéos dans le chat

**Date :** 24/12/2026

## Constat

L'humain veut joindre une vidéo à un message du chat, comme une photo (par exemple pour montrer un bug d'interface qui ne se voit qu'en mouvement).

## Changement appliqué au studio

- **Principe :** Claude ne lit pas de vidéo. L'interface en extrait donc des images réparties sur toute la durée : une toutes les 3 s environ, entre 2 et 8, réduites à 1 024 px de côté en JPEG. Seules ces images partent à la tour : la vidéo elle-même reste sur le téléphone.
- **Interface (`Chat.jsx`, `lib.js`) :** le bouton image ouvre aussi les vidéos (photothèque ou caméra de l'iPhone), et Ctrl+V accepte une vidéo. Dans le champ, une vidéo s'affiche en une vignette avec sa durée ; dans la bulle, ses images s'affichent en planche avec son nom. « Préparation… » s'affiche pendant l'extraction, qui bloque l'envoi.
- **Limites :** 4 photos et 2 vidéos au plus par message. Une vidéo que le navigateur ne sait pas lire est refusée avec un message (cas possible pour une vidéo HEVC de l'iPhone ouverte dans Chrome sur Windows).
- **Serveur (`app/chat.py`, `app/api.py`) :** chaque image extraite porte `video` (nom), `t` et `duree` (secondes), gardés dans `chat_messages.images`. Avant ces images, Claude reçoit une ligne qui dit de quelle vidéo elles viennent et à quels instants. Pour ne pas dépasser la limite de l'API, l'historique renvoie au plus 60 images (les plus récentes d'abord).
- **Missions :** les 20 dernières images du fil depuis la mission précédente (photos et images de vidéos) sont confiées à la mission. Les images extraites d'une vidéo sont nommées `video-<nom>-a-<instant>s.jpg`, et la consigne précise que la vidéo elle-même n'est pas disponible.
- **Test :** `test_chat_avec_video`.
