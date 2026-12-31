# -*- coding: utf-8 -*-
"""Le « punch » des moments forts (jeu/chocs.py) : un palier par événement, arrêt sur image
à échéance unique, secousse qui retombe en temps réel, options d'accessibilité, budget d'image.

    python tests/test_chocs.py
"""
import json
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["AGENCE_LANGUE"] = "fr"
os.environ.setdefault("AGENCE_ECRAN", "1440x1080")     # 4:3 : le plus petit écran tactile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from math import cos, sin, pi, hypot
import pygame

import main as jeu_main
import jeu.rendu as rendu
from jeu import reglages, sauvegarde, textes
from jeu.univers import Univers

try:
    from jeu import chocs
except ImportError:                    # avant l'écriture du module : chaque test doit échouer
    chocs = None

DT = 1 / 60.0


_APP = {}


def app_():
    if "app" not in _APP:
        _APP["app"] = jeu_main.Application(tactile=True)
    return _APP["app"]


def en_vol():
    """Partie bac à sable en vol, fusée posée au pas de tir. Les effets vivent sur le temps
    réel de l'écran (chocs.maintenant), avancé de DT par sc.maj(DT) : pas d'horloge système."""
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True
    app = app_()
    app.nouvelle_partie(True)
    app.scene.lancer()
    app.aller_vol()
    sc = app.scene
    sc.chocs = chocs.Chocs()
    return app, sc, sc.u, sc.u.actif


def tourner(sc, n):
    """n images à 60 par seconde : temps réel et temps de simulation avancent de DT."""
    for _ in range(n):
        sc.maj(DT)


def survoler_le_sol(u, v, vitesse):
    """Amène v au contact du sol de son corps, immobile horizontalement, à vitesse m/s vers le bas."""
    c = v.corps
    w = c.vitesse_rotation
    x, y = c.R * cos(pi / 2), c.R * sin(pi / 2)
    vx, vy = -w * y, w * x
    vx -= vitesse * cos(pi / 2)
    vy -= vitesse * sin(pi / 2)
    v.angle = pi / 2
    v.mode = "physique"
    v.cache_etat = (None, None)
    u._toucher(v, x, y, vx, vy, u.t)


# ------------------------------------------------------------------ événements
def test_un_palier_par_evenement():
    """Chaque moment fort déclare son palier à l'écran (u.impacts) : largage, amarrage et
    pose ferme en moyen ; séparation, parachute, désamarrage et pose douce en petit ;
    explosion en fort."""
    u = Univers(bac_a_sable=True)
    v = u.lancer("Nous", ["capsule", "decoupleur",
                          ["reservoir_l", ["decoupleur_radial", "coiffe", "reservoir_l", "mistral"]],
                          "mistral"])
    assert u.impacts == [], "aucun moment fort avant le premier événement"
    u.separer_etage()                                  # les boosters partent en premier
    u.separer_etage()                                  # puis l'étage
    u.actif = v
    autre = u.lancer("Autre", ["capsule", "reservoir_m", "alize"])
    u.actif = v
    u._amarrer(v, autre, "haut", "haut", u.etat(v), u.etat(autre))
    u.ouvrir_parachute()
    assert [(i["palier"], i["genre"]) for i in u.impacts] == [
        ("moyen", "largage"), ("petit", "separation"), ("moyen", "amarrage"), ("petit", "parachute")], \
        [(i["palier"], i["genre"]) for i in u.impacts]
    u2 = Univers(bac_a_sable=True)
    u2.lancer("Nous", ["capsule", "port", "port", "capsule"])
    u2.desamarrer()
    assert [(i["palier"], i["genre"]) for i in u2.impacts] == [("petit", "desamarrage")], u2.impacts

    u3 = Univers(bac_a_sable=True)
    w = u3.lancer("Alunisseur", ["capsule", "reservoir_s", "train", "moustique"])
    w.corps = u3.par_nom["Lune"]
    survoler_le_sol(u3, w, 3.0)                        # 3 m/s avec un train (max 14) : en douceur
    survoler_le_sol(u3, w, 12.0)                       # 12 m/s : pose ferme
    poses = [(i["palier"], i["tassement"]) for i in u3.impacts]
    assert [p for p, _ in poses] == ["petit", "moyen"], poses
    assert 0.0 < poses[0][1] < poses[1][1] <= 0.05, "la pose ferme tasse plus que la pose douce"
    assert all(i.get("corps") is not None for i in u3.impacts), "un impact vit dans le repère de son corps"
    u3._detruire(w, "essai")
    assert (u3.impacts[-1]["palier"], u3.impacts[-1]["genre"]) == ("fort", "explosion"), u3.impacts[-1]

    u4 = Univers(bac_a_sable=True)
    a = u4.lancer("Pilote", ["capsule", "reservoir_m", "alize"])
    loin = u4.lancer("Loin", ["capsule", "reservoir_m", "alize"])
    proche = u4.lancer("Proche", ["capsule", "reservoir_m", "alize"])
    u4.actif = a
    loin.longitude = a.longitude + 0.2                 # à ~13 km (Terre à l'échelle 1/100) : rien à montrer
    loin.cache_etat = (None, None)                    # l'état d'un vaisseau posé est en cache
    proche.longitude = a.longitude + 0.00002
    proche.cache_etat = (None, None)
    u4._detruire(loin, "essai")
    assert u4.impacts == [], "un vaisseau détruit à des centaines de km ne fait pas bouger la caméra"
    u4._detruire(proche, "essai", silencieux=True)    # débris nettoyé sans bruit : pas de choc
    assert u4.impacts == [], "une destruction silencieuse ne compte pas"
    proche2 = u4.lancer("Proche 2", ["capsule", "reservoir_m", "alize"])
    proche2.longitude = a.longitude + 0.00004         # à quelques mètres
    proche2.cache_etat = (None, None)
    u4.actif = a
    u4._detruire(proche2, "essai")
    assert len(u4.impacts) == 1 and 0.5 < u4.impacts[0]["force"] < 1.0, u4.impacts


def test_la_scene_applique_les_impacts():
    """L'écran de vol consomme la liste : après une image, tout est appliqué et la liste est vide."""
    app, sc, u, v = en_vol()
    assert sc.chocs.au_repos() and sc.cam.tremble == 0.0
    u.feedback("moyen", "amarrage", v)
    sc.maj(DT)
    assert u.impacts == [] and sc.chocs.trauma > 0.2 and sc.cam.tremble > 0.2


def test_impacts_jamais_sauvegardes():
    """Un moment fort est un effet, pas un état de la partie : ni la sauvegarde ni le
    retour 30 s ne le transportent."""
    u = Univers(bac_a_sable=True)
    u.lancer("Nous", ["capsule", "decoupleur", "reservoir_m", "moustique"])
    u.separer_etage()
    d = sauvegarde.univers_vers_dict(u)
    json.dumps(d)                                      # sérialisable tel quel
    assert sauvegarde.dict_vers_univers(d).impacts == []


# ------------------------------------------------------------------ temps et secousse
def test_arret_sur_image_une_echeance():
    """Deux chocs forts à 30 ms d'intervalle : un seul arrêt, qui dure jusqu'à l'échéance la
    plus tardive ; un petit choc ne peut ni prolonger ni raccourcir ; la simulation est figée
    pendant l'arrêt, puis repart au rythme d'avant."""
    app, sc, u, v = en_vol()
    voisins = []
    for k in range(3):
        w = u.lancer("Voisin %d" % k, ["capsule", "reservoir_m", "alize"])
        w.longitude = v.longitude + 0.00002 * (k + 1)
        w.cache_etat = (None, None)                   # l'état d'un vaisseau posé est en cache
        voisins.append(w)
    u.actif = v
    tourner(sc, 5)
    t0 = u.t
    u._detruire(voisins[0], "essai")
    sc.maj(DT)
    assert sc.chocs.en_arret(), "un choc fort doit marquer un arrêt sur image"
    premiere = sc.chocs.arret_jusquau
    for _ in range(2):                                 # ~30 ms plus tard
        sc.maj(DT)
    assert u.t == t0, "la simulation doit être figée pendant l'arrêt"
    u._detruire(voisins[1], "essai")                   # second choc PENDANT l'arrêt
    sc.maj(DT)
    seconde = sc.chocs.arret_jusquau
    assert seconde > premiere, "le second choc doit prolonger l'arrêt, jamais le raccourcir"
    u.feedback("petit", "separation", v)               # un petit choc ne touche pas à l'arrêt
    sc.maj(DT)
    assert sc.chocs.arret_jusquau == seconde
    n = 0
    while sc.chocs.en_arret() and n < 400:
        sc.maj(DT)
        n += 1
        if sc.chocs.en_arret():                       # encore gelée : la simulation n'a pas bougé
            assert u.t == t0, "la simulation a bougé pendant l'arrêt"
    assert n >= 3 and not sc.chocs.en_arret(), "l'arrêt doit durer quelques images puis finir"
    sc.maj(DT)
    assert u.t > t0, "la simulation doit repartir après l'arrêt"
    assert u.accel == 0, "le temps revient au rythme d'avant le choc"


def test_retombe_au_repos_en_temps_reel():
    """Après un choc fort, tout revient au repos en temps réel, même la simulation figée :
    traumatisme à zéro en 1/échéance seconde au plus, plus de teinte, de coup de zoom, de
    bouffées ni de tassement ; la vue est exactement recentrée."""
    app, sc, u, v = en_vol()
    r = sc.chocs
    r.frapper("fort", vaisseau=v.id, tassement=0.05)
    r.frapper("moyen", corps=u.terre, lon=0.0, r=u.terre.R)
    sc.maj(DT)
    depart = r.maintenant
    assert sc.cam.tremble > 0.5 and sc.cam.echelle > 1.01
    assert sc.cam._jx != 0.0 or sc.cam._jy != 0.0, "la secousse décale la vue"
    fige = r.trauma
    while r.en_arret():                                # le temps de jeu est figé...
        sc.maj(DT)
    assert r.trauma < fige, "...mais la secousse décroît en temps réel"
    n = 0
    while not r.au_repos() and n < 600:
        sc.maj(DT)
        n += 1
    assert r.au_repos(), "les effets ne rendent jamais la main"
    assert r.maintenant - depart <= 1.0 / chocs.DECHEANCE + 0.5, "trop lent à retomber (%.2f s)" % (
        r.maintenant - depart)
    assert r.trauma == 0.0 and r.echelle() == 1.0 and r.voile() is None
    assert r.bouffees == [] and r.flexions == {} and r.flexion(v) == (1.0, 1.0)
    assert sc.cam.tremble == 0.0 and sc.cam.echelle == 1.0
    assert (sc.cam._jx, sc.cam._jy) == (0.0, 0.0), "vue exactement recentrée au repos"


def test_secousse_sans_hasard():
    """La secousse suit des sinusoïdes sous un traumatisme qui décroît : jamais un nouveau
    tirage aléatoire à chaque image (ça donne un fourmillement, pas un choc)."""
    u = Univers(bac_a_sable=True)
    rendu = sys.modules["jeu.rendu"]
    cam = rendu.Camera()
    cam.taille(200, 100)

    def mesurer():
        cam._t = 0.0
        cam.tremble = 0.6
        cam.suivre(u, DT)
        cam.suivre(u, DT)
        return (cam._jx, cam._jy)

    vrai = rendu.random.random
    rendu.random.random = lambda: (_ for _ in ()).throw(
        AssertionError("tirage aléatoire dans la secousse de caméra"))
    try:
        a = mesurer()
    finally:
        rendu.random.random = vrai
    b = mesurer()
    assert a != (0.0, 0.0), "traumatisme 0,6 : la vue doit bouger"
    assert a == b, "la secousse doit être une fonction du temps, pas du hasard"


def test_changement_de_scene_en_plein_effet():
    """On quitte le vol au milieu d'un choc : rien ne déborde sur la suite, et le vol repris
    repart au repos, simulation en marche."""
    app, sc, u, v = en_vol()
    sc.chocs.frapper("fort")
    tourner(sc, 2)
    app.aller_menu()
    app.scene.dessiner(app.ecran)
    app.aller_vol()
    sc2 = app.scene
    assert sc2.chocs.au_repos() and sc2.cam.tremble == 0.0 and sc2.cam.echelle == 1.0
    t0 = sc2.u.t
    for _ in range(3):
        sc2.maj(DT)
    assert sc2.u.t > t0, "la simulation doit repartir après un changement d'écran"


def test_pose_ferme_tasse_puis_reprend_sa_forme():
    """À la pose ferme, le vaisseau se tasse un instant (plus court dans l'axe, plus large à
    travers) puis reprend exactement sa forme ; rien ne bouge à la pose douce."""
    app, sc, u, v = en_vol()
    assert sc.chocs.flexion(v) == (1.0, 1.0)
    survoler_le_sol(u, v, 7.0)
    sc.maj(DT)
    kl, kw = sc.chocs.flexion(v)
    assert 0.93 < kl < 1.0 and 1.0 < kw < 1.04, (kl, kw)
    tourner(sc, 60)
    assert sc.chocs.flexion(v) == (1.0, 1.0), "le tassement doit rendre la forme d'origine"


def test_poussiere_reste_au_pied_du_vaisseau():
    """La poussière d'une pose reste au sol, autour du vaisseau : elle vit dans le repère
    tournant du corps. (En coordonnées absolues, la Terre l'aurait laissée 100 m plus bas
    en trois images.)"""
    app, sc, u, v = en_vol()
    survoler_le_sol(u, v, 7.0)
    tourner(sc, 12)                     # 0,2 s : la Terre a parcouru 600 m
    assert sc.chocs.bouffees, "plus de poussière à l'écran : elle a disparu trop vite"
    bx, by = u.position_absolue(v)
    loins = max(hypot(x - bx, y - by) for x, y in
                (rendu.position_bouffee(u, b) for b in sc.chocs.bouffees))
    assert loins < 60.0, "poussière abandonnée à %.0f m du vaisseau" % loins


def test_bouffees_bornees():
    """Les bouffées de gaz et de poussière restent bornées et finissent par disparaître."""
    r = chocs.Chocs()
    terre = Univers(bac_a_sable=True).terre
    for k in range(12):
        r.frapper("moyen", corps=terre, lon=0.001 * k, r=terre.R)
    assert 0 < len(r.bouffees) <= chocs.MAX_BOUFFEES, len(r.bouffees)
    r.maj(3.0)
    assert r.bouffees == [], "les bouffées doivent disparaître"


# ------------------------------------------------------------------ accessibilité
def test_options_accessibilite():
    """« Secousses : aucune » coupe la secousse, l'arrêt sur image et le coup de zoom, mais le
    choc reste lisible ; « réduites » atténue ; « Flashs : non » remplace l'éclair blanc par une
    teinte orange ; jamais plus de trois éclairs blancs par seconde."""
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True
    r = chocs.Chocs()
    r.frapper("fort")
    assert r.trauma > 0.7 and r.en_arret() and r.echelle() > 1.01, (r.trauma, r.en_arret(), r.echelle())
    couleur, alpha = r.voile()
    assert couleur[1] > 200 and alpha > 150, "choc fort avec flashs : un éclair blanc"
    reglages.SECOUSSES = "reduites"
    r = chocs.Chocs()
    r.frapper("fort")
    assert 0.3 < r.trauma < 0.45, r.trauma
    assert 1.0 < r.echelle() < 1.02, r.echelle()
    reglages.SECOUSSES = "aucune"
    r = chocs.Chocs()
    terre = Univers(bac_a_sable=True).terre
    r.frapper("fort")
    r.frapper("moyen", corps=terre, lon=0.0, r=terre.R)
    assert r.trauma == 0.0 and not r.en_arret() and r.echelle() == 1.0, \
        "« aucune » : ni secousse, ni arrêt sur image, ni coup de zoom"
    assert r.voile() is not None, "sans secousse, l'explosion reste lisible (teinte)"
    assert len(r.bouffees) >= 6, "sans secousse, le gaz froid de la séparation reste visible"
    reglages.SECOUSSES, reglages.FLASHS = "fortes", False
    r = chocs.Chocs()
    r.frapper("fort")
    couleur, alpha = r.voile()
    assert couleur[1] < 170, "« flashs : non » remplace l'éclair blanc par une teinte orange"
    reglages.FLASHS = True
    r = chocs.Chocs()
    blancs = 0
    for _ in range(5):                                 # cinq explosions en un quart de seconde
        r.frapper("fort")
        blancs += r.voile()[0][1] > 200
        r.maj(0.05)
    assert blancs == 3, "au plus trois éclairs blancs par seconde (WCAG 2.3.1) : %d" % blancs
    r.maj(1.1)
    r.frapper("fort")
    assert r.voile()[0][1] > 200, "après une seconde sans éclair, le compte repart"
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True


def test_reglages_effets():
    """Les deux réglages tournent, se gardent d'une session à l'autre, et un vieux
    reglages.json (sans eux) donne « fortes » et flashs autorisés."""
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True
    reglages.changer_secousses()
    assert reglages.SECOUSSES == "reduites"
    reglages.changer_secousses()
    assert reglages.SECOUSSES == "aucune"
    reglages.changer_secousses()
    assert reglages.SECOUSSES == "fortes"
    reglages.basculer_flashs()
    assert reglages.FLASHS is False
    reglages.basculer_flashs()
    assert reglages.FLASHS is True
    reglages.SECOUSSES = "aucune"
    reglages.basculer_flashs()
    reglages.charger()
    assert reglages.SECOUSSES == "aucune" and reglages.FLASHS is False, "les réglages ne survivent pas"
    with open(reglages._chemin(), "w", encoding="utf-8") as f:
        json.dump({"aides": False, "son": "tout"}, f)
    reglages.charger()
    assert reglages.SECOUSSES == "fortes" and reglages.FLASHS is True, "vieux réglages : valeurs par défaut"
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True


def test_options_affichees_et_cliquables():
    """L'écran Options propose les deux réglages ; en 4:3 (720 × 540), tous ses boutons
    tiennent dans l'écran ; un appui change le réglage."""
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True
    app = app_()
    app.aller_menu()
    sc = app.scene
    sc.dessiner(app.ecran)
    next(b for b in sc.boutons if b.libelle == textes.t("options")).action()
    sc.dessiner(app.ecran)
    libelles = [b.libelle for b in sc.boutons]
    assert any(textes.t("secousses_fortes") in lib for lib in libelles), libelles
    assert any(textes.t("oui") in lib and "Flash" in lib for lib in libelles), libelles
    l, h = app.ecran.get_size()
    assert (l, h) == (720, 540), (l, h)
    for b in sc.boutons:
        assert b.rect.left >= 0 and b.rect.top >= 0 and b.rect.right <= l and b.rect.bottom <= h, \
            "bouton hors écran : %s %s" % (b.libelle, b.rect)
    next(b for b in sc.boutons if textes.t("secousses_fortes") in b.libelle).action()
    assert reglages.SECOUSSES == "reduites"
    sc.dessiner(app.ecran)
    assert any(textes.t("secousses_reduites") in b.libelle for b in sc.boutons), "l'écran ne se met pas à jour"
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True


# ------------------------------------------------------------------ décollage
def test_decollage_gronde_et_poussiere():
    """Moteur allumé dans l'air dense près du sol : la caméra gronde (traumatisme au
    plancher, sous le palier « moyen ») et le jet soulève la poussière du sol, teintée
    comme lui et chassée sur les côtés. Avec « secousses : aucune », la caméra reste
    immobile mais la poussière reste. En haut, plus de grondement ni de poussière."""
    app, sc, u, v = en_vol()
    v.gaz = 1.0                                  # décollage : pose -> physique, l'écran gronde
    for _ in range(30):
        sc.maj(DT)
    assert v.mode == "physique", "la fusée doit avoir quitté le pas de tir"
    assert 0.15 < sc.chocs.trauma < 0.35, "grondement au pas de tir, sous le palier moyen : %.2f" % \
        sc.chocs.trauma
    attendue = chocs.poussiere_de(u.terre.couleur_sol)
    assert sc.chocs.bouffees, "le jet doit soulever la poussière du sol"
    b = sc.chocs.bouffees[-1]
    assert b[8] == attendue, b[8]
    assert abs(b[3]) > abs(b[4]), "la poussière part sur les côtés plus que vers le haut"
    reglages.SECOUSSES = "aucune"
    sc.chocs.trauma = 0.0
    n = len(sc.chocs.bouffees)
    for _ in range(12):
        sc.maj(DT)
    assert sc.chocs.trauma == 0.0, "« aucune » : pas de grondement"
    assert len(sc.chocs.bouffees) > n, "sans secousses, la poussière reste visible"
    reglages.SECOUSSES = "fortes"
    c = u.terre                                  # en haut : plus rien, même moteur allumé
    r = c.R + 6000.0
    w = c.vitesse_rotation
    v.x, v.y = 0.0, r
    v.vx, v.vy = -w * r, 150.0                   # vitesse du sol + 150 m/s vers le haut
    v.angle = pi / 2
    tourner(sc, 70)                              # la poussière meurt, le trauma retombe
    assert sc.chocs.trauma == 0.0 and not sc.chocs.bouffees, "les effets doivent s'éteindre"
    tourner(sc, 30)                              # moteur toujours poussé à 6 km : rien ne revient
    assert sc.chocs.trauma == 0.0 and not sc.chocs.bouffees, \
        "à 6 km : ni grondement ni poussière"


# ------------------------------------------------------------------ budget
def test_budget_image():
    """Pendant une explosion (secousse + teinte + poussière), une image coûte au plus 2 ms de
    plus qu'au repos, et reste sous 25 ms."""
    app, sc, u, v = en_vol()
    voisin = u.lancer("Voisin", ["capsule", "reservoir_m", "alize"])
    u.actif = v
    voisin.longitude = v.longitude + 0.00002
    voisin.cache_etat = (None, None)
    tourner(sc, 90)

    def duree(n):
        t0 = time.perf_counter()
        for _ in range(n):
            sc.dessiner(app.ecran)
        return (time.perf_counter() - t0) / n * 1000

    repos = min(duree(40) for _ in range(3))
    u._detruire(voisin, "essai")
    sc.maj(DT)
    assert sc.chocs.trauma > 0.5 and sc.chocs.voile() is not None
    choc = duree(20)
    print("   image au repos %.2f ms, pendant l'explosion %.2f ms" % (repos, choc))
    assert choc < 25.0, "image trop chère pendant un choc : %.1f ms" % choc
    assert choc <= repos + 2.0, "l'explosion coûte %.2f ms de trop" % (choc - repos)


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
    for f in ("sauvegarde.json", "reglages.json"):
        if os.path.exists(f):
            os.remove(f)
    reglages.SECOUSSES, reglages.FLASHS = "fortes", True
    if echecs:
        print("--- chocs : %d échec(s) : %s" % (len(echecs), ", ".join(echecs)))
        sys.exit(1)
    print("--- chocs : OK")
