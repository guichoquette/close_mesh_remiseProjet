# Fermeture automatique des maillages de dissection BraDiPho : synthèse du travail

*Guillaume Choquette, stage SCIL (Université de Sherbrooke), octobre-novembre 2026.*
Le rapport détaillé, avec les figures et tous les tableaux, est dans [`rapport.tex`](rapport.tex) ([`rapport.pdf`](rapport.pdf)).

---

## 1. Le problème

Les maillages photogrammétriques de BraDiPho représentent un hémisphère cérébral à chaque **époque** d'une dissection. La face médiale (la coupe) n'est pas photographiée : le maillage est **ouvert**. Pour mesurer un volume, il faut le fermer. Le résultat doit être **étanche** : aucune arête de bord, aucune arête non-manifold et des normales cohérentes.

Le script que j'avais écrit en 2025 (`close_planar_hole.py`) fermait l'époque 1 de spc-02. Sur les époques suivantes, des parties du maillage s'inversaient. Copilot avait proposé un correctif fondé sur une hypothèse d'orientation.

**Données :** 12 spécimens, 130 époques, dont 15 époques « b » de signification inconnue.

## 2. Ce qui a été trouvé et corrigé, dans l'ordre

| Étape | Problème trouvé | Correction | Effet sur les 130 époques |
|---|---|---|---|
| 0 | Correctif de Copilot : il compare des indices du cap à des indices du maillage, donc son vote ne retourne jamais le cap. Il plante aussi sans `--meshFilter`. | Retiré | — |
| 1. Orientation | Le `flip_faces()` du cap était inconditionnel, alors que le sens de la boucle est arbitraire. La moitié de la bande latérale était inversée (`[a', b', b]`). Le `compute_normals(auto_orient)` final masquait le problème sur un maillage propre et retournait des régions entières sinon. | La boucle est orientée contre l'enroulement du maillage, la bande est corrigée (`[a', b, b']`), la Delaunay est orientée comme la boucle, et le maillage n'est plus réordonné par VTK. | Arêtes ouvertes : 52 441 → 660. Conflits d'orientation : 72 431 → 2 889. |
| 2. Projection qui se recoupe | Sur 66 boucles, la projection sur le plan SVD n'est pas un polygone simple, ce qui laisse des trous. | Cap **courbe** harmonique quand le cap plan est impossible | Arêtes ouvertes : 660 → 30 |
| 3. Triangulation | `Delaunay2D` de VTK écarte des points trop proches et perd des arêtes contraintes. | **Triangle** (Shewchuk), avec les options `pYQ` | Arêtes ouvertes : 30 → 15 |
| 4. Non-manifold et côté du plan | 380 arêtes non-manifold en entrée. Le signe de la normale SVD est arbitraire : le plan tombait parfois **dans** le cerveau, jusqu'à −35 % de volume. | Suppression des petits rabats, séparation des feuillets, raccord des caps par indices, et indice « extérieur » tiré des normales du bord | Écart de volume à la référence : 16,4 % → 0,4 % |
| 5. Passes finales | 1 à 3 arêtes non-manifold restantes sur certaines époques | Nouvelle séparation, abandon des faces en trop et petits caps de réparation | **130/130 étanches** (69 avant) |
| 6. Vérification visuelle | 29 époques avec un défaut visible : caps courbes, blobs flottants, taches bleues | Démêlage des micro-plis, raccord des chaînes de bord ouvertes, retrait des fragments ouverts, intérieurs et éloignés, orientation de chaque partie | Époques avec un cap courbe : 38 → 12. Parties séparées : 5 610 → 1 524. |
| 7. Option B | Des plis plus longs (40 à 287 sommets) gardaient un cap courbe. | Démêlage jusqu'à 10 % de la boucle, avec un garde-fou : le volume ajouté par le cap plan doit rester sous 5 % | Époques avec un cap courbe : 12 → 11, sans volume parasite |

## 3. Le pipeline actuel (`close_opening_scripts/close_planar_hole.py`)

1. **Chargement** : triangulation et fusion des points, puis réduction des arêtes de moins de `--meshFilter` (1e-5).
2. **Réparation de l'entrée** :
   - suppression des faces dupliquées et des rabats de 20 faces ou moins ;
   - suppression des fragments ouverts de 1 000 faces ou moins ;
   - séparation des arêtes non-manifold, sauf aux sommets de bord ;
   - orientation cohérente, propagée par les arêtes manifold seulement, puis vers l'extérieur.
3. **Boucles de bord** : parcours arête par arête. Les bords pincés sont découpés en boucles simples, et les chaînes ouvertes sont raccordées par les arêtes non-manifold.
4. **Un cap par boucle** :
   - **cap plan** :
     - plan SVD placé au sommet de la boucle, du côté extérieur ;
     - démêlage des plis jusqu'à 10 % de la boucle, avec le garde-fou de 5 % ;
     - graines dans un décalage intérieur, triangulation par Triangle et bande latérale ;
   - sinon, **cap courbe** : disque paramétré par longueur d'arc, puis interpolation harmonique.
5. **Assemblage par indices**, jamais par fusion de points coïncidents.
6. **Trois passes de réparation finales**.
7. **Nettoyage** : retrait des parties intérieures et des blobs à plus de 5 % de la diagonale, puis orientation de chaque partie vers l'extérieur.
8. **Vérification** : étanche, puis calcul du volume.

`batch_close_all.py` ferme les 130 époques en parallèle (environ 40 s par époque en médiane), produit `results.csv` et peut reprendre un traitement interrompu.

## 4. Ce qui a été essayé et abandonné

- **Plans inclinés** (10° à 60°) quand le plan SVD ne convient pas. Ils fermaient plus d'époques, mais le cap s'éloignait de la boucle : jusqu'à +100 % de volume sur 22 époques. Je ne l'avais pas vu au départ, parce que je ne comparais que les arêtes. L'idée a été retirée, et un cap courbe est utilisé à la place.
- **Refermer chaque chaîne de bord ouverte sur elle-même.** Ça ajoutait une arête de plusieurs centimètres en travers de l'ouverture (101,7 mm sur spc-04 e01). Les chaînes sont maintenant raccordées entre elles.
- **Séparer aussi les sommets de bord non-manifold.** Deux ouvertures qui se touchaient fusionnaient alors en une boucle en 8, fermée par un seul cap.
- **Plan de l'époque 1 imposé aux époques suivantes**, pour rendre les volumes comparables :
  - variante A (plan fixe) : les hausses de volume passent de 15 à 11 sur 104 étapes, mais spc-07 et spc-15 empirent, 3 spécimens parfaits gagnent de petites hausses, et le plan est inutilisable sur 19 époques ;
  - variante B (même orientation) : légèrement pire partout.

  **Non intégré.**
- **Relever le cap** au-dessus des lambeaux de tissu : au plus 0,5 mm de tissu dépasse le plan sur 6 époques mesurées, donc ça n'aurait pas aidé.
- **Option A** (démêlage élargi sans garde-fou). Elle donne de beaux caps plans, mais ajoute 5,7 à 11 % de volume sur 4 ouvertures profondément creusées. Elle dépasse MeshFix de 4,5 à 9,5 % et rendrait spc-15 e06 plus gros que e05, ce qui est impossible. **Remplacée par l'option B.**

## 5. Validation des volumes

| Comparaison | Résultat (fermeture du 4 nov.) |
|---|---|
| Époques étanches | 130 / 130 |
| Contre une référence fermée en éventail | écart moyen de 0,53 %, max +3,7 % (le cap plan ajoute un petit coin) |
| Contre MeshFix (Attene 2010), une méthode indépendante | écart moyen de 0,36 %, max 3,9 % |
| Époques avec un cap courbe | 11, dont 7 de spc-07 |

## 6. Le résultat principal : le volume dépend de l'endroit où le scan s'arrête

Une dissection ne fait que retirer du tissu. Pourtant, **15 des 104 étapes** entre époques consécutives (époques « b » exclues) montrent une hausse de volume, de +0,3 à +15,3 %. Les **trois fermetures** (la mienne, l'éventail et MeshFix) trouvent exactement les mêmes 15 hausses : la fermeture n'en est pas la cause.

- **9 des 15 hausses**, dont les plus grandes : le bord du scan, sur la face non photographiée, s'arrête 2,2 à 5,1 mm plus loin vers l'extérieur. Le cap suit fidèlement ce bord.
- **2 des 15** viennent de mes fermetures imparfaites (spc-07 03→05, spc-15 08→09). L'option B les réduit (+3,2 → +2,6 % et +5,2 → +3,1 %).
- **4 des 15** restent dans l'incertitude.
- Les unités, le référentiel et l'échelle ont été exclus (ICP : facteur d'échelle de 0,992 à 1,008).

**Conséquence :** chaque millimètre de déplacement du bord change le volume de **2 à 4 %**. Même sur les étapes normales, le bord bouge de −2,2 à +1,9 mm, ce qui est plus que l'incertitude de la fermeture (≤ 3,4 %). Ce résultat est au cœur de l'abstract ISMRM 2027.

## 7. Conclusion : le vrai problème vient de l'acquisition

Mon algorithme donne des volumes presque identiques à ceux de MeshFix, une méthode indépendante : 0,36 % d'écart en moyenne, et les mêmes 15 hausses de volume. La fermeture n'est donc plus le facteur limitant.

Les maillages BraDiPho ont d'abord été produits pour la visualisation, et visuellement, ce sont de très beaux maillages. Comme entrée d'un algorithme de fermeture et de mesure de volume, ils ne sont toutefois pas le meilleur point de départ possible :

- la face de coupe n'est pas photographiée ;
- le bord du scan se déplace de quelques millimètres d'une époque à l'autre ;
- les défauts de scan (arêtes non-manifold, plis, fragments, débris inversés) sont nombreux.

Certains maillages sont trop dégénérés à l'entrée pour produire une belle sortie, quelle que soit la méthode de fermeture. C'est le cas des 11 époques dont une ouverture vraiment repliée garde un cap courbe. Pour que ces maillages servent à mesurer des volumes fiables, c'est l'acquisition qu'il faut d'abord contrôler, et non la fermeture.

### Pistes pour l'acquisition

La photogrammétrie reconstruit la géométrie à partir de la texture, en appariant des points entre les photos. Sur un cerveau humide, brillant et peu texturé par endroits, cet appariement est fragile, et l'échelle n'est connue que par une référence placée dans la scène. Les méthodes **actives**, qui mesurent la géométrie directement, sont mieux adaptées :

| Méthode | Principe | Pourquoi c'est une bonne approche | Points d'attention |
|---|---|---|---|
| **Lumière structurée** | Un projecteur envoie un motif connu ; une caméra observe sa déformation et en déduit la profondeur par triangulation. | Géométrie mesurée directement, à l'échelle, peu dépendante de la texture. Précision de l'ordre du dixième de millimètre pour les scanners de bureau. Surface dense et continue : moins de défauts à réparer. | Les reflets des surfaces humides peuvent laisser des trous : contrôler l'éclairage. Plusieurs vues à fusionner. |
| **Lidar** | Un laser mesure la distance à chaque point (temps de vol, ou triangulation laser pour les scanners de proximité). | Échelle métrique sans référence. Indépendant de l'éclairage et de la texture, rapide et répétable d'une époque à l'autre. | Les lidars grand public (téléphones, tablettes) ont une résolution de l'ordre du centimètre, trop grossière : il faut un scanner laser de proximité. |

Quelle que soit la méthode :

- numériser les **deux faces** à chaque époque et les fusionner : plus de face ouverte, donc plus de cap ni de bord qui se déplace ;
- fixer le spécimen sur un **support rigide avec des marqueurs**, pour que toutes les époques partagent le même référentiel ;
- placer une **référence d'échelle** connue dans chaque acquisition ;
- si possible, obtenir un volume de référence indépendant, par exemple une IRM *ex vivo* du spécimen avant la dissection.

## 8. Où trouver quoi

| Élément | Emplacement |
|---|---|
| Script principal | `close_opening_scripts/close_planar_hole.py` |
| Traitement par lot | `batch_close_all.py` → `brain_data/output_v2/` (fermeture actuelle), `brain_data/output/` (24 oct., utilisé par l'abstract) |
| Tests (31) | `tests/test_close_planar_hole.py` |
| Expériences A/B | `experiments/` |
| Abstract et diagnostics | `abstract/` |
| Ce rapport, ses figures et ses données | `report/` (`python report/scripts/make_figures.py`, puis `pdflatex rapport.tex`) |
