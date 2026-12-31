# Agence Spatiale 2D

Simulation spatiale 2D façon *Space Agency*, en Python + pygame : on assemble une fusée
par étages, on décolle, on se met en orbite, on s'amarre à une station, on va se poser
sur la Lune ou sur Mars. La mécanique orbitale est réaliste (orbites képlériennes,
sphères d'influence, atmosphères, rotation des planètes) mais l'univers est 100 fois
plus petit que le vrai pour que tout aille vite.

## Démarrage rapide (PC)

```
pip install -r requirements.txt     # pygame, rien d'autre
python main.py                      # clavier + souris
python main.py --tactile            # l'interface du téléphone, à la souris
python tests/tout.py                # tous les tests (environ 3 min, sans fenêtre)
```

Python 3.10 ou plus, pygame 2. La partie est sauvegardée dans `sauvegarde.json`, à côté de
`main.py`. Pour travailler sur le projet avec Claude Code, ouvre ce dossier : `CLAUDE.md`
contient tout ce qu'il faut savoir (commandes, architecture, contraintes Android).

## Sur Android

Le même code tourne sur téléphone et tablette. Sur Android, le jeu passe tout seul en
**mode tactile** : commandes à l'écran au lieu du clavier, et affichage en paysage à une
résolution de 540 pixels de haut, agrandie pour remplir l'écran (sinon le texte ferait
à peine un millimètre). Sur PC, `python main.py --tactile` permet d'essayer ce mode à
la souris.

### Essayer tout de suite : Pydroid 3 (sans APK)

1. Installe **Pydroid 3** depuis le Play Store, puis, dans son menu, *Pip* → installe `pygame`.
2. Copie le dossier du jeu (décompressé) sur le téléphone, par exemple dans *Documents*.
3. Dans Pydroid, ouvre `main.py` et appuie sur ▶.

### Construire l'APK (test) et l'AAB (Google Play)

La construction Android utilise **buildozer** (python-for-android), réglé dans
`buildozer.spec` pour Google Play : Android 16 (API 36), bibliothèques alignées sur 16 Ko
(NDK r28c), format AAB pour la publication. La version se règle à un seul endroit,
`jeu/version.py` (`python outils/nouvelle_version.py 1.6.1` la fait avancer partout).

Tout se fait **sur ton PC, sous Ubuntu** (ou une autre distribution Linux) :

1. `bash outils/android/preparer.sh` : une seule fois (Java, compilateurs, adb, buildozer).
2. `bash outils/android/construire.sh debug` : l'**APK de test**, dans `bin/` (30 à 60 min la
   première fois, le temps de télécharger le SDK et de compiler Python ; quelques minutes
   ensuite).
3. `bash outils/android/construire.sh deploy` : construit, **installe sur ton téléphone**
   branché en USB, lance le jeu et affiche ses messages (Ctrl+C pour arrêter). Il faut le
   *débogage USB* activé sur le téléphone (Options pour les développeurs) ; le script
   explique comment si le téléphone n'est pas détecté. Ou, avec un APK déjà construit :
   `adb install -r bin/…apk`.
4. `bash outils/android/construire.sh release` : l'**AAB signé** pour Google Play, avec ta clé
   d'envoi (`bash outils/android/creer_cle.sh`, une seule fois) : voir `PUBLICATION.md`.

Claude Code, lancé dans ce dossier, peut faire ces constructions lui-même et corriger ce qui
coince.

*Sous Windows*, il faudrait WSL2 (`wsl --install -d Ubuntu-24.04` dans PowerShell en
administrateur), avec le projet dans le dossier Ubuntu (`~`) et pas sur `/mnt/c`.
- **APK de test rapide, sans SDK Android** (une minute, pour essayer une modification sur
  ton téléphone) : `python outils/apk_rapide/construire.py`. Il réutilise un moteur déjà
  compilé : **jamais pour Google Play** (voir `outils/apk_rapide/LISEZMOI.md`).

`python outils/verifier_paquet.py bin/*.aab` contrôle un paquet avant de l'envoyer sur
Google Play (alignement 16 Ko, 64 bits, version d'Android visée).

Sur Android, python-for-android fournit pygame 2.1 : le jeu n'utilise rien de plus récent,
ni aucune bibliothèque compilée en plus. Les polices DejaVu sont livrées dans
`jeu/polices/` car la police par défaut de pygame n'a pas les caractères comme « → » ou « Δ ».

### Publier sur Google Play

Tout est prêt : textes de la fiche en français et en anglais, icône, bannière et captures
dans `store/`, politique de confidentialité dans `docs/`. La marche à suivre complète
(compte, clé d'envoi, formulaires de la Play Console, test fermé de 14 jours, mises à jour)
est dans **`PUBLICATION.md`**.

### Commandes tactiles

| Commande | Geste |
|---|---|
| gaz | poser le doigt sur la manette de gauche et glisser (en bas = coupé) |
| tourner | maintenir ⟲ ou ⟳ (en bas à droite) |
| rouler | posé avec un rover : maintenir ◀ ou ▶ (à la place de ⟲ ⟳) |
| étage, parachute | boutons de la colonne de droite (« … » déplie récupérer, désamarrer, carburant, drapeau) |
| SAS | boutons du bas (STAB, PRO, RÉTRO, puis « … » déplie RAD+, RAD−, CIBLE, ANTI, MAN) |
| RCS | bouton RCS, puis glisser le doigt sur la manette ronde : la poussée suit le doigt |
| référence, caméra | dans le menu ☰ (pause) |
| temps | ◀ et ▶ en haut ; taper au centre remet à x1 |
| zoom | pincer à deux doigts |
| cibler, centrer, contrôler | taper sur une planète ou un vaisseau |
| déplacer la vue | glisser un doigt dans le vide |
| revenir au vaisseau | bouton « Vaisseau » : la vue revient sur la fusée et rezoome dessus |
| nœud de manœuvre | taper sur l'orbite, glisser une poignée, ou la taper (±1 m/s) |
| pilote automatique | bouton « Pilote » en haut à droite (si les aides sont activées) |
| menu, missions, aide, sauvegarde | ☰ en haut à droite, ou le bouton « retour » d'Android |

On peut utiliser plusieurs doigts à la fois (les gaz d'une main, la rotation de l'autre).
La partie est sauvegardée quand l'appli passe en arrière-plan, et toutes les minutes.

## Tutoriels

Le bouton **Tutoriels** du menu propose huit courts scénarios, chacun sur une mécanique :
construire une fusée, premier décollage, étages et boosters, se mettre en orbite, les
manœuvres, s'amarrer à la station, se poser sur la Lune, rentrer sur Terre. Chaque scénario
démarre dans la bonne situation (sur le pas de tir, en orbite, près de la station, autour
de la Lune...). Une bulle explique simplement quoi faire et fait clignoter le bouton
concerné ; l'étape suivante arrive toute seule dès que c'est fait. Les tutoriels terminés
sont cochés. Ils se jouent à part : ta vraie partie n'est jamais touchée.
Si la fusée s'écrase, la bulle le dit, donne un conseil propre au tuto et propose
**Réessayer** ; le bouton **Recommencer** relance le tuto à tout moment (panne sèche...).
Si une étape a été sautée, la bulle rappelle ce qui manque (par exemple la capsule,
la tête de la fusée, avant de pouvoir lancer).

## Scénarios

Le bouton **Scénarios** du menu propose de rejouer de grandes missions, avec moins d'aide
que les tutoriels : chaque objectif dit quoi faire, à toi de trouver comment. Une mission
historique ne se saute pas : pas de bouton « Passer », il faut vraiment la remplir.

- **Spoutnik 1 (1957)** : mettre le premier satellite en orbite.
- **Vostok 1 (1961)** : le tour de la Terre de Gagarine, puis le retour en parachute. Sa fusée
  a des boosters latéraux, comme la vraie.
- **Gemini 6A & 7 (1965)** : deux capsules en orbite basse, à moins de 200 m l'une de l'autre.
  Le premier rendez-vous spatial, sans amarrage : rapproche-toi à la main, aucun des deux
  vaisseaux n'a de port.
- **Apollo 11 (1969)** : Columbia et Eagle tournent autour de la Lune, amarrés. Sépare Eagle,
  pose-le, largue son étage de descente pour redécoller, rejoins Columbia, puis rentre sur
  Terre (l'aide « Retour vers la Terre » calcule la poussée pour quitter la Lune).
- **Apollo 13 (1970)** : le module de service a explosé ; le moteur d'Aquarius, le module
  lunaire, doit ramener l'équipage.
- **Salyut 1 (1971)** : la première station spatiale attend en orbite. Monte le Soyouz,
  rejoins-la et amarre-toi à son port.
- **Luna 2 (1959)** : le premier objet fabriqué par l'homme sur un autre monde. Pas
  d'atterrissage en douceur : orbite, transfert vers la Lune, et fonce !
- **Apollo-Soyouz (1975)** : un Apollo et un Soyouz s'amarrent en orbite basse — la première
  poignée de main entre deux puissances rivales.
- **Voyager 2 (1977)** : le « grand tour ». Met la sonde en orbite, vise Jupiter et laisse
  le transfert t'emmener dans sa sphère d'influence.
- **Cassini-Huygens (1997)** : en orbite d'attente autour de la Terre, la sonde attend sa
  fenêtre de tir vers Saturne. À l'arrivée, freine pour rester en orbite.
- **New Horizons (2006)** : la fenêtre de tir vers Pluton est étroite. Le pilote attend la
  fenêtre et pousse vers l'évasion ; en croisière, redemande le transfert, il posera une
  correction de cap à exécuter — personne ne vise Pluton du premier coup.

Comme les tutoriels, les scénarios se jouent à part (ta carrière n'est pas touchée), proposent
« Réessayer » après un crash, et sont cochés une fois réussis.

## Sons

Tous les sons sont fabriqués par le code (bruit filtré, sinus, enveloppes) : aucun fichier
audio. Boucles : moteur (qui s'étouffe en haute atmosphère, remplacé par sa version sourde du
vide), vent dans l'atmosphère, souffle du RCS, grondement de la rentrée atmosphérique,
**roulement du rover** et **grésillement de la foreuse**, et une nappe d'ambiance.
Bruitages : séparation d'étage, explosion, amarrage, parachute, atterrissage, alertes,
mission réussie, clic des boutons — chacun en **trois prises** (hauteur et volume varient
un peu : jamais deux fois le même son de suite), et les impacts sonnent avec un **écho dans
l'air**, secs dans le vide. Un gain général laisse de la marge quand les sons s'additionnent,
et la musique se retire pendant l'explosion et la rentrée.
Au premier lancement, les sons sont préparés une fois (quelques secondes sur téléphone) puis
gardés dans `cache_sons/`.
Une **musique d'ambiance** est composée en direct par le jeu (nappes, basse et cloches sur une
gamme où rien ne sonne faux) : calme au menu, entraînante au décollage, rêveuse en orbite,
mystérieuse autour de la Lune et des planètes. Elle ne se répète jamais tout à fait.
Le réglage **Son : tout / sans musique / effets seuls / coupé** est dans le menu Options.

## Aspect

Toutes les images sont dessinées par le code (aucun fichier graphique). Chaque corps a une
**texture pré-rendue une fois** (grains, nuages, cratères, calottes polaires) affichée quand
la planète est vue de loin, tournée avec sa vraie rotation ; de près, le décor du sol varie
d'un lieu à l'autre (cailloux, cratères, taches de couleur, selon le corps), et les pièces de
la fusée portent des détails dessinés (rivets, soudure, nervures de tuyère, bouclier).
La lumière est prise en compte : chaque corps a sa **face nuit** (terminateur net, liseré
orangé au crépuscule pour les mondes avec air, halo atmosphérique assombri côté nuit), les
fusées sont éclairées du côté du Soleil (flanc à l'ombre, liseré clair, hublots allumés la
nuit), les vaisseaux proches du sol projettent une **ombre** qui s'écarte et pâlit avec
l'altitude, et le Soleil se reflète sur l'océan de la Terre.
Le ciel est vivant : **340 étoiles** aux teintes de température, la **Voie lactée** dans le
noir profond, un horizon qui tire sur l'orange quand le Soleil est bas, et une brume d'air
au ras du sol. Les planètes avec air portent une couche de **nuages qui dérive** par rapport
au sol ; la Terre a des **eaux claires le long des côtes** et, la nuit, les **lumières des
villes** s'allument sur la face sombre.
Les moteurs montrent leurs **diamants de Mach** dans l'air dense et laissent au sol une
**traînée de fumée** qui flotte quelques secondes ; le **halo du Soleil** est un dégradé
pré-rendu ; les anneaux de Saturne sont dessinés en **annelets** avec leur division, et leur
face nuit s'assombrit avec la planète.
Les **impacts ont du poids** : amarrage, séparation, largage de boosters, ouverture du
parachute, atterrissage et explosion donnent chacun leur **secousse de caméra** (des sinus
sous une valeur qui s'épuise en temps réel, pas un tirage au sort par image), un **arrêt sur
image** de 50 ou 110 ms pour les plus gros, une **bouffée** (étincelles à l'amarrage, gaz de
séparation, poussière teintée par la couleur du sol à l'atterrissage), un **tassement** bref
du vaisseau au contact et, pour l'explosion seule, un voile blanc et un léger zoom. Deux
impacts qui se chevauchent gardent une seule échéance : le jeu reprend toujours au rythme
d'avant, et les secousses s'éteignent même arrêt sur image.
Au **décollage**, la caméra gronde tant que le moteur pousse dans l'air dense, et le jet
soulève un rideau de poussière tant qu'il tape encore le sol ; en **rentrée**, la même
secousse accompagne le grondement du plasma. Les deux s'effacent tout seuls avec
l'altitude, et respectent le réglage « Secousses de caméra » (la poussière, elle, reste).
L'**interface vit** : le bouton tapé s'enfonce 90 ms, les panneaux et la bulle du tutoriel
entrent en glissant et en fondu, et les messages frais (« Mission accomplie », gains…)
s'affichent en grand puis reprennent leur taille.
Vu de l'intérieur de l'atmosphère, le jeu n'affiche plus les couches « vues de l'espace »
(disque géant, nuages, détails) qui bavaient sur le ciel aux zooms intermédiaires.
Le tout est calibré pour rester fluide sur téléphone (cache borné, aucun re-traitement
par image).

## Options et triche

Le menu **Options** réunit le son, les aides au pilotage et la triche. Les lignes
**Secousses de caméra** (fortes / réduites / aucune) et **Flashs d'impact** (oui / non)
atténuent les effets d'impact pour ceux que ça fatigue ; avec tout réduit, le son, la
poussière et le tassement restent pour marquer le contact. Depuis le menu
principal, on y choisit aussi si la triche est autorisée en vol. En vol (☰ ou Échap, puis
Options ; raccourci : **appui long sur l'horloge**, ou `F12` sur PC), la colonne TRICHE propose :
revenir 30 s en arrière (le jeu photographie la partie toutes les 5 s), faire le plein,
carburant infini, vaisseau indestructible, mise en orbite immédiate, poser un rover
(en étant posé au sol) et, en carrière, +50 000 de fonds ou toutes les pièces débloquées. Les options restent dans la sauvegarde.
Le menu Options contient aussi un écran **À propos** (version, licences pygame et DejaVu,
confidentialité).

## Déroulement

- **Menu** : *Nouvelle carrière* (budget de 25 000, pièces à débloquer grâce aux missions)
  ou *Bac à sable* (tout est débloqué, pas d'argent). La page **Réussites** coche les
  **jalons** (première orbite, premier crash, posés sur Mercure ou Callisto...) et affiche
  les compteurs de carrière (lancements, étages largués, vaisseaux perdus...) : ils sont
  gardés d'une partie à l'autre et annoncés en vol (« ★ Nouveau jalon »). À côté, l'écran
  **Album photo** garde les grands moments de la partie : le jeu photographie les posés et
  les amarrages. 20 photos au plus, consultables en plein écran, supprimables.
- **Hangar** : clique sur les pièces à gauche pour les empiler **du nez vers le moteur**.
  Un clic sur une pièce de la fusée la sélectionne (`Suppr` la retire, `↑ ↓` la déplace,
  une nouvelle pièce s'insère juste en dessous). À droite : masse, prix, Δv et poussée/poids
  (TWR) de chaque étage. Le bouton *Modèles* propose 7 fusées prêtes à voler, et permet de
  **partager une fusée** : *Copier le code* met un code court (`AGS1.…`) dans le
  presse-papiers, que l'on peut envoyer à un ami ; *Coller un code* l'importe (les pièces
  verrouillées restent bloquantes). La partie commence avec **4 astronautes en réserve** :
  ils embarquent au lancement dans les places de la capsule et du module habitat
  (*Recruter* en ajoute, 20 000 en carrière).
- **Vol** : une seule vue, du vaisseau au système solaire entier, avec la molette.
  Clique sur une planète ou un vaisseau pour le **cibler**, y **centrer la vue** ou en
  **prendre le contrôle**.

### Règles d'assemblage

- Le moteur actif est celui tout en bas de la pile. Il vide les réservoirs placés au-dessus
  de lui, jusqu'au premier découpleur (ou port d'amarrage).
- `ESPACE` sépare la fusée au découpleur le plus bas : un découpleur = un étage.
- Un port d'amarrage s'oriente tout seul. Deux ports collés l'un à l'autre forment une
  jonction qu'on défait avec `U` (c'est comme ça qu'on livre un module à la station).
- La capsule a un parachute et des propulseurs RCS intégrés. Pour rentrer sur Terre,
  largue tout sauf la capsule avant d'ouvrir le parachute (sinon c'est trop lourd).
- **Boosters latéraux** : sélectionne une pièce de la fusée (un réservoir), puis ajoute un
  *Découpleur radial* : une paire de boosters symétriques s'y accroche. Remplis-les ensuite
  (réservoirs, moteur en bas, coiffe en haut) : ce que tu ajoutes va dans le booster
  sélectionné. Le bas des boosters est aligné sur le bas de leur pièce porteuse.
  Les boosters accrochés à l'étage du bas s'allument avec le moteur central, chacun avec son
  propre carburant, et `ESPACE` les largue en premier. Le modèle **Hercule** en montre un exemple.
- **Port latéral** : sélectionne une pièce, puis ajoute un *Port latéral* : un port
  d'amarrage sur le flanc droit, qui reçoit un vaisseau perpendiculairement. Ensuite,
  tout ce que tu ajoutes va dans l'**annexe** accrochée à ce port (modules, réservoirs...) :
  de quoi construire une station ramifiée. En vol, amarrer un vaisseau sur ce port le
  fusionne dans la station (il ne se pilote plus tout seul), et `U` le détache.
  L'annexe peut elle-même recevoir un port latéral : une navette amarrée là s'accroche
  en **sous-annexe**, un cran plus loin à droite — et chaque niveau se détache séparément
  avec `U` (les moteurs ne poussent que dans le cœur et les boosters du premier niveau).
- **Foreuse** (débloquée après l'Alunissage) : posée au sol d'un monde exploitable (Lune,
  Mars, Mercure, Titan, Io, Europe, Ganymède, Callisto, Pluton), elle extrait du carburant
  du sol (le HUD affiche le débit, par ex. « Foreuse : +3,0 kg/s » sur la Lune) et le verse
  dans tes réservoirs, avec un peu de monergol en prime. Ça suit le temps accéléré : une
  base laissée en place remplit ses réservoirs pendant que tu fais autre chose. Deux
  missions s'y rattachent : *Raffinerie lunaire* et *Ravitaillement spatial*.
- **Rover** (débloqué après l'Alunissage) : un astromobile qui roule sur le sol. Livré par
  une fusée posée — empile par exemple *capsule, découpleur, rover* : `ESPACE` dépose le
  rover à côté, sur ses roues, et tu le pilotes aussitôt — ou appelé depuis la triche
  (*Poser un rover*). Il suit le relief, freine tout seul quand on lâche les commandes, et
  ne décolle pas : c'est fait pour explorer. Le HUD affiche la vitesse au sol et la
  distance roulée ; un kilomètre sur la Lune achève la mission *Traverse lunaire* et la
  première conduite coche un jalon.
- **Équipage** : la partie commence avec 4 astronautes en réserve. Chaque **capsule** a
  une place, chaque **module habitat** quatre ; les astronautes de la réserve embarquent
  au lancement (80 kg chacun), reviennent quand tu **récupères** le vaisseau, et sont
  **perdus à jamais** si leur vaisseau est détruit — leurs noms ne sont jamais réutilisés.
  *Recruter* au hangar ajoute un astronaute (20 000 en carrière, gratuit en bac à sable).
- **Sauvetage** (après la mission *Amarrage*) : de temps en temps, une capsule **S.O.S.**
  étrangère apparaît en orbite basse de la Terre, à court de carburant, avec un astronaute
  à bord. Rendez-vous avec elle (cibler, comme pour l'amarrage) : à moins de 50 m, le
  bouton **Évacuer** transfère l'astronaute dans ton vaisseau (une place libre est
  requise) et la prime tombe (12 000 à 25 000, plus la capsule est haute). Le secouru
  rejoint la réserve à la récupération ; les missions *Premier vol habité* et
  *Astronautes sur la Lune*, et trois nouveaux jalons, récompensent les vols habités.
- **Contrats** : le panneau « Contrats » du hangar propose en permanence deux missions
  d'appoint générées aléatoirement — survoler, mettre en orbite, se poser ou rouler sur
  un corps donné (jamais de posé sur une géante gazeuse). Accepte une offre (un seul
  contrat à la fois, abandon possible) : dès qu'un vaisseau, n'importe lequel, gagne le
  drapeau visé, la prime tombe — de 3 000 (survoler la Terre) à 120 000 (rouler sur
  Pluton). Les offres se renouvellent tous les trois jours, ou dès qu'elles sont
  acceptées ; une combinaison accomplie ne revient pas avant d'avoir fait le tour du
  vivier. En bac à sable, les contrats se remplissent mais ne paient pas.
- **Relais de communication** : les sondes (vaisseaux sans capsule) sont pilotées à
  distance par radio. Leur radio intégrée couvre la Terre, la Lune, Vénus et Mars ;
  au-delà, il faut une **antenne** (Jupiter, Saturne) ou une **grande antenne** (tout le
  système, débloquée par la mission *Relais lointain*). Sans liaison, le pilote
  automatique refuse et s'arrête en vol (« Perte de signal ») — le pilotage manuel reste
  possible. Un **relais** est tout satellite porteur d'antenne en orbite stable : une
  sonde nue près de Jupiter peut passer par lui (« · Relais » en fin de ligne de
  situation). Les vaisseaux habités et les tutoriels sont toujours joignables.
- **Bases permanentes** : un vaisseau posé hors de la Terre peut être déclaré comme
  **base** (menu pause du vol → *Fondre en base*). Il est alors affiché « · Base » sur
  son tableau de bord, compte pour la carrière et, s'il porte une antenne, **relaie les
  sondes** depuis le sol : une sonde nue près de Jupiter est pilotable grâce à une base
  sur Europe. Jalon « Première base établie » et mission *Trois foyers* (des
  bases sur trois corps différents).
- **Récupération des étages** : ce qui retombe posé sur la Terre se revend. Le bouton
  **Récupérer les étages (n)** du hangar récupère tout en un clic (75 % du prix des
  pièces) — y compris les étages sans capsule, qu'on ne peut pas piloter. Jalon « Premier
  étage récupéré » et mission *Réutilisateur* (trois récupérations).
- **Peinture de l'agence** : la pastille à côté du titre HANGAR fait tourner sept teintes,
  puis la couleur d'origine. Les réservoirs de toutes les fusées et le fanion des drapeaux
  plantés prennent la teinte ; le choix est gardé d'une partie à l'autre.
- **Stations orbitales** : un vaisseau en orbite stable porteur d'un port d'amarrage se
  déclare **station** (menu pause du vol → *Déclarer station* ; « · Station » sur son tableau
  de bord). Le statut suit les pièces : il survit aux amarrages et aux séparations. Quand un
  vaisseau habité lui est amarré, *Transfert d'équipage* fait passer un astronaute d'une pièce
  à l'autre — chacun est porté par sa capsule ou son module habitat. Une **relève** (un
  astronaute entre dans la station pendant qu'un autre en sort) compte pour la carrière :
  jalon « Première station orbitale », missions *Station habitée* et *Relève*.
- **Énergie solaire** : chaque vaisseau a une **batterie**, chargée par des **panneaux
  solaires** (davantage près du Soleil, plus du tout dans l'ombre d'un corps : la nuit et les
  éclipses) et, posé sur la Terre, par le réseau du pas de tir. La **foreuse** et la radio des
  sondes porteuses d'une antenne (les relais) en consomment : batterie à plat, la foreuse
  s'arrête et le relais se tait. Deux panneaux alimentent une foreuse en plein jour ; la pièce
  **Batterie** prolonge la nuit. La charge se partage à l'amarrage comme à la séparation.
  Mission *Forage de nuit*.
- **Astéroïdes** : trois géocroiseurs — **Éros**, **Bénou** et **Itokawa** — tournent autour du
  Soleil, à quelques semaines de vol de la Terre. Leurs orbites ne sont pas tracées : ce sont
  des points près de l'orbite terrestre, nommés dès qu'on distingue la Terre — clique dessus
  pour les cibler. Petits et presque sans pesanteur, leur sol est très riche : la foreuse y
  extrait 8 à 10 kg/s. Le
  pilote automatique sait y aller (*Transfert vers…*) et, à l'arrivée, **freiner pour se mettre
  en orbite** (à lancer dès l'entrée dans la sphère d'influence). Jalon « Premier astéroïde »,
  missions *Géocroiseur*, *Satellite d'Éros*, *Mine d'astéroïde* et *Pousseur d'astéroïde*
  (une base déclarée, moteur à bord, posée sur un astéroïde).

## Commandes (clavier AZERTY)

| Pilotage | |
|---|---|
| `←` `→` ou `Q` `D` | tourner |
| `←` `→` (posé avec un rover) | rouler : marche avant / arrière |
| `↑` `↓` ou `Z` `S` | gaz + / − |
| `W` / `X` | plein gaz / couper les gaz |
| `ESPACE` | séparer l'étage |
| `T` | SAS marche / arrêt |
| `1` … `8` (sans Maj) | SAS : stabiliser, prograde, rétrograde, radial +, radial −, vers la cible, dos à la cible, manœuvre |
| `R` puis `I` `K` `J` `L` | RCS : translation avant / arrière / gauche / droite (amarrage) |
| `P` | parachute (moins de 250 m/s) |
| `B` | planter un drapeau (vaisseau posé) |
| `U` | désamarrer |
| `V` | référence de vitesse : surface / orbite / cible |

| Vue et temps | |
|---|---|
| Molette, `PgPréc` / `PgSuiv` | zoom |
| Clic sur un objet | cibler / centrer la vue / contrôler |
| Clic droit (ou clic dans le vide) + glisser | déplacer la vue sur la carte |
| `F`, ou « Revenir au vaisseau » | revenir sur le vaisseau (et rezoomer dessus) |
| `C` | caméra : auto / horizon local / nord en haut |
| `,` et `;` (ou `.`) | ralentir / accélérer le temps |
| `Entrée` | temps normal (x1) |
| `N` | vaisseau suivant |
| `Retour arrière` | effacer la cible |
| `M` / `H` / `Échap` | missions / aide / pause |
| `F5` / `F9` | sauvegarder / charger |

| Manœuvres | |
|---|---|
| `A`, ou clic sur l'orbite | poser un nœud de manœuvre |
| glisser une poignée | régler le Δv (`Maj` : au dixième, `Ctrl` : par paquets de 10) |
| molette sur une poignée | régler le Δv au m/s près |
| glisser le centre du nœud | déplacer le nœud le long de l'orbite |
| `8` | SAS : pointer la manœuvre |
| `Suppr` | effacer le nœud |
| `G` | pilote automatique (si les aides sont activées) |

Sur un clavier QWERTY : flèches pour piloter, `W` plein gaz, `X` couper.

Le temps accéléré au-delà de x4 exige moteurs coupés et hors atmosphère (le vaisseau passe
alors « sur rails » : sa position est calculée exactement, jusqu'à x1 000 000).
Le jeu ralentit tout seul avant une rentrée atmosphérique ou un impact.
Pendant une rentrée trop rapide, la coque s'entoure de plasma, l'écran rougeoye,
la vue vibre et un grondement sourd monte : freine, ou tu vas brûler.
Les corps ont du **relief** : collines et vallées dessinées et prises en compte par la
physique (contact, altitude, pose). Choisis ton site d'atterrissage, le pas de tir est plat.

## Premier vol : se mettre en orbite

La vue est orientée pour que **le bon sens (prograde) soit vers la droite**.

1. Hangar : garde le modèle *Pionnier*, clique sur **LANCER**.
2. `W` (plein gaz). Vers 300 m d'altitude, penche doucement vers la droite ; sois à
   l'horizontale vers 6 km. `ESPACE` quand le premier étage est vide.
3. Coupe les gaz (`X`) quand l'**apoapside** atteint ~12 km. Laisse monter (`;` pour accélérer).
4. Un peu avant l'apoapside : SAS **PRO** (`2`) puis plein gaz jusqu'à ce que le
   **périapside** dépasse 7 km (le haut de l'atmosphère). Tu es en orbite.
5. Retour : SAS **RETRO** (`3`), freine jusqu'à un périapside d'environ 1 km, largue tout
   sauf la capsule (`ESPACE`), puis `P` sous 250 m/s.

Repères de Δv : orbite terrestre ≈ 1 050 m/s, aller vers la Lune ≈ 310, aller-retour
lunaire complet avec atterrissage ≈ 2 000, départ vers Mars depuis l'orbite basse ≈ 350.

## Planifier une manœuvre

C'est l'outil principal dès qu'on quitte l'orbite basse : on prépare la poussée à
l'avance, on voit la trajectoire qu'elle donnera, et on la règle au m/s près avant
d'allumer quoi que ce soit.

1. En vol, appuie sur `A` (le nœud se pose à l'apoapside) ou clique directement sur
   ta trajectoire à l'endroit voulu.
2. Quatre poignées apparaissent : **vertes** = prograde / rétrograde (accélérer ou
   freiner), **cyan** = radial + / − (pousser vers le haut ou vers le bas).
   Tire-les à la souris, ou pointe-les et tourne la molette pour le réglage fin.
   La trajectoire obtenue s'affiche en **bleu**, avec son périapside, son apoapside
   et la rencontre éventuelle avec un autre corps.
3. Le panneau de gauche donne le Δv, la **durée de combustion** et un compte à
   rebours jusqu'à l'**allumage** (la moitié de la combustion avant le nœud, pour que
   la poussée soit centrée dessus).
4. `8` (bouton « MAN ») oriente le vaisseau dans l'axe de la manœuvre. Le bouton
   **Filer** accélère le temps : le jeu redescend tout seul à x1 juste avant l'allumage.
5. Plein gaz (`W`) quand le compte à rebours arrive à zéro. Le Δv restant descend
   jusqu'à zéro, puis le nœud disparaît de lui-même.

Trois choses utiles :

- Une **combustion longue** (plus de ~6 % d'une orbite) n'atteint jamais tout à fait le
  résultat annoncé : le nœud vise une direction fixe alors que le vaisseau, lui, tourne
  autour de la planète. Le panneau te prévient. Surveille la trajectoire réelle pendant
  la poussée et coupe quand elle te convient, ou partage la manœuvre en deux tours.
- Pour un départ vers la Lune ou une planète, ce n'est pas seulement le Δv qui compte
  mais **l'endroit de l'orbite** où l'on pousse : promène le nœud le long de l'orbite
  (glisse son centre, ou `+ tour` / `− tour`) jusqu'à ce que la rencontre apparaisse.
- Avec une cible sélectionnée, le panneau affiche l'**approche prévue** après la
  manœuvre : c'est ce qu'on règle pour un rendez-vous.

## Aides au pilotage

Le menu **Options** (menu principal, ou ☰ / Échap puis Options en vol) les active ou les
désactive toutes : **Aides au pilotage : oui / non**. Les tutoriels s'adaptent à ce réglage. Le choix est gardé dans `reglages.json`, à côté de la
sauvegarde. Désactivées, le jeu redevient 100 % manuel.

Le bouton **Pilote** (touche `G` sur PC) propose ce qui est utile sur le moment :

- **Mise en orbite** : depuis le pas de tir, virage progressif, largage des étages vides,
  sortie de l'atmosphère puis circularisation. Arrivée vers 20 km (trois fois le plafond
  de l'air : assez haut pour qu'une rentrée garde sa marge), orbite quasi ronde.
- **Exécuter la manœuvre** (aussi le bouton « Exécuter » du panneau du nœud) : le temps
  s'accélère jusqu'à l'allumage, le vaisseau pointe, pousse et coupe au bon moment.
  Pour une circularisation, il pousse à l'horizontale jusqu'à l'orbite la plus ronde ;
  pour un transfert, il suit le prograde et coupe quand l'énergie visée est atteinte
  (ce qui compense la perte d'une longue poussée).
- **Retour vers la Terre** (en orbite autour d'une lune) : pose le nœud qui quitte la lune
  avec un périapside au ras de l'atmosphère de la planète.
- **Circulariser** : pose un nœud à la prochaine apoapside (ou au périapside en arrivant
  sur une planète : c'est la capture).
- **Atterrissage automatique** : désorbitation si besoin, chute en temps accéléré, freinage
  au dernier moment, puis descente verticale douce jusqu'au contact. Avec un parachute
  à bord, la voile se déploie moteurs coupés et fait le gros du freinage ; si la
  capsule seule se pose à l'air pur sous sa voile, l'étage de freinage est largué à
  l'ouverture (sinon le moteur ne rallume que pour la dernière ligne droite, à hauteur
  d'arrêt du sol). Avant de
  foncer, il juge la
  rentrée (parachute à temps ? le moteur peut-il arrêter la chute ?) AVANT d'ouvrir la
  voile, et même de séparer un étage mort que la capsule seule sait poser : si c'est
  impossible, il refuse (« moteur trop faible ») ou remonte le périapside et rend la main
  (« rentrée annulée ») — jamais de vaisseau sacrifié. Avant de renoncer, il retente
  toutefois en douceur : périapside relevé au ras de l'air, l'atmosphère freine en
  plusieurs passes, puis la voile ouvre en pleine passe ; ce plan n'est engagé que si
  le vol d'essai complet se pose dans la copie de la simulation. Et si ses calculs
  disent non alors que le vrai vol réussit (étages largués en route, masse qui diminue
  en brûlant), il joue la descente en vol d'essai dans cette copie : si l'essai se
  pose, il fonce. Le programme en cours suit la sauvegarde : au chargement, le pilote
  reprend où il en était.
- **Transfert vers…** (avec une lune ou une planète en cible) : pose le nœud de départ.
  Vers une planète, il attend la fenêtre de tir et l'annonce (« fenêtre dans 1,6 j »).
- **Rendez-vous et amarrage** (avec un vaisseau en cible, par exemple la station) : calcule
  une rencontre (transfert au bon angle de phase, ou orbite de phasage si l'on est à la même
  altitude), l'exécute, avance le temps pendant la croisière, puis enchaîne sur l'amarrage.
  Depuis le pas de tir, décollage compris, Hermès rejoint ainsi la station tout seul.
- **Rendez-vous** (cible sans port d'amarrage : capsule en détresse, Gemini…) : même
  rencontre, puis approche au moteur jusqu'à ~40 m, dérive annulée : le pilote rend la main
  en vol en formation — assez près pour évacuer l'astronaute d'une capsule en détresse.
- **Amarrage automatique** (cible à moins de 5 km) : approche au moteur principal jusqu'à
  25 m devant le port libre de la cible, puis ligne droite finale au RCS, de plus en plus
  doucement. Il faut un port libre de chaque côté.

Pendant une descente, le panneau **ATTERRISSAGE** donne l'altitude, les vitesses, le temps
avant l'impact et le moment où commencer à freiner (« MAINTENANT » en rouge), ou l'entrée
dans l'atmosphère. Près d'un vaisseau ciblé, le panneau **AMARRAGE** donne la distance au
port, les vitesses relatives, l'écart latéral et l'alignement (sur téléphone, ces lignes
s'ajoutent au panneau de la cible). Toucher aux gaz, à la rotation, au RCS ou au SAS rend la
main au joueur.

## Atterrir

SAS **RÉTRO** (vitesse par rapport au sol), puis attends que le panneau ATTERRISSAGE affiche
« Freinage : MAINTENANT » : plein gaz jusqu'à presque s'arrêter, puis descends doucement en
dosant les gaz. Le panneau donne les vitesses verticale et horizontale et l'inclinaison (en
rouge si ça ne passera pas). Près du sol, RÉTRO se redresse tout seul : on touche le sol
presque droit. Avec un train d'atterrissage, on peut se poser jusqu'à 14 m/s et 45° ;
sans, 8 m/s et 30°.

## Transfert de carburant

Un vaisseau se découpe en parties séparées par les découpleurs et les ports amarrés. Le
bouton **Carburant** (quand on est amarré), ou « Transfert de carburant » dans le menu pause,
les liste avec leurs jauges : **Remplir** puise le carburant et le monergol dans toutes les
autres parties. Pratique pour ravitailler un vaisseau à la station, ou pour vider l'étage du
bas dans celui du haut avant de le larguer.

## Rendez-vous et amarrage

1. Lance *Hermès* et mets-toi en orbite un peu plus bas que la Station Alpha (15 km).
   Un nœud de manœuvre réglé pour que « approche prévue » tombe sous quelques centaines
   de mètres fait le gros du travail.
2. Clique sur la station → **Cibler**. Le panneau de droite donne la distance, la vitesse
   relative et la **prochaine approche minimale** (marqueurs roses sur la trajectoire).
   Une orbite plus basse va plus vite : ajuste ton apoapside jusqu'à obtenir une approche
   de quelques centaines de mètres.
3. Au plus près : `V` jusqu'à « cible », SAS **RETRO**, et annule la vitesse relative.
4. Approche à quelques m/s, puis `R` (RCS) et `I K J L` pour aligner ton port dans le couloir
   en pointillés du port de la station. Contact à moins de 2,5 m/s, ports face à face.

## Aller sur la Lune (ou ailleurs)

Le plus simple est de poser un nœud (voir plus haut) et de le promener sur l'orbite
jusqu'à voir la rencontre. À la main, ça marche aussi :
cible la Lune, puis, en orbite basse, accélère en prograde en regardant la trajectoire :
dès qu'elle croise la Lune, le jeu affiche « Rencontre » et dessine le **survol prévu** (fantôme de
la Lune, périapside lunaire). Au périapside lunaire, freine en rétrograde pour te mettre en orbite. Même principe
pour les planètes : on s'évade de la Terre dans le sens de sa course (planètes extérieures) ou
à l'inverse (Vénus, Mercure), au bon moment, et on ajuste jusqu'à voir la rencontre.

## L'échelle

- Longueurs (rayons, distances) : **1/100** de la réalité. La gravité de surface est la vraie.
- Conséquence : vitesses ÷ 10 (orbite basse ≈ 735 m/s), durées ÷ 10 (un tour ≈ 10 min,
  la Lune à quelques heures, Mars à ~26 jours). Atmosphères à l'échelle 1/10 (7 km pour la Terre).
- Pour que les étages gardent de l'intérêt dans ce petit univers, les Isp des moteurs sont
  réduites aussi (100 à 140 s, 250 s pour le nucléaire).
- Physique : un seul corps attire le vaisseau à la fois (coniques raccordées). Moteurs
  allumés ou dans l'atmosphère, le mouvement est intégré numériquement (RK4) ; sinon il est
  calculé exactement par les équations de Kepler.

## Le code

```
main.py               boucle principale, passage d'une scène à l'autre
jeu/constantes.py     tous les réglages (tolérances, accélérations du temps, couleurs...)
jeu/orbite.py         mécanique képlérienne 2D, module autonome et réutilisable
jeu/corps.py          planètes et lunes (une ligne par corps)
jeu/pieces.py         catalogue des pièces et modèles de fusées (une ligne par pièce)
jeu/vaisseau.py       pile de pièces : masse, centre de masse, moteur actif, Δv, ports
jeu/trajectoire.py    prédiction : tronçons d'orbite, changements de sphère d'influence, rencontres
jeu/manoeuvre.py      nœuds de manœuvre : impulsion planifiée et trajectoire obtenue
jeu/pilote.py         aides : pilote auto, circularisation, transferts, rendez-vous, amarrage
jeu/reglages.py       réglages gardés d'une partie à l'autre (aides, son, tutoriels faits, langue, peinture)
jeu/textes.py         textes du jeu en deux langues (fr/en), choisis dans les options
jeu/sons.py           sons fabriqués par le code (boucles et bruitages), cache .wav
jeu/musique.py        musique d'ambiance composée en direct selon l'humeur du moment
jeu/triche.py         menu secret : photos de la partie (retour en arrière), plein, options
jeu/tutoriel.py       les huit tutoriels : situations de départ, étapes, bulle (moteur commun)
jeu/scenarios.py      les 11 missions historiques (Spoutnik, Luna 2, Vostok, Gemini, Apollo 11
                      et 13, Salyut 1, Apollo-Soyouz, Voyager 2, Cassini, New Horizons)
jeu/univers.py        la simulation : physique, rails, étages, amarrage, atterrissage,
                      roulage, drapeaux plantés
jeu/equipage.py       astronautes : réserve, embarquement, sauvetage en orbite, recrutement
jeu/contrats.py       contrats procéduraux : offres au hangar, primes d'appoint
jeu/relais.py         communication : portées radio, liaison directe ou par relais
jeu/bases.py          bases permanentes : déclarer un vaisseau posé comme base
jeu/stations.py       stations orbitales : déclarer une station, transfert d'équipage, relève
jeu/energie.py         énergie solaire : batterie, panneaux, nuit ; foreuse et relais en consomment
jeu/missions.py       les 41 missions et leurs conditions
jeu/jalons.py         les jalons de la page Réussites
jeu/album.py          l'album photo : captures des posés et amarrages (dossier album/)
jeu/sauvegarde.py     sauvegarde JSON
jeu/interface.py      texte, boutons, panneaux, formats (distances, durées)
jeu/rendu.py          caméra et dessin du monde (planètes texturées, vaisseaux, trajectoires)
jeu/chocs.py          effets d'impact : secousse, arrêt sur image, bouffées, tassement
jeu/hud.py            instruments de vol
jeu/vol.py, hangar.py, menu.py   les trois écrans
jeu/plateforme.py     PC ou Android : mode tactile, taille de l'écran
jeu/tactile.py        suivi des doigts posés sur l'écran (plusieurs à la fois)
jeu/hud_tactile.py    instruments et commandes de vol pour écran tactile
jeu/polices/          polices DejaVu Sans (et leur licence)
jeu/version.py        la version du jeu (seule source, lue par buildozer.spec et le menu)
tests/                tests sans écran : python tests/tout.py (ou un seul fichier)
outils/               verifier_paquet.py, nouvelle_version.py, generer_visuels_store.py,
                      apk_rapide/ (APK de test sans SDK)
store/                fiche Google Play : textes FR/EN, icône, bannière, captures
docs/                 politique de confidentialité (texte à mettre en ligne, sur Google Sites)
android/              attributs ajoutés au manifeste Android
buildozer.spec, icone.png, presplash.png   construction Android
outils/android/       préparer Ubuntu, construire (APK, installation USB, AAB), clé d'envoi
CLAUDE.md             guide pour Claude Code      PUBLICATION.md  publier sur Google Play
LICENCES.md           licences des composants libres
```

Pour ajouter une pièce ou une planète, il suffit d'une ligne dans `pieces.py` ou `corps.py`.
Les tests pilotent de vraies missions automatiquement (mise en orbite des 7 modèles, à la main puis par le pilote automatique, voyage et
atterrissage sur la Lune, amarrage, rentrée sous parachute, transfert vers Mars,
planification puis exécution d'un nœud de manœuvre à la souris, boosters, transferts
automatiques vers la Lune et Mars, rendez-vous et amarrage depuis le pas de tir,
les huit tutoriels et les onze missions historiques joués jusqu'au bout). `tests/test_tactile.py`
fait tout le trajet du menu jusqu'à l'orbite avec des doigts simulés, et secoue
l'interface tactile au hasard sur trois formats d'écran (20:9, 16:9, 4:3) ;
`tests/captures.py` enregistre des captures d'écran sans ouvrir de fenêtre.
`tests/test_attributs.py` vérifie que chaque `module.attribut` écrit dans le code existe
vraiment (avec le Python et le pygame de l'APK, c'est ce qui manquait pour éviter le plantage
de la version 1.3 au passage en arrière-plan). `tests/test_vendabilite.py` vérifie tout ce qui
rend le jeu publiable et désirable : limites de la fiche Play Store (FR et EN), dimensions et
poids des visuels, lisibilité de l'icône réduite à 48 px, cohérence des couleurs icône /
bannière / captures, identifiant Android (aucune permission, AAB), état de la traduction
anglaise et politique de confidentialité.

## Idées pour la suite

Échauffement à la rentrée, stations ramifiées (ports latéraux), plusieurs nœuds
enchaînés, relief.
