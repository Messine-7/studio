# Images dans le chat et page qui débordait

**Date :** 13/12/2026

## Images dans le chat avec Claude

- **Joindre une image :** le bouton image, à gauche du champ, ouvre la photothèque ou l'appareil photo de l'iPhone. Sur ordinateur, on peut aussi coller une capture d'écran.
- **Limites :** 4 images au plus par message. Un message peut ne contenir que des images.
- **Avant l'envoi,** l'interface réduit l'image à 1 568 px de côté au plus et la convertit en JPEG, ce qui donne quelques centaines de Ko. Au-delà de cette taille, l'API Claude réduit l'image de toute façon.
- **Contrôles côté serveur :** JPEG, PNG, GIF ou WebP, 5 Mo au plus, base64 valide.
- **Stockage :** les images sont gardées avec le message (colonne `chat_messages.images`) et réaffichées dans la bulle.
- **Historique :** seules les images des 10 derniers messages sont renvoyées à Claude. Pour les plus anciennes, une simple mention suffit, ce qui limite le coût (environ 1 500 jetons par image).

## Page du projet plus large que l'écran

Sur iPhone, le texte semblait sortir de l'écran sur la page d'un projet. La vraie cause : les titres masqués des onglets (en `position: absolute`) sortaient de leur onglet, qui défile. La page faisait alors 1 091 px de large au lieu de 390, et Safari la décalait ou la dézoomait. `.pane { position: relative }` les garde dans leur onglet. On l'a vérifié sur les six onglets : la page fait de nouveau 390 px de large.
