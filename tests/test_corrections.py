# -*- coding: utf-8 -*-
"""Corrections de l'audit de novembre 2026 : un test par bug corrigé.

    python tests/test_corrections.py

Chaque test reproduit la situation qui faisait planter (ou mentir) le jeu avant
la correction : ils doivent rester verts, ils gardent les bugs enterrés.
"""
import json
import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["AGENCE_LANGUE"] = "fr"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from math import hypot, sqrt
import pygame

import main as jeu_main
from jeu import hud, pilote, reglages, sauvegarde, textes, triche
from jeu import manoeuvre as mod_manoeuvre
from jeu.orbite import Orbite
from jeu.pieces import MODELES
from jeu.rendu import disque, _ombre_nuit
from jeu.tutoriel import PAR_ID, Tutoriel
from jeu.univers import Univers

DT = 1 / 60.0

_APP = {}


def app_():
    if "app" not in _APP:
        _APP["app"] = jeu_main.Application(tactile=False)
    return _APP["app"]


def modele(nom):
    return next(c for n, d, c in MODELES if n == nom)


def sur_orbite(u, v, alt=200_000.0):
    """Téléporte le vaisseau sur une orbite ronde, sur rails."""
    c = v.corps
    r = c.R + alt
    vit = sqrt(c.mu / r)
    v.x, v.y, v.vx, v.vy = r, 0.0, 0.0, vit
    v.mode = "rails"
    v.gaz = 0.0
    v.orbite = Orbite(v.x, v.y, v.vx, v.vy, c.mu, u.t)
    v.cache_etat = (None, None)
    u._predire(v)
    return v


def univers_(plan=None, nom="Hermès"):
    u = Univers(bac_a_sable=True)
    u.actif = u.lancer(nom, plan if plan is not None else modele("Hermès"))
    return u


# ------------------------------------------------------------------ pilote
def test_pilote_noeud_deja_commence():
    """Un nœud dont la combustion a commencé à la main ne fait plus planter le pilote."""
    u = univers_()
    v = u.actif
    sur_orbite(u, v)
    assert pilote.planifier_circularisation(u, v, silencieux=True) and v.noeud is not None
    n = v.noeud
    n.commencer(mod_manoeuvre.impulsion(v, n))     # burn lancé à la main, puis pilote branché
    u.lancer_pilote(pilote.ExecuterNoeud())
    for _ in range(120):                           # plantait en TypeError avant la correction
        u.avancer(DT)


def test_lancer_pilote_zero_rcs():
    """Brancher le pilote efface l'ordre RCS résiduel (sinon l'amarrage auto dérive)."""
    u = univers_()
    u.commandes.avant = 1.0                        # le joueur tenait une touche de translation
    u.commandes.cote = -0.5
    u.lancer_pilote(pilote.ExecuterNoeud())
    assert u.commandes.avant == 0.0 and u.commandes.cote == 0.0


def test_noeud_delta_v_nul():
    """Un nœud réglé à Δv nul disparaît dès que le moteur pousse, au lieu de rester à vie."""
    u = univers_()
    v = u.actif
    sur_orbite(u, v)
    v.noeud = mod_manoeuvre.Manoeuvre(u.t, 0.0, 0.0)
    v.gaz = 1.0                                    # n'importe quelle poussée déclenche le nœud
    for _ in range(60):
        u.avancer(DT)
        if v.noeud is None:
            break
    assert v.noeud is None, "le nœud à Δv nul n'a jamais été consommé"


# ------------------------------------------------------------------ triche
def test_triche_orbite_re_predire():
    """« Mise en orbite » sur rails relance la prédiction : trajectoire et événements reviennent."""
    u = univers_()
    v = u.actif
    sur_orbite(u, v)
    triche.mettre_en_orbite(u, v)
    for _ in range(120):
        u.avancer(DT)
    assert v.troncons, "plus de trajectoire après la mise en orbite (troncons vides)"
    assert v.mode == "rails"


def test_rembobinage_garde_carriere():
    """Revenir 30 s en arrière ne rejoue pas les missions (primes en double) et garde les fonds."""
    u = univers_()
    u.missions_faites.add("premier_vol")
    u.fonds = 12345.0
    h = triche.Historique()
    h.enregistrer(u, 0.0)                          # une photo de la partie
    u.avancer(DT * 60)
    u.missions_faites = set()                      # le rembobinage repart d'un univers plus ancien
    u.fonds = 0.0
    nouveau = h.revenir(u)
    assert nouveau is not None
    assert "premier_vol" in nouveau.missions_faites, "mission refaite après un retour 30 s"
    assert nouveau.fonds >= 12345.0, "fonds perdus après un retour 30 s"


# ------------------------------------------------------------------ univers
def test_rails_pendant_boosters():
    """Réservoir central vide + boosters allumés : le vol reste en physique (boosters actifs)."""
    u = Univers(bac_a_sable=True)
    v = u.lancer("Repro", ["capsule", "decoupleur",
                           ["reservoir_m", ["decoupleur_radial", "coiffe", "reservoir_xxl", "titan"]],
                           "mistral"])
    sur_orbite(u, v, alt=400_000.0)
    v.mode = "physique"
    v.gaz = 1.0
    for p in v.reservoirs_actifs():
        p.carburant = 0.0                          # seul le carburant des boosters reste
    restant = v.carburant_boosters()[0]
    for _ in range(30):
        u.avancer(DT)
    assert v.mode == "physique", "bascule sur rails alors que les boosters brûlent"
    assert v.carburant_boosters()[0] < restant, "boosters figés (plus de consommation)"


def test_separation_masses_boosters():
    """Séparation d'étage avec boosters : la masse se conserve, sans « téléportation »."""
    u = Univers(bac_a_sable=True)
    v = u.lancer("Repro", ["capsule", "decoupleur",
                           ["reservoir_l", ["decoupleur_radial", "coiffe", "reservoir_l", "mistral"]],
                           "mistral"])
    sur_orbite(u, v)
    m_totale = v.geometrie().masse
    x0, y0, vx0, vy0 = u.etat(v)
    autre = u._scinder(v, 2, 1.2)                  # coupe entre le découpleur et l'étage à boosters
    assert autre is not None
    morceaux = [v, autre]
    m_separee = sum(w.geometrie().masse for w in morceaux)
    assert abs(m_separee - m_totale) < 1.0, \
        "séparation : %.0f kg après coup au lieu de %.0f kg (boosters mal comptés)" % (m_separee, m_totale)
    g = sum(w.geometrie().masse for w in morceaux)
    bx = sum(w.geometrie().masse * w.x for w in morceaux) / g
    by = sum(w.geometrie().masse * w.y for w in morceaux) / g
    assert hypot(bx - x0, by - y0) < 1.0, "le barycentre a sauté à la séparation"
    # quantité de mouvement conservée : l'impulsion de séparation est interne,
    # elle ne doit pas créer de recul d'ensemble
    px = sum(w.geometrie().masse * w.vx for w in morceaux)
    py = sum(w.geometrie().masse * w.vy for w in morceaux)
    assert hypot(px - vx0 * m_totale, py - vy0 * m_totale) < 1.0, \
        "la séparation a créé du recul d'ensemble (boosters mal pesés)"


# ------------------------------------------------------------------ interface
def test_hangar_quitte_tuto_de_vol():
    """La bulle d'un tuto de vol ne suit pas le joueur au hangar (celle du hangar, oui)."""
    a = app_()
    a.tuto = Tutoriel(PAR_ID["lune"])
    a.aller_hangar()
    assert a.tuto is None, "le tuto de vol continue au hangar"
    a.tuto = Tutoriel(PAR_ID["hangar"])
    a.aller_hangar()
    assert a.tuto is not None, "le tuto du hangar a été perdu en y allant"
    a.tuto = None


def test_amarrage_cles_brutes():
    """lignes_amarrage renvoie des clés non traduites : le filtre tactile peut les reconnaître."""
    u = univers_(["port", "capsule"], "Nous")
    v = u.actif
    sur_orbite(u, v, alt=100_000.0)
    v.mode = "physique"
    cible = u.lancer("Cible", ["port", "capsule"])
    cible.x, cible.y = v.x + 50.0, v.y
    cible.vx = cible.vy = 0.0
    cible.mode = "physique"
    cible.cache_etat = (None, None)
    u.cible = cible
    lignes = hud.lignes_amarrage(u, v)
    assert lignes, "aucune ligne d'amarrage affichée (aide au docking)"
    cles = {nom for nom, _, _ in lignes}
    attendues = {"Distance au port", "Écart latéral", "Alignement"}
    assert attendues <= cles, "clés d'amarrage introuvables pour le filtre tactile : %s" % (attendues - cles)
    assert cles <= set(textes.TOUT), "clé d'amarrage absente du dictionnaire : %s" % (cles - set(textes.TOUT))


def test_boutons_sas_petit_ecran():
    """Les boutons SAS restent dans la fenêtre, même en 400 px de large."""

    class Cam:
        mode = "auto"

        def hors_vaisseau(self, u):
            return False

    class Scene:                                   # le minimum requis par Hud
        cam = Cam()

        def ouvrir(self, quoi):
            pass
        basculer_rcs = changer_reference = changer_camera = recuperer = recentrer = ouvrir

    u = univers_()
    scene = Scene()
    h = hud.Hud(scene)
    h._construire_boutons(u, 400, 300)             # remplit h.boutons
    for b in h.boutons:
        x, y, l, hb = b.rect
        assert x >= 0 and y >= 0 and x + l <= 400 and y + hb <= 300, \
            "bouton hors écran en 400x300 : %s (%d, %d, %d, %d)" % (b.libelle, x, y, l, hb)


def test_disque_immense():
    """disque() ne divise plus par zéro sur les grands écrans (r ≈ demi-diagonale)."""
    surf = pygame.Surface((2560, 1600))
    L, H = surf.get_size()
    demi = hypot(L, H) / 2
    disque(surf, (255, 0, 0), L / 2, H / 2, demi)          # r = demi : cas limite exact
    disque(surf, (0, 255, 0), L / 2 + 1e-9, H / 2, demi + 1e-9)


def test_ombre_grande_planete():
    """L'ombre de nuit couvre tout le limbe, même pour un corps affiché en 1000 px de rayon."""
    surf = pygame.Surface((1600, 900))
    _ombre_nuit(surf, 800, 450, 1000.0, 0.0)               # rognait avant la correction
    # le cache d'ombres respecte son budget mémoire (les grosses ombres sont chères)
    from jeu.rendu import _OMBRES, RAYON_GRAND_CERCLE
    for k in range(30):
        _ombre_nuit(surf, 800, 450, 1000.0, 0.7 * k)
    pixels = sum(o.get_width() * o.get_height() for o in _OMBRES.values())
    plafond = 12_000_000 + 4 * (2 * RAYON_GRAND_CERCLE + 32) ** 2
    assert pixels <= plafond, "cache d'ombres hors budget : %d px" % pixels
    assert len(_OMBRES) < 30, "aucune éviction du cache d'ombres"


def test_reglages_corrompus():
    """Un reglages.json faux (types inattendus) ne fait pas boucler le jeu au démarrage."""
    with tempfile.TemporaryDirectory() as tmp:
        chemin = os.path.join(tmp, "reglages.json")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write('{"aides": "oui", "son": 42, "langue": ["fr"], "tutos": "x", "triche": []}')
        sauve_chemin = reglages._chemin
        reglages._chemin = lambda: chemin
        try:
            reglages.charger()
            assert reglages.SON == "tout", "son corrompu accepté tel quel"
            assert isinstance(reglages.TUTOS_FAITS, (list, set, tuple))
        finally:
            reglages._chemin = sauve_chemin


def test_ecriture_reglages_atomique():
    """Écrire les réglages ne laisse rien traîner (pas de .tmp à moitié écrit)."""
    with tempfile.TemporaryDirectory() as tmp:
        chemin = os.path.join(tmp, "reglages.json")
        sauve_chemin = reglages._chemin
        reglages._chemin = lambda: chemin
        try:
            reglages.changer_langue("en")                  # passe par l'écriture
        finally:
            reglages._chemin = sauve_chemin
        with open(chemin, encoding="utf-8") as f:
            assert json.load(f)["langue"] == "en"
        restes = [f for f in os.listdir(tmp) if f != "reglages.json"]
        assert not restes, "fichiers résiduels après écriture des réglages : %s" % restes


def test_sauvegarde_illisible():
    """Une sauvegarde fausse (JSON lisible, champ d'un mauvais type) est refusée comme ValueError."""
    u = univers_()
    d = sauvegarde.univers_vers_dict(u)
    d["vaisseaux"] = 3                             # une liste remplacée par un entier
    with tempfile.TemporaryDirectory() as tmp:
        chemin = os.path.join(tmp, "partie.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(d, f)
        try:
            sauvegarde.charger(chemin)
        except ValueError:
            pass                                   # refus propre attendu
        # (avant la correction : TypeError, non attrapé par le menu « Continuer »)


def test_separe_de_sauvegarde():
    """Le lien de séparation récente passe le tour de la sauvegarde sans erreur."""
    u = univers_(["capsule", "decoupleur", "reservoir_m", "alize"])
    v = u.actif
    sur_orbite(u, v)
    v.mode = "physique"
    v.gaz = 1.0
    u.separer_etage()
    autre = next(w for w in u.vaisseaux if w is not v)
    v.separe_de, autre.separe_de = autre.id, v.id
    d = sauvegarde.univers_vers_dict(u)
    w = sauvegarde.dict_vers_univers(d)
    paire = {x.id for x in w.vaisseaux}
    liens = [x.separe_de for x in w.vaisseaux if x.separe_de is not None]
    assert liens, "separe_de perdu dans la sauvegarde"
    assert all(i in paire for i in liens), "separe_de pointe sur un id inexistant après le tour"


def test_verifier_paquet_tri_versions():
    """Les dossiers build-tools « 9.0.0 » et « 36.0.0 » se trient numériquement."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "outils"))
    from verifier_paquet import cle_version_buildtools
    assert cle_version_buildtools("/sdk/build-tools/36.0.0/aapt2") > \
        cle_version_buildtools("/sdk/build-tools/9.0.0/aapt2")
    assert cle_version_buildtools("/sdk/build-tools/10.0.0/aapt2") > \
        cle_version_buildtools("/sdk/build-tools/9.0.0/aapt2")


def test_apollo13_transfert_sms():
    """Apollo 13 : le module de service vidé peut être rempli depuis Aquarius (panneau Transfert)."""
    from jeu.vaisseau import nom_section
    import main as jeu_main2
    app13 = jeu_main2.Application(tactile=False)
    from jeu import tutoriel as tut
    tut.demarrer(app13, "apollo13")
    u13 = app13.univers
    a = u13.actif
    sections = a.sections_reservoirs()
    # la section du module de service d'Odyssey est vidée par le scénario mais listée
    i_sms = next(i for i, s in enumerate(sections)
                 if any(p.proprietaire == "Odyssey" for p in s) and any(p.m.carburant > 0 for p in s))
    assert sum(p.carburant for p in sections[i_sms]) == 0.0, "l'explosion n'a pas vidé le module de service"
    carb, mono = a.remplir(i_sms)
    assert carb > 1000.0, "« Remplir » n'a pas puisé dans les réservoirs d'Aquarius (%.0f kg)" % carb
    assert sum(p.carburant for p in sections[i_sms]) > 1000.0, "le module de service est resté vide"
    assert nom_section(sections[i_sms]).startswith("Odyssey"), "la section trouvée n'est pas celle d'Odyssey"


def test_drapeaux_fusionnes_amarrage():
    """L'amarrage fusionne les drapeaux : un seul vaisseau peut porter tout le Grand Tour."""
    u = univers_()
    v = u.actif
    sur_orbite(u, v)
    autre = u.lancer("Compagnon", ["capsule", "reservoir_m", "alize"])
    autre.x, autre.y = v.x + 5.0, v.y
    autre.vx = autre.vy = 0.0
    autre.mode = "physique"
    autre.cache_etat = (None, None)
    autre.drapeaux |= {"soi:Jupiter", "orbite:Mars"}
    u.cible = autre
    u._amarrer(v, autre, "haut", "haut", u.etat(v), u.etat(autre))
    assert "soi:Jupiter" in v.drapeaux and "orbite:Mars" in v.drapeaux, \
        "les drapeaux de l'amarré n'ont pas été fusionnés"
    from jeu.missions import _grand_tour
    v.drapeaux |= {"soi:Saturne", "soi:Uranus", "soi:Neptune"}
    assert _grand_tour(u, v), "le Grand Tour ne reconnaît pas les drapeaux fusionnés"
    # la séparation garde les drapeaux sur les deux moitiés (pas de perte)
    morceau = u._scinder(v, 1, 0.4)
    assert "soi:Jupiter" in morceau.drapeaux, "les drapeaux sont perdus à la séparation"


def test_barre_temps_43():
    """En 4:3 (720 px), la barre du temps ne couvre pas le panneau de vol."""
    class Cam:
        mode = "auto"
        def hors_vaisseau(self, u):
            return False

    class Scene:
        cam = Cam()
        def ouvrir(self, quoi):
            pass
        basculer_rcs = changer_reference = changer_camera = recuperer = recentrer = temps_normal = ouvrir

    u = univers_()
    scene = Scene()
    from jeu.hud_tactile import HudTactile
    h = HudTactile(scene)
    h._construire_boutons(u, 720, 540)
    assert h.rect_temps.left >= 30 + 250, \
        "la barre du temps commence à %d, dans le panneau de vol" % h.rect_temps.left


def test_pas_de_cles_dupliquees():
    """Le dictionnaire de textes n'a plus de clé écrite deux fois (la deuxième écrasait la première)."""
    import ast
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jeu", "textes.py")
    arbre = ast.parse(open(chemin, encoding="utf-8").read())
    # le dict de premier niveau de « TOUT = { ... } » : une clé écrite deux fois s'y écrasait
    for noeud in arbre.body:
        if isinstance(noeud, ast.Assign) and any(getattr(t, "id", None) == "TOUT" for t in noeud.targets):
            vues = set()
            for k in noeud.value.keys:
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    assert k.value not in vues, "clé de texte dupliquée dans textes.py : %r" % k.value
                    vues.add(k.value)
            break
    assert "conseil_prefixe" in textes.TOUT, "la clé conseil_prefixe a disparu"
    assert "Pas de chargement pendant un tutoriel" in textes.TOUT



# ------------------------------------------------------------------ revue de décembre 2026
def test_relais_lointain_exige_jupiter():
    """La mission « Relais lointain » (90 000 F) exige Jupiter : un relais en orbite de
    Terre ne doit plus valider la mission (un appel était passé sans corps)."""
    from jeu.missions import _relais
    u = univers_()
    v = u.actif
    sur_orbite(u, v)
    v.drapeaux |= {"soi:Terre", "orbite:Terre"}          # sonde en orbite stable de la Terre
    v.pieces[0].m.forme = "parabole"                     # portée de relais sans pièce en plus
    assert not _relais(u, v), "un relais terrestre valide « Relais lointain » (Jupiter attendu)"


def test_nouvelle_carriere_compteurs_zero():
    """Une nouvelle carrière remet les compteurs à zéro : « Réutilisateur » et « Relève »
    ne valent plus True d'emblée avec les compteurs de la carrière précédente."""
    app = app_()
    reglages.STATS["recuperations"] = 3
    reglages.STATS["releves"] = 1
    app.nouvelle_partie(False)
    assert reglages.STATS.get("recuperations", 0) == 0 and reglages.STATS.get("releves", 0) == 0, \
        "nouvelle carrière : les compteurs persistent (%s)" % reglages.STATS
    from jeu.missions import MISSIONS
    u = app.univers
    for m in MISSIONS:
        if m.ident in ("reutilisateur", "releve"):
            assert not m.test(u, u.actif), "%s : prime gratuite en nouvelle carrière" % m.ident


def test_sauvetage_rearme_apres_destruction():
    """La capsule S.O.S. détruite : le contrat de sauvetage se réarme (sinon plus jamais
    de capsule, jusqu'au rechargement)."""
    from jeu.constantes import SAUVETAGE_DELAI
    u = univers_(["capsule", "reservoir_m"], "Nous")
    u.missions_faites.add("amarrage")
    sos = u.lancer("S.O.S. 1", ["capsule", "reservoir_m"])
    u.sauvetage = {"nom": "S.O.S. 1", "prime": 5000}
    u._detruire(sos, "essai", silencieux=True)
    assert "prochain" in u.sauvetage, "sauvetage jamais réarmé : plus aucune capsule S.O.S."
    assert u.sauvetage["prochain"] > u.t                            # dans le futur
    assert u.sauvetage["prochain"] <= u.t + SAUVETAGE_DELAI + 1.0


def test_base_conserve_statut_amarrage():
    """Une base déclarée qui s'amarre (et devient l'annexe de la fusion) : le statut de
    base passe au vaisseau fusionné, il ne se perd pas avec l'annexe détruite."""
    from jeu.pieces import Piece
    u = univers_(["port_radial", "capsule"], "Nous")
    v = u.actif
    v.pieces[0].laterales = [Piece("port_radial")]  # le raccord du port latéral
    v.cache_etat = (None, None)
    base = u.lancer("Base 1", ["capsule", "reservoir_m"])
    base.mode, base.x, base.y = "pose", v.x + 5.0, v.y
    base.vx = base.vy = 0.0
    base.corps = u.par_nom["Lune"]                  # une base se déclare hors de la Terre
    from jeu.bases import declarer
    assert declarer(u, base), "la base ne se déclare pas (montage du test)"
    u._amarrer(v, base, ("lat", (0,)), "haut", u.etat(v), u.etat(base))
    assert base not in u.vaisseaux                                  # fusionnée dans Nous
    assert v.base, "la base amarrée a perdu son statut dans la fusion"


def test_pause_sans_vaisseau_actif():
    """Dernier vaisseau détruit (actif None) : le menu pause ne doit pas planter en
    lisant u.actif.ref_vitesse (retour Android après la destruction)."""
    app = app_()
    app.nouvelle_partie(True)
    app.scene.lancer()
    app.aller_vol()
    sc = app.scene
    u = app.univers
    u.actif = None
    sc._panneau_pause(app.ecran, *app.ecran.get_size())             # plantait en AttributeError


def test_fumee_avance_du_dt():
    """La fumée vieillit du dt de l'image, pas du temps cumulé (à 10 images, l'âge
    vaut ~10/60 s et non la somme des temps écoulés depuis le début)."""
    app = app_()
    app.nouvelle_partie(True)
    app.scene.lancer()
    app.aller_vol()
    sc, u = app.scene, app.univers
    from jeu.rendu import Camera
    cam = Camera()
    cam.taille(400, 300)
    cam.x, cam.y = u.position_absolue(u.actif)
    cam.zoom = 3.0
    u.fumee = [(u.actif.x, u.actif.y, 0.0, 0.0, 0.0, 3.0)]          # une bouffée d'âge nul
    for _ in range(10):
        sc.maj(1 / 60.0)
        sc.dessiner(app.ecran)
    age = u.fumee[0][2]
    assert 0.01 < age < 10 * 1 / 60.0 + 0.01, \
        "la fumée a vieilli de %.2f s en 10 images (temps cumulé ?)" % age


def test_flamme_boosters_sur_le_booster():
    """La flamme d'un booster part sous le booster (décalé du cœur), pas à l'axe."""
    import jeu.rendu as rendu
    u = univers_()
    v = u.lancer("Booste", ["capsule", "decoupleur",
                            ["reservoir_l", ["decoupleur_radial", "coiffe", "reservoir_l", "mistral"]],
                            "mistral"])
    g = v.geometrie()
    surf = pygame.Surface((300, 300))
    captures = []
    vrai_flamme = rendu._flamme
    rendu._flamme = lambda surf, P, *a, **k: captures.append(P)
    try:
        rendu._dessiner_boosters(surf, v, g, lambda x, y: (x, y), 1.0, 0.3, None, 0.0)
    finally:
        rendu._flamme = vrai_flamme
    assert captures, "aucune flamme de booster dessinée"
    for P in captures:                                              # P(0, 0) = le pied de la flamme
        xc, _ = P(0.0, 0.0)
        assert abs(xc) > 1.0, "la flamme est dessinée à l'axe du cœur (xc=%.1f)" % xc


def test_man_pc_arrete_le_pilote():
    """Le bouton MAN du HUD PC arrête le pilote automatique, comme les autres SAS."""
    class Cam:
        mode = "auto"
        def hors_vaisseau(self, u):
            return False

    class Scene:
        cam = Cam()
        def ouvrir(self, quoi):
            pass
        basculer_rcs = changer_reference = changer_camera = recuperer = recentrer = ouvrir

    u = univers_()
    v = sur_orbite(u, u.actif)
    assert pilote.planifier_circularisation(u, v, silencieux=True) and v.noeud is not None
    u.lancer_pilote(pilote.ExecuterNoeud())
    v.sas = "pilote"
    scene = Scene()
    h = hud.Hud(scene)
    h._construire_boutons(u, 1280, 800)
    b = next(b for b in h.boutons if b.libelle == textes.t("MAN"))
    b.action()
    assert u.pilote is None, "MAN sur PC : le pilote automatique continue (sans personne aux commandes)"


def test_temps_43_pas_de_chevauchement():
    """En 4:3 avec « Vaisseau » et « Pilote » sur la ligne : les boutons du temps
    descendent d'une rangée au lieu de tomber sous le menu Pilote."""
    class Cam:
        mode = "auto"
        def hors_vaisseau(self, u):
            return True

    class Scene:
        cam = Cam()
        def ouvrir(self, quoi):
            pass
        basculer_rcs = changer_reference = changer_camera = recuperer = recentrer = temps_normal = ouvrir

    reglages.AIDES = True
    u = univers_()
    scene = Scene()
    from jeu.hud_tactile import HudTactile
    h = HudTactile(scene)
    h._construire_boutons(u, 720, 540)
    temps = [b.rect for b in h.boutons if b.libelle in ("◀", "▶")] + [h.rect_temps]
    autres = [b.rect for b in h.boutons if b.libelle in ("Vaisseau", "Pilote", "☰")]
    for rt in temps:
        for ra in autres:
            assert not rt.colliderect(ra), "boutons du temps recouverts en 4:3 : %s / %s" % (rt, ra)
    reglages.AIDES = False


def test_pilote_attend_moteur_coupe():
    """Le pilote d'atterrissage qui attend une image / les tronçons ne laisse pas le
    moteur à plein régime (l'étage brûlait seul jusqu'à épuisement)."""
    u = univers_(["capsule", "reservoir_m", "alize"], "Sonde")
    v = sur_orbite(u, v_ := u.actif, alt=120_000.0)
    v.troncons = []                     # pas encore de trajectoire prédite : phase d'attente
    v.mode = "physique"
    v.cache_etat = (None, None)
    v.gaz = 1.0
    prg = pilote.Atterrissage()
    ok = prg.piloter(u, v)
    assert ok and v.gaz == 0.0, "attente du pilote : gaz laissé à %.0f %% (moteur qui brûle seul)" % (v.gaz * 100)


def test_ombre_pilote_ne_perd_pas_signal():
    """Le vol d'ombre ne doit pas être coupé par la fausse « perte de signal » de son
    univers bac à sable (sans relais, toute sonde hors portée directe rendait la pose
    impossible à tous les coups)."""
    u = univers_(["capsule", "reservoir_m", "alize"], "Sonde")
    v = sur_orbite(u, u.actif, alt=400_000.0)
    from jeu.rendu import Camera          # noqa : import inutile, garde le bloc groupé
    compteur = [0]
    vrai = pilote.Atterrissage.piloter

    def espion(self, uu, vv):
        compteur[0] += 1
        return True                       # le fantôme « pilote » sans fin
    pilote.Atterrissage.piloter = espion
    try:
        result = pilote.essai_pose(u, v, pilote.Atterrissage(), limite_pas=40)
    finally:
        pilote.Atterrissage.piloter = vrai
    assert compteur[0] >= 20, \
        "vol d'ombre coupé après %d image(s) : perte de signal du clone (relais absents)" % compteur[0]
    assert result is False                # jamais posé dans la limite : comportement attendu


def test_ref_auto_sauvegarde():
    """La référence de vitesse automatique survit à la sauvegarde : sinon le rendez-vous
    repart sur « orbite » après chaque chargement ou retour 30 s."""
    u = univers_()
    u.actif.ref_auto = "orbite"
    u.actif.ref_vitesse = "cible"
    i = u.vaisseaux.index(u.actif)
    d = sauvegarde.univers_vers_dict(u)
    u2 = sauvegarde.dict_vers_univers(d)
    assert u2.vaisseaux[i].ref_auto == "orbite", "ref_auto perdu à la sauvegarde"
    assert u2.vaisseaux[i].ref_vitesse == "cible"


def test_pas_amarrage_avec_debris():
    """Un débris (étage largué portant un port) ne doit pas s'amarrer au vaisseau piloté :
    la fusion détruirait l'actif et le contrôle passerait au débris (plus de SAS ni moteur)."""
    u = univers_(["port", "capsule"], "Nous")
    v = u.actif
    sur_orbite(u, v)
    d = u.lancer("Debris", ["capsule", ["reservoir_m", ["port_radial"]]])
    d.racine = None                       # un vrai débris : plus de racine contrôlable
    d.x, d.y, d.vx, d.vy = v.x + 5.0, v.y, 0.0, 0.0
    d.mode = "physique"
    d.cache_etat = (None, None)
    u.actif = v                           # lancer a changé l'actif : on pilote de nouveau « Nous »
    pb = ("lat", d.ports_radiaux()[0])    # la détection enveloppe le chemin dans ("lat", ...)
    u._amarrer(v, d, "haut", pb, u.etat(v), u.etat(d))
    assert d in u.vaisseaux and u.actif is v, "l'amarrage au débris a détruit le vaisseau piloté"
    assert u.actif.controlable(), "le contrôle est passé au débris"


def test_foreuse_mono_borne():
    """La foreuse ne dépasse pas la capacité des réservoirs de monergol, même avec un
    dt de jeu géant (accélération du temps)."""
    u = Univers(bac_a_sable=True)
    v = u.lancer("Foreur", ["capsule", "reservoir_m", "foreuse", "panneaux"])
    v.mode = "pose"
    v.corps = u.par_nom["Lune"]                       # corps exploitable
    p = v.pieces[1]
    p.carburant = p.m.carburant - 1.0                 # 1 kg de place à carburant
    p.mono = p.m.mono - 0.5                           # 0,5 kg de place à monergol
    for _ in range(400):                              # le test doit rester borné (piège connu)
        v.forer(2000.0)                               # dt énorme : débordait à chaque appel
        if p.mono >= p.m.mono - 0.01:
            break
    assert p.mono <= p.m.mono + 1e-6, "monergol de la foreuse : %.1f/%.1f kg (débordement)" % (
        p.mono, p.m.mono)
    assert p.carburant <= p.m.carburant + 1e-6, "carburant de la foreuse : débordement"


def test_contrat_pose_terre_modeste():
    """« Posé sur Terre » paie moins qu'« Orbite de Terre » (se poser est trivial), et
    le vivier n'offre pas un contrat déjà réalisé par un vaisseau en vol."""
    from jeu.contrats import _prime, TYPES
    assert _prime("pose", "Terre") < _prime("orbite", "Terre"), \
        "la pose terrestre paie plus que l'orbite (%d vs %d)" % (
            _prime("pose", "Terre"), _prime("orbite", "Terre"))
    u = univers_(["capsule", "reservoir_m", "alize"], "Posé")
    v = u.actif
    v.mode, v.longitude = "pose", 0.0
    v.drapeaux |= {"pose:Terre", "orbite:Terre"}
    u.contrats_faits = []
    u.contrats_offres = []
    u.contrat_actif = None
    vivier = {(ty, co) for ty, co in
              __import__("jeu.contrats", fromlist=["_vivier"])._vivier(u)}
    assert ("pose", "Terre") not in vivier, \
        "offre « Posé sur Terre » déjà réalisée par le vaisseau posé"
    assert TYPES["pose"][1] > 1.0                    # ailleurs, la pose reste bien payée


def test_releve_annulee_au_desamarrage():
    """Une relève à moitié comptée s'annule quand l'amarrage se défait (les deux sens
    doivent se produire pendant le MÊME amarrage)."""
    from jeu import stations as mod_stations
    from jeu.pieces import Piece
    u = univers_(["port_radial", "capsule"], "Nous")
    v = sur_orbite(u, u.actif)
    v.pieces[0].laterales = [Piece("port_radial"), Piece("capsule")]   # une annexe amarrée
    v.cache_etat = (None, None)
    u.releve = {"station": "Station Alpha", "arrive": True, "parti": False}
    u._separer_annexe(v, (0,))
    assert u.releve is None, "la relève survit au désamarrage (deux amarrages distincts comptent)"


def test_embarquement_annonce_les_astronautes():
    """L'annonce d'embarquement nomme les astronautes (elle affichait le nom du vaisseau :
    « Pionnier a embarqué »)."""
    from jeu import equipage as mod_equipage
    u = univers_(["capsule", "module"], "Navette")
    v = u.actif
    v.equipage = []                       # univers_ a déjà embarqué l'équipage de départ
    u.reserve = ["Youri", "Valentina"]
    mod_equipage.embarquer(u, v)
    dernier = u.messages[-1][0]
    assert "Valentina" in dernier or "2 astronautes" in dernier, \
        "l'annonce ne parle pas des astronautes (elle nommait le vaisseau) : %r" % dernier
    u.reserve = ["Youri"]
    v.equipage = []
    mod_equipage.embarquer(u, v)
    assert "Youri" in u.messages[-1][0], u.messages[-1][0]


def test_charger_json_liste():
    """Un JSON valide mais pas un objet (« [] ») : « Continuer » refuse proprement
    (écran « Chargement impossible »), il ne plantait pas en AttributeError."""
    import json as mod_json
    app = app_()
    try:
        sauvegarde.dict_vers_univers(mod_json.loads("[]"))
        raise AssertionError("une liste devrait être refusée")
    except AttributeError:
        pass                        # le chargeur laisse remonter, main.continuer l'attrape
    except (ValueError, KeyError, IndexError):
        raise AssertionError("le refus doit rester un AttributeError que continuer attrape")


def test_separation_sous_annexe_masse_conservee():
    """Séparer une annexe qui porte elle-même une annexe : la masse se conserve (les
    sous-annexes partent avec l'annexe, le centre de gravité ne ment plus)."""
    from jeu.pieces import Piece
    u = univers_()
    v = u.lancer("Ruche", ["capsule", "reservoir_l", "alize"])
    port, assise = Piece("port"), Piece("capsule")        # l'annexe amarrée
    v.pieces[1].laterales = [port, assise]
    port.laterales = [Piece("alize")]                     # qui porte elle-même son annexe
    sur_orbite(u, v)
    m_totale = v.geometrie().masse
    morceau = u._separer_annexe(v, (1,))
    assert morceau is not None
    m_separee = sum(w.geometrie().masse for w in (v, morceau))
    assert abs(m_separee - m_totale) < 1.0, \
        "séparation d'annexe : %.0f kg après coup au lieu de %.0f kg (sous-annexes mal comptées)" % (
            m_separee, m_totale)


def test_boosters_sol_longitudes_distinctes():
    """Les boosters largués au sol prennent chacun leur longitude (ils étaient empilés
    au même point, superposés au vaisseau)."""
    from math import atan2, pi
    u = Univers(bac_a_sable=True)
    v = u.lancer("Booste", ["capsule", "reservoir_m",
                            ["reservoir_l", ["decoupleur_radial", "coiffe", "reservoir_l", "mistral"]],
                            "mistral"])
    v.mode, v.longitude = "pose", 0.4
    avant = len(u.vaisseaux)
    u._larguer_boosters(v)
    debris = [w for w in u.vaisseaux[avant:] if w.mode == "pose"]
    assert len(debris) == 2, "les deux boosters ne sont pas largués (%d débris)" % len(debris)
    lons = sorted(w.longitude for w in debris)
    assert lons[1] != lons[0], "boosters au sol superposés (longitude identique)"
    assert all(w.longitude != v.longitude for w in debris), "un booster est resté sous le vaisseau"



def test_trajectoire_cachee_en_montee_atmospherique():
    """En montée dans l'air, moteur allumé : la trajectoire prédite ne barre plus
    l'écran (la vitesse du sol la fait partir quasi à l'horizontale dès le décollage)."""
    import jeu.rendu as rendu
    from jeu.rendu import Camera
    u = univers_(["capsule", "reservoir_m", "alize"], "Monte")
    v = sur_orbite(u, u.actif, alt=3000.0)
    v.mode = "physique"
    from math import cos, sin, pi
    v.x = (u.terre.R + 3000.0) * cos(pi / 2)
    v.y = (u.terre.R + 3000.0) * sin(pi / 2)
    w = u.terre.vitesse_rotation                       # la vitesse du sol reste imprimée
    v.vx, v.vy = -w * (u.terre.R + 3000.0) * sin(pi / 2), w * (u.terre.R + 3000.0) * cos(pi / 2)
    v.cache_etat = (None, None)
    cam = Camera()
    cam.taille(400, 300)
    cam.x, cam.y = u.position_absolue(v)
    cam.zoom = 6.0
    surf = pygame.Surface((400, 300)).convert()

    appels = []
    vrai = rendu._dessiner_trajectoire
    rendu._dessiner_trajectoire =         lambda *a, **k: appels.append(a[3] if len(a) > 3 else k.get("troncons"))
    try:
        v.gaz = 1.0                                    # moteur allumé dans l'air : cachée
        rendu.dessiner_monde(surf, u, cam, 1.0 / 60.0)
        assert all(t is not v.troncons for t in appels), "trajectoire tracée pendant la montée moteur"
        v.gaz = 0.0                                    # moteur coupé : elle revient (rentrée, coast)
        rendu.dessiner_monde(surf, u, cam, 1.0 / 60.0)
        assert any(t is v.troncons for t in appels), "la trajectoire doit revenir moteur coupé"
    finally:
        rendu._dessiner_trajectoire = vrai


def test_bulle_repliable():
    """La bulle de mission se replie en pastille : elle ne masque plus la vue pendant
    que le joueur pilote ; le tap sur la pastille la rouvre, une nouvelle étape aussi."""
    from jeu import tutoriel as mod_tutoriel
    app = app_()
    app.nouvelle_partie(True)
    mod_tutoriel.demarrer(app, "vostok")
    sc, tuto = app.scene, app.tuto
    sc.dessiner(app.ecran)
    assert any(b.libelle == textes.t("Quitter") for b in sc.hud.boutons), "bulle absente (montage)"
    tuto.replier()
    sc.dessiner(app.ecran)
    assert not any(b.libelle == textes.t("Quitter") for b in sc.hud.boutons), "bulle non repliée"
    pastille = next(b for b in sc.hud.boutons if "Vostok 1" in b.libelle)
    pastille.action()
    sc.dessiner(app.ecran)
    assert any(b.libelle == textes.t("Quitter") for b in sc.hud.boutons), "la pastille ne rouvre pas"
    tuto.replier()
    tuto.suivant()                                     # une nouvelle consigne doit être visible
    assert not tuto.repliee, "l'étape suivante devrait déplier la bulle"


# ------------------------------------------------------------------ lancement
if __name__ == "__main__":
    echecs = []
    for nom, f in sorted(globals().items()):
        if nom.startswith("test_") and callable(f):
            try:
                f()
                print("   ok   %s" % nom)
            except Exception as e:
                echecs.append(nom)
                print("   ÉCHEC %s : %r" % (nom, e))
    if echecs:
        print("--- corrections : %d échec(s) : %s" % (len(echecs), ", ".join(echecs)))
        sys.exit(1)
    print("--- corrections : OK")
