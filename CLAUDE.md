# CLAUDE.md — Agence Spatiale 2D

Guide pour Claude Code. À lire avant toute modification.

## Le projet

Jeu de simulation spatiale 2D façon *Space Agency* / *KSP*, en Python + pygame, pour PC et
Android. Environ 9 000 lignes, tout en français. Objectif : **publication sur Google Play**
(marche à suivre : `PUBLICATION.md`). Le fonctionnement du jeu est décrit dans `README.md`.

## Façon de travailler (préférences d'Arthur)

- Réponds en **français**, en tutoyant, de façon concise.
- Code **simple, commenté, réutilisable**. Noms de modules, fonctions, variables et
  commentaires **en français**, comme l'existant.
- Après chaque modification : `python tests/tout.py --rapide` pendant le travail, puis
  `python tests/tout.py` (complet, environ 3 min) avant de conclure. Tout doit passer.
- Chaque bug corrigé s'accompagne d'un test qui l'aurait attrapé.
- Mets à jour `README.md`, et ce fichier si l'architecture ou les commandes changent.
- Jamais de clé de signature (`*.jks`) ni de mot de passe dans le dépôt.
- Arthur travaille sous **Ubuntu**. Il n'a pas la place de construire l'APK en local
  (disque plein) : l'APK de test se construit sur **GitHub Actions** (`.github/workflows/
  android.yml`, lancé à la main, artefact à télécharger). git pousse vers GitHub pour cela ;
  ne propose pas de solution propre à Windows.
- Ne casse pas les sauvegardes existantes (`jeu/sauvegarde.py`) : un nouveau champ se lit
  avec une valeur par défaut (`d.get("champ", défaut)`).
- Pour « voir » l'écran : capture sans fenêtre (`SDL_VIDEODRIVER=dummy`, puis
  `pygame.image.save`), comme dans `tests/captures.py` ou `outils/generer_visuels_store.py`.

## Commandes

| Quoi | Commande |
|---|---|
| Installer (PC) | `pip install -r requirements.txt` |
| Jouer au clavier et à la souris | `python main.py` |
| Interface du téléphone, à la souris | `python main.py --tactile` |
| … au format d'un téléphone 20:9 | `AGENCE_ECRAN=2400x1080 python main.py --tactile` |
| Jeu en anglais (ou en français) | `AGENCE_LANGUE=en python main.py` (ou choix dans Options) |
| Tous les tests | `python tests/tout.py` (`--rapide` : sans les plus longs) |
| Un fichier de tests | `python tests/test_boosters.py` (ou `python tests/tout.py boost`) |
| Préparer Ubuntu (une fois) | `bash outils/android/preparer.sh` |
| APK de test (GitHub Actions, sans installation locale) | pousser, puis « Run workflow » sur github.com → onglet Actions → artefacts `agence-spatiale-apk` et `agence-spatiale-aab` |
| APK de test en local | `bash outils/android/construire.sh debug` → `bin/*.apk` |
| Installer et lancer sur le téléphone (USB), avec le journal | `bash outils/android/construire.sh deploy` |
| Journal d'un plantage sur le téléphone | `adb logcat -s python:D SDL:D` (et `erreur.txt` du jeu) |
| AAB signé pour Google Play | `bash outils/android/construire.sh release` → `bin/*.aab` |
| Créer la clé d'envoi (une fois) | `bash outils/android/creer_cle.sh` → `~/.agence-spatiale/` |
| Vérifier un paquet pour Google Play | `python outils/verifier_paquet.py bin/*.aab` |
| Nouvelle version | `python outils/nouvelle_version.py 1.6.1` |
| Visuels de la fiche Play Store | `python outils/generer_visuels_store.py` |
| APK de test rapide, sans SDK | `python outils/apk_rapide/construire.py` (voir son LISEZMOI.md) |

## Architecture

```
main.py                 boucle principale, écrans, sauvegarde auto, écran d'erreur (erreur.txt)
jeu/version.py          LA version (__version__, VERSION_CODE), lue par buildozer.spec et le menu
jeu/constantes.py       réglages : tolérances, accélérations du temps, couleurs...
jeu/orbite.py           mécanique képlérienne 2D (autonome)
jeu/corps.py            planètes et lunes            jeu/pieces.py   pièces et modèles de fusées
jeu/vaisseau.py         pile de pièces, boosters, étages, Δv, ports, sections de réservoirs
jeu/trajectoire.py      prédiction (tronçons, sphères d'influence, rencontres)
jeu/manoeuvre.py        nœuds de manœuvre
jeu/univers.py          la simulation : physique, rails, SAS, étages, amarrage, atterrissage
jeu/pilote.py           aides au pilotage : orbite, manœuvres, transferts, retour, rendez-vous,
                        amarrage, atterrissage automatiques ; panneaux d'aide
jeu/equipage.py         réserve d'astronautes, embarquement, sauvetage en orbite, recrutement
jeu/contrats.py         contrats procéduraux : offres au hangar, primes d'appoint
jeu/relais.py           communication : portées radio, liaison directe ou par relais
jeu/bases.py            bases permanentes : déclarer un vaisseau posé comme base
jeu/stations.py       stations orbitales : déclarer une station, transfert d'équipage, relève
jeu/energie.py         énergie solaire : batterie, panneaux, nuit ; foreuse et relais en consomment
jeu/missions.py         les 41 missions de la carrière
jeu/tutoriel.py         moteur des tutoriels ET des scénarios (bulle, étapes, crash → Réessayer)
jeu/scenarios.py        missions historiques (Spoutnik, Vostok, Apollo 11, Apollo 13)
jeu/triche.py           photos de la partie (retour 30 s), plein, mise en orbite
jeu/sons.py, musique.py sons et musique fabriqués par le code (aucun fichier audio)
jeu/reglages.py         réglages du joueur (reglages.json) : aides, son, triche, tutos faits, langue, peinture
jeu/textes.py           textes du jeu en deux langues (fr/en) ; t("cle") choisit la langue active
jeu/sauvegarde.py       sauvegarde JSON ; chemin_sauvegarde() = dossier où écrire
jeu/plateforme.py       PC ou Android (sur_android()), mode tactile, taille logique de l'écran
jeu/interface.py        texte, boutons, panneaux, formats     jeu/rendu.py   caméra et dessin
jeu/chocs.py            effets d'impact : secousse, arrêt sur image, bouffées, tassement
jeu/hud.py, hud_tactile.py   instruments (PC / tactile)       jeu/tactile.py  suivi des doigts
jeu/vol.py, hangar.py, menu.py   les écrans                   jeu/polices/   DejaVu + licence
tests/                  tests sans écran ; tests/tout.py les lance tous
outils/                 verifier_paquet.py, nouvelle_version.py, generer_visuels_store.py, apk_rapide/
store/                  fiche Play Store : textes FR/EN, icône, bannière, captures
docs/                   politique de confidentialité (à mettre en ligne sur Google Sites)
android/                attributs ajoutés au manifeste Android
buildozer.spec          construction Android      outils/android/  préparer, construire, clé
```

## Contraintes Android (à respecter)

- Sur Android, le jeu tourne avec python-for-android : **Python 3.11** (3.10 pour l'APK
  rapide) et **pygame 2.1.x**. N'utilise rien de plus récent que Python 3.10 et pygame 2.1,
  et **aucune dépendance compilée** en plus (pas de numpy : les sons sont calculés en
  Python pur). `tests/test_attributs.py` vérifie que chaque `module.attribut` existe.
- Détecter Android : `plateforme.sur_android()`. (`plateforme.ANDROID` n'existe pas : ce
  bug a fait planter la version 1.3 dès le passage en arrière-plan.)
- N'écrire des fichiers que dans le dossier de `sauvegarde.chemin_sauvegarde()`
  (`ANDROID_PRIVATE` sur Android).
- Écran tactile : surface **logique de 540 px de haut**, largeur selon le téléphone (1200 en
  20:9, 960 en 16:9, 720 en 4:3), agrandie par SDL. Vérifie les nouveaux écrans en 20:9 et
  en 4:3 (`AGENCE_ECRAN=2400x1080` / `1440x1080`).
- Polices : toujours `interface.police()` (DejaVu embarquée), jamais la police système.
- La touche « retour » d'Android (`K_AC_BACK`) ouvre le menu pause ;
  `android/manifeste_application.xml` garde ce comportement en API 36.

## Construction Android (buildozer)

`buildozer.spec` est réglé pour Google Play : API 36, NDK r28c (bibliothèques alignées sur
16 Ko), AAB en publication, arm64-v8a + armeabi-v7a, version lue dans `jeu/version.py`,
versionCode = `android.numeric_version` (= `VERSION_CODE`, vérifié par `tests/test_version.py`).

**La construction aboutit** (v1.6.0 testée sur téléphone, Pixel 9 Pro XL). Elle se fait sur
**GitHub Actions** (`.github/workflows/android.yml`, à la main depuis l'onglet Actions) :
l'APK de test et l'AAB signé sortent en artefacts. La clé d'envoi ne vit jamais dans le
dépôt : elle passe par les secrets GitHub `AGENCY_CLE_B64` (clé en base64) et `AGENCY_MDP`.
En local, `bash outils/android/construire.sh debug|release` marche aussi (disque plein :
préférer la CI). Pistes en cas d'échec :

1. Lire la **fin** du journal : c'est en général une recette python-for-android qui échoue.
2. Recette `pygame` qui ne compile pas : voir `outils/android/recettes_locales/LISEZMOI.md`
   (recettes locales Python 3.11.9 + pygame 2.1.3 avec `simd_blitters_*.c` en plus).
3. Erreur Cython / manifeste refusé par Gradle : voir `requirements-build.txt`
   (buildozer ≥ 1.6 obligatoire, ne pas re-épingler cython) et `corriger_p4a.sh`
   (contournement du bug p4a #2905).
4. La CI force la recompilation de pygame à chaque build (étape « Forcer la
   recompilation de pygame ») : à retirer quand la recette est stable.
5. Construction abîmée : changer la clé de cache du workflow (un commentaire dans
   `buildozer.spec` suffit) pour repartir d'un cache vierge.
6. « Failed to find package build-tools;… » : buildozer demande la build-tools la plus
   haute du catalogue, sous un nom parfois déformé (38.0.0-rc1 → « 38.0.0rc1 », et la
   38.0.0 stable n'existe pas). L'étape CI « Installer les build-tools stables »
   pré-installe la dernière stable (37.0.0) et `android.skip_update = True`
   (`buildozer.spec`) fait que buildozer n'installe plus rien ; si la 37.0.0 quitte un
   jour le catalogue, mettre à jour la version dans le workflow.
L'**APK rapide** (`outils/apk_rapide/`) sert seulement aux tests : il réutilise le moteur
compilé d'un APK « donneur » (ancien, non aligné sur 16 Ko) et `verifier_paquet.py` le refuse.

## Tests

- `python tests/tout.py` : environ 45 fichiers, 7 minutes, sans écran ni son (SDL « dummy »).
- Les tutoriels (`test_tutoriel`) et les missions historiques (`test_scenarios`) sont
  **joués jusqu'au bout** par des joueurs scriptés : si tu touches à la physique, au SAS ou
  aux pilotes, relance-les.
- `Application(...)` relit `reglages.json` : un test qui a besoin des aides ou de la
  triche les impose **après** l'avoir créée (`reglages.AIDES = True`). `test_tactile` tape
  au hasard dans l'interface et nettoie derrière lui.

## Pièges connus (leçons apprises)

- SAS RÉTRO près du sol : se redresse vers la verticale (`univers._pro_retro_surface`),
  sinon le vaisseau tourbillonne ou se pose de travers (`test_atterrissage`).
- Sous parachute, le SAS STAB laisse la voile redresser la capsule (sinon elle se pose
  penchée et s'écrase).
- Textes des bulles : `[[avec les aides|sans les aides]]` et `{COMMANDE}` (clavier ou
  doigt), mis en forme par `tutoriel.formater`.
- `Tutoriel.suivant()` est appelé à la fois par le bouton de la bulle ET par la validation
  des conditions (`maj`) : une garde ne doit JAMAIS y entrer — elle vit dans `_passer`
  (le bouton « Passer », qui n'existe pas sur les missions historiques). Sinon les missions
  scriptées restent bloquées à l'étape 2 (test_scenarios l'attrape).
- Missions : suivre les **pièces de commande** (leur `proprietaire`), pas les noms des
  vaisseaux, qui changent à chaque amarrage et séparation.
- Page Réussites (menu.py) pleine : 31 jalons = onze rangées de 24 px, le maximum est 33
  (trois colonnes dans 540 px) ; un titre de jalon doit faire ≤ 212 px de large en 4:3 —
  `test_reussites` surveille.
- Les astéroïdes (`ASTEROIDES` dans corps.py : « Éros », « Bénou », « Itokawa ») sont des
  `Corps` enfants du Soleil avec `asteroide=True` : le moteur les traite comme des planètes
  (sphère d'influence de 40 à 140 km) ; à l'arrivée, trop rapide pour orbiter, l'aide
  `pilote.Capture` freine puis circularise.
- L'équipage est porté par les pièces (`Piece.occupants`) : `Vaisseau.equipage` est une
  propriété calculée, dont le setter range une liste plate dans les pièces habitables. Ne
  jamais faire `v.equipage.extend(...)` (liste éphémère) : réaffecter (`v.equipage = v.equipage + …`).
- Menu pause tactile (`vol.py`, `_menu_boutons`, deux colonnes de 54 px) : **15 entrées
  maximum** dans 540 px — il est plein.
- La foreuse a besoin d'énergie (`jeu/energie.py`) : sans panneaux elle s'arrête au bout de
  vingt minutes de jeu. Un test qui attend un réservoir plein **doit être borné** et alimenter
  sa foreuse (test_forage a tourné en boucle infinie).
- La nuit des planètes est **profonde** (`jeu/rendu.py`, `_ombre_nuit` : alpha 235, terminateur
  resserré) : un test qui cherche une couleur de tache doit placer son corps côté jour
  (`dessine_jupiter` règle `u.t` pour la Grande Tache rouge), et une caméra factice qui
  appelle `_decor_sol` doit connaître `direction_ecran` (test_relief).
- `Univers.avancer` tourne pour chaque vaisseau à chaque cran : n'y rien ajouter de coûteux
  (`energie.concerne` répond « non » en un parcours pour un vaisseau ordinaire).
- Tout nouvel état de la partie doit passer par `sauvegarde.univers_vers_dict` : sinon le
  « retour 30 s » de la triche (qui s'en sert) le perd. Exceptions volontaires, jamais
  sérialisées : la traînée de fumée (`u.fumee`), la file d'impacts (`u.impacts`) et les
  bouffées (`SceneVol.chocs`) — le retour 30 s repart sans fumée (`test_moteurs` le surveille).
- Effets d'impact (`jeu/chocs.py`) : la simulation écrit dans `u.impacts` (via
  `Univers.feedback`), la scène vide la file dans `maj` et `chocs.frapper()` délivre le palier.
  L'arrêt sur image a UN propriétaire (`SceneVol.maj`, `chocs.en_arret()`) et UNE échéance
  (`arret_jusquau`). Le « temps réel » des effets est le `dt` que `maj` reçoit, cumulé dans
  `chocs.maintenant` — JAMAIS `time.monotonic` : un test qui boucle `sc.maj()` à vide
  perdrait des centaines d'images par gel (test_pilote_verdicts, test_triche).
- Le menu « VAISSEAU PERDU » est un `elif` de la chaîne de panneaux de `dessiner` : il ne
  doit pas remplacer les boutons d'un panneau ouvert (test_triche ouvre Options juste après
  un crash pour « Revenir 30 s »).
- Échelle 1/100 : la Terre fait 63 710 m de rayon et avance à ~3 km/s en coordonnées
  absolues. Une particule « posée » (fumée, poussière) stockée en absolu est lâchée en une
  image — la traînée de fumée de la v1.26 était invisible pour ça. Les particules vivent
  dans le repère tournant du corps (`chocs.au_sol` : longitude, rayon, vitesses), comme
  `u.effets`.
- Effets d'interface (`jeu/interface.py`) : le temps réel de l'UI est `interface.maintenant()`
  (tests : horloge réglable) — bouton enfoncé 90 ms, `coulisse()` des panneaux et de la bulle.
  Le pop des messages se lit sur le 4e champ de `u.messages` (`[texte, reste, coul, duree]`,
  âge = `duree - reste`) : les messages ne sont pas sauvegardés, rien à migrer.
- Rendu depuis l'air : `_dessiner_corps` prend la branche « vu de près » dès que la caméra
  est DANS l'atmosphère (`dedans`), pas seulement quand `rp > RAYON_GRAND_CERCLE` — sinon
  les couches « espace » (disque géant, détails, nuages sous 512 px) bavent sur le ciel aux
  zooms intermédiaires (`test_relief.test_vue_depuis_l_air`).
- `tests/test_retour.py` existe déjà (rentrée, parachute) : ne pas réutiliser ce nom.
- Ne filtre pas MOUSEMOTION par l'état du bouton (`pygame.mouse.get_pressed`) : les
  événements postés par les tests ne chargent pas cet état, et l'émulation tactile
  d'Android n'est pas fiable là-dessus (le drag mourait).
- La finale d'atterrissage vit NORMALLEMENT sous le rayon du relief (`_gerer_modes` met
  sur les rails) : un tronçon prédit qui « s'arrête immédiatement » sous cette limite
  déclenche la destruction sur rails — la prédiction ne juge pas le contact, le filet
  `altitude < 0` le fait au vrai moment (test_vol : alunissage).
- Sons : les canaux 0 à 9 sont réservés (boucles, puis musique : `sons.CANAUX_MUSIQUE`).
- APK rapide : dans `private.tar`, chaque dossier doit avoir sa propre entrée, avant ses
  fichiers (sinon l'appli se ferme au démarrage).

## À faire

- Faire passer la construction buildozer, puis tester sur un vrai téléphone (Android 16 si
  possible : touche retour, son, sauvegarde, arrière-plan).
- Écran « À propos / Licences » dans Options (LGPL de pygame, voir `LICENCES.md`).
- Tablettes : en API 36, Android ignore l'orientation imposée sur grand écran ; vérifier le
  jeu en portrait.
- Chaque année vers août : relever `android.api` (exigence Google Play) et
  `tests/test_version.py`.
