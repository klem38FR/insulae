# Insulae

Jeu de stratégie médiévale dans le navigateur, adapté d'[Orbita](https://github.com/klem38FR/orbita) : on bâtit des villages sur des îles, on gère bois, pierre, vivres et main-d'œuvre, on étudie des savoirs, on lève une armée et on chasse les brigands de l'archipel.

Les graphismes sont des modèles 3D low-poly générés par script dans Blender, puis rendus en sprites isométriques.

## Jouer

- **En ligne (GitHub Pages)** : activez Pages sur la branche `main` (Settings > Pages), puis ouvrez `https://klem38fr.github.io/insulae/`.
- **En local** : ouvrez `Insulae-autonome.html` directement dans le navigateur. C'est un seul fichier, avec les sprites intégrés.
- `index.html` charge `sprites.webp` à côté de lui : servez le dossier (par exemple `python -m http.server 8000`) ou ouvrez-le directement.

La partie est enregistrée dans le `localStorage` du navigateur. Le Menu permet d'exporter la sauvegarde en JSON (copie ou téléchargement) et de la réimporter depuis un fichier ou un texte collé, par exemple pour changer d'appareil. Au retour, le jeu rattrape le temps écoulé (24 heures au plus) : productions, chantiers, savoirs, recrutements et routes avancent ; flottes, raids et repaires restent figés.

## Le jeu

**Deux cartes.**
- *L'île* est une grande grille d'hexagones (une cinquantaine de cases) : plaines, forêts, collines, prairies fertiles, montagnes, rivières, côtes, un comptoir, des hameaux neutres et au moins un repaire de brigands.
- *Le village* hérite de sa case : taille (19 ou 37 cases), terrains dominants, rivière qui le traverse, eau du côté de la mer, montagnes du côté des montagnes.

**Ressources.** Bois, pierre et vivres. Scieries, carrières et fermes consomment de la main-d'œuvre, fournie par les chaumières (selon le climat), les tavernes (qui mangent des vivres), les serfs et les abbayes. Forêts, gisements et terres fertiles donnent +50 % au bâtiment adapté.

**Voisinage.** Deux villages (ou un village et un hameau allié) sur des cases voisines s'entraident : forêt +15 % de bois, collines +15 % de pierre, prairies +15 % de vivres, plaine +10 % de main-d'œuvre ; la main-d'œuvre libre est prêtée aux voisins qui en manquent.

**Murs et porte.** Toute case du bord qui n'est pas une montagne est une brèche. Palissades, murailles et portes la ferment ; plus un village est ouvert, plus les brigands frappent fort et pillent. Les troupes sortent par les brèches ; un village entièrement clos a besoin d'une porte pour envoyer ses troupes explorer l'île. Un bord tourné vers un de vos villages ou un hameau allié est couvert : des villages collés se protègent mutuellement, un raid terrestre frappe d'abord le village le plus proche du repaire, et un raid maritime ne vise que les villages dont la côte est ouverte.

**Armée.** La caserne recrute hommes d'armes, archers, lanciers, cavaliers, chevaliers et glaneurs. Archers ×1,5 contre l'infanterie, lanciers ×2,5 contre la cavalerie, cavalerie ×1,5 contre les archers. Le chantier naval, bâti au bord de l'eau, construit barques, nefs, galères, nefs de colons et caraques (les trois derniers exigent la côte). Traverser vers une autre île demande assez de places à bord. On recrute dans le bâtiment lui-même (caserne, chantier naval, abbaye, chaumières pour les serfs) : chacun a sa propre file, et les files avancent en parallèle ; l'onglet Ost résume l'armée et ouvre chaque bâtiment.

**Explorations.** Par une brèche ou une porte, les troupes explorent les cases vides de l'île : plaines et prairies rapportent peu, forêts un peu plus, collines bien, montagnes beaucoup (grottes, nains forgerons, tribus de gobelins, sommets, caves oubliées, et parfois un dragon). Une case explorée récemment rapporte moins.

**Garnison et combats.** Les troupes et les navires du village apparaissent sur la carte (place, port, chantier). Quand un raid frappe, la caméra se rapproche et le combat se rejoue sur la carte du village, manche par manche : débarquement ou entrée par une brèche, marche, mêlée, flèches des archers et des tours, pertes. Brigands, hommes d'armes, lanciers, archers, cavaliers et chevaliers ont chacun cinq poses rendues dans Blender (deux de marche, armer, frapper, à terre), tirées de personnages et de chevaux articulés.

**Commerce et mer.** Le port ouvre le comptoir de l'île et les routes commerciales ; un port maritime lance les expéditions vers les contrées sauvages, qui peuvent révéler une île inconnue.

**Brigands.** Chaque repaire lance environ deux raids par heure de jeu sur les villages de son île. Une fois celui de l'Île d'Aube rasé, elle n'est plus jamais attaquée. Quand le royaume grandit (3 villages, 12 niveaux de savoir ou une colonie sur une autre île), les repaires lointains lancent des raids par la mer contre les villages côtiers.

**Religion (fin de partie).** La Théologie fonde votre religion (+10 % de main-d'œuvre). Les abbayes forment des moines missionnaires qui convertissent hameaux et comptoirs neutres en alliés : tribut, bonus de voisinage, comptoir sans frais.

**Bâtiments (20)** : scierie, carrière, ferme, chaumières, taverne, grenier, atelier des bâtisseurs, scriptorium, caserne, chantier naval, moulin à eau, port, palissade, muraille, porte, tour d'archers, trébuchet, rempart, abbaye, Grande Bibliothèque.

**Savoirs (11)** dont la Théologie, et deux voies exclusives : Ordre monastique ou Ordre de chevalerie, puis Guilde marchande ou Droit de conquête.

**Victoires** : bâtir la Grande Bibliothèque, raser tous les repaires, produire 300 ressources par seconde, ou convertir tous les hameaux et comptoirs.

Les valeurs d'équilibrage sont des propositions de départ, testées en simulation mais pas encore en partie réelle.

## Fichiers

| Fichier | Rôle |
|---|---|
| `index.html` | Le jeu complet (HTML, CSS, JavaScript), qui charge `sprites.webp` |
| `sprites.webp` | Planche des 104 sprites |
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
