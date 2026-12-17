# Insulae

Jeu de stratégie médiévale dans le navigateur, adapté d'[Orbita](https://github.com/klem38FR/orbita) : on bâtit des villages sur des îles, on gère bois, pierre, vivres et main-d'œuvre, on étudie des savoirs, on lève une armée et on chasse les brigands de l'archipel.

Les graphismes sont des modèles 3D low-poly générés par script dans Blender, puis rendus en sprites isométriques.

## Jouer

- **En ligne (GitHub Pages)** : activez Pages sur la branche `main` (Settings > Pages), puis ouvrez `https://klem38fr.github.io/insulae/`.
- **En local** : ouvrez `Insulae-autonome.html` directement dans le navigateur. C'est un seul fichier, avec les sprites intégrés.
- `index.html` charge `sprites.webp` à côté de lui : servez le dossier (par exemple `python -m http.server 8000`) ou ouvrez-le directement.

La partie est enregistrée dans le `localStorage` du navigateur. Au retour, le jeu rattrape le temps écoulé (24 heures au plus) : productions, chantiers, savoirs, recrutements et routes avancent ; flottes, raids et repaires restent figés.

## Le jeu

**Deux cartes.**
- *L'île* est une grille d'hexagones : plaines, forêts, collines, prairies fertiles, montagnes, une rivière, des côtes, un comptoir et au moins un repaire de brigands. Chaque île compte une quinzaine de sites de village.
- *Le village* hérite de sa case : taille (19 ou 37 cases), terrains dominants, rivière qui le traverse, eau du côté de la mer, montagnes du côté des montagnes.

**Ressources.** Bois, pierre et vivres. Scieries, carrières et fermes consomment de la main-d'œuvre, fournie par les chaumières (selon le climat), les tavernes (qui mangent des vivres) et les serfs. Forêts, gisements et terres fertiles donnent +50 % au bâtiment adapté.

**Voisinage.** Deux villages sur des cases voisines s'entraident : forêt +15 % de bois, collines +15 % de pierre, prairies +15 % de vivres, plaine +10 % de main-d'œuvre ; la main-d'œuvre libre est prêtée aux voisins qui en manquent.

**Brèches et palissades.** Toute case du bord qui n'est pas une montagne est une brèche. Plus un village est ouvert, plus les brigands frappent fort et pillent ; les palissades ferment les brèches.

**Commerce.** Un port (sur la côte ou sur la rivière) ouvre le comptoir de l'île et les routes commerciales entre vos villages.

**Bâtiments (16)** : scierie, carrière, ferme, chaumières, taverne, grenier, atelier des bâtisseurs, scriptorium, chantier naval, moulin à eau, port, palissade, tour d'archers, trébuchet, rempart, Grande Bibliothèque.

**Savoirs (10)** et deux voies exclusives : Ordre monastique ou Ordre de chevalerie, puis Guilde marchande ou Droit de conquête.

**Unités (8)** : barque d'éclaireur, hommes d'armes, nef marchande, chevaliers, glaneurs, nef de colons, caraque de guerre, serfs.

**Brigands et expéditions.** Chaque repaire lance environ deux raids par heure de jeu ; un combat dure au plus 6 manches et laisse du butin à glaner. Les expéditions dans les contrées sauvages proposent des choix (embuscades, ruines, marchands, déserteurs…) et peuvent révéler une île inconnue.

**Victoires** : bâtir la Grande Bibliothèque, raser tous les repaires, ou produire 300 ressources par seconde.

Les valeurs d'équilibrage sont des propositions de départ, testées en simulation mais pas encore en partie réelle.

## Fichiers

| Fichier | Rôle |
|---|---|
| `index.html` | Le jeu complet (HTML, CSS, JavaScript), qui charge `sprites.webp` |
| `sprites.webp` | Planche des 49 sprites |
| `Insulae-autonome.html` | Le même jeu en un seul fichier, sprites intégrés |
| `blender/insulae_blender.py` | Génère et rend tous les modèles dans Blender (Cycles) |
| `blender/renders/` | Rendus PNG d'origine (256 × 320 px) et `meta.json` |
| `blender/pack_sprites.py` | Assemble les rendus en `sprites.webp` et produit la table des sprites |

## Régénérer les graphismes

1. Dans Blender 5.x (console Python ou éditeur de texte) :
   ```python
   exec(open(r"chemin/vers/blender/insulae_blender.py", encoding="utf-8").read())
   render_all()
   ```
   Les rendus sont écrits dans `Documents/Insulae_blender/renders` (variable `OUT` en tête du script). Comptez environ 5 minutes sur GPU.
2. Copiez les rendus dans `blender/renders/`, puis lancez `python blender/pack_sprites.py`.
3. Remplacez la ligne `const SPR=...` de `index.html` par le contenu de `blender/sprites.json`.

Chaque sprite est rendu en caméra orthographique, sol écrasé à 60 % comme dans le jeu, 80 px par unité ; l'origine (centre du dessus de la case, rayon 1) tombe au pixel (128 ; 217,6).
