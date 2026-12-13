# Site vitrine EmbercastMinis

Site statique pour GitHub Pages : une page d'accueil avec catalogue filtrable, une page par figurine (vidéo 3D), un QR code par figurine et une planche QR imprimable.

## Mettre le site en ligne

1. Crée le dépôt `embercastminis.github.io` dans l'organisation GitHub `embercastminis`.
2. Copie tout le contenu de ce dossier dans le dépôt, puis `git push`.
3. Dans *Settings > Pages* : source = branche `main`, dossier `/ (root)`.
4. Le site répond sur `https://embercastminis.github.io/`.

## Ajouter une figurine

1. Ajoute une entrée dans `data/figurines.json` (copie une existante).
   - `slug` : identifiant dans l'adresse (minuscules, tirets, sans accents). **Ne le change plus une fois le QR imprimé.**
   - `gamme` : `simple`, `detaillee`, `grosse-simple` ou `grosse-detaillee` (le prix en découle).
   - `taille` : `TP`, `P`, `M`, `G`, `TG` ou `Gig` (le diamètre du socle en découle).
   - `forme_socle` : `rond`, `carre` ou `rect`.
   - `image` : ex. `img/brindel.webp` (fichier dans `img/`).
   - `video` : ex. `videos/brindel.mp4` (MP4 léger, < 10 Mo), **ou** `youtube` : l'identifiant de la vidéo.
   - `variante_geante`, `nouveau` : `true` / `false`.
2. Lance `python build.py` (une fois : `pip install qrcode[pil]`).
3. Commit + push. Le QR est dans `qr/<slug>.png`, la planche à imprimer dans `qr/planche.html`.

Pour retirer une figurine : supprime-la du JSON et relance `build.py` (sa page est effacée).

## À compléter avant la mise en ligne

Dans `data/figurines.json`, bloc `site` :
- `mentions.siret` et `mentions.adresse` (obligatoires pour un site pro ; une adresse de domiciliation évite d'afficher la tienne) ;
- `email`, `etsy` (le bouton Etsy apparaît dès que le lien est rempli), `boutique_partenaire` ;
- `url_base` si tu passes sur un nom de domaine (puis relance `build.py` : les QR changent).
