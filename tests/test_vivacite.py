# -*- coding: utf-8 -*-
"""L'interface vivante (bloc « punch ») : bouton enfoncé 90 ms, entrée des panneaux et de
la bulle en fondu + glissement, pop des messages frais.

    python tests/test_vivacite.py
"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["AGENCE_LANGUE"] = "fr"
os.environ.setdefault("AGENCE_ECRAN", "1440x1080")     # 4:3 : le plus petit écran tactile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import pygame

import main as jeu_main
from jeu import interface, reglages, tutoriel

DT = 1 / 60.0

_APP = {}


def app_():
    if "app" not in _APP:
        _APP["app"] = jeu_main.Application(tactile=True)
    return _APP["app"]


class Horloge:
    """L'horloge réelle de l'interface (interface.maintenant), réglable par les tests."""

    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def avance(self, dt):
        self.t += dt


def pixels(surf):
    return pygame.image.tobytes(surf, "RGBA")


def en_vol(horloge):
    reglages.AIDES = True
    app = app_()
    app.nouvelle_partie(True)
    app.scene.lancer()
    app.aller_vol()
    sc = app.scene
    sc.dessiner(app.ecran)               # une image au repos, pour la caméra et le HUD
    sc.dessiner(app.ecran)
    interface.maintenant = horloge
    return app, sc


# ------------------------------------------------------------------ boutons
def test_bouton_enfonce_90ms():
    """Un clic enfonce le bouton 90 ms (dessin différent), puis il reprend son dessin
    normal ; un bouton inactif ne s'enfonce pas."""
    horloge = Horloge()
    interface.maintenant = horloge
    pygame.display.set_mode((10, 10))    # pour .convert() (pilote factice)
    pygame.font.init()                   # texte() a besoin des polices
    fond = (9, 12, 20)
    vu = pygame.Surface((200, 40)).convert()
    b = interface.Bouton((10, 5, 120, 30), "Essai", lambda: None)
    vu.fill(fond)
    b.dessiner(vu, (-50, -50))
    normal = pixels(vu)
    b.clic((40, 20))                     # le clic presse le bouton
    vu.fill(fond)
    b.dessiner(vu, (-50, -50))
    enfonce = pixels(vu)
    assert enfonce != normal, "le bouton doit se dessiner enfoncé juste après le clic"
    horloge.avance(0.05)
    vu.fill(fond)
    b.dessiner(vu, (-50, -50))
    assert pixels(vu) == enfonce, "toujours enfoncé à +50 ms"
    horloge.avance(0.05)
    vu.fill(fond)
    b.dessiner(vu, (-50, -50))
    assert pixels(vu) == normal, "à +100 ms le bouton doit être rendu à sa place"
    i = interface.Bouton((10, 5, 120, 30), "Mort", lambda: None, actif=False)
    avant = horloge.t
    i.clic((40, 20))
    assert horloge.t == avant, "un bouton inactif ne note pas d'appui"
    vu.fill(fond)
    i.dessiner(vu, (40, 20))
    assert pixels(vu) != enfonce, "un bouton inactif se dessine grisé, pas enfoncé"


# ------------------------------------------------------------------ panneaux
def test_panneau_entree_fondu_glisse():
    """Un panneau qui s'ouvre entre en glissant et en fondu : le dessin des premières
    images diffère du dessin installé, et les boutons restent cliquables pendant
    l'entrée (à leur place finale)."""
    horloge = Horloge()
    app, sc = en_vol(horloge)
    sc.ouvrir("pause")
    horloge.avance(0.02)                 # entrée à peine commencée
    sc.dessiner(app.ecran)
    en_cours = pixels(app.ecran)
    assert sc.boutons, "le panneau doit déjà avoir ses boutons pendant l'entrée"
    horloge.avance(0.25)                 # installé
    sc.dessiner(app.ecran)
    installe = pixels(app.ecran)
    assert en_cours != installe, "le panneau doit coulisser puis se poser"
    horloge.avance(0.02)
    sc.dessiner(app.ecran)
    assert pixels(app.ecran) == installe, "une fois posé, le dessin ne bouge plus"
    b = next(b for b in sc.boutons if b.libelle == "Reprendre")
    assert b.clic(b.rect.center), "les boutons restent cliquables pendant l'entrée"


def test_bulle_entree():
    """La bulle du tutoriel entre elle aussi en coulissant : dans les premières images,
    des milliers de pixels diffèrent (fondu + glissement), pas juste le clignotement."""
    horloge = Horloge()
    app, sc = en_vol(horloge)
    tutoriel.demarrer(app, "decollage")
    sc = app.scene                       # demarrer peut changer d'écran (hangar)
    sc.dessiner(app.ecran)
    horloge.avance(0.02)
    sc.dessiner(app.ecran)
    en_cours = pixels(app.ecran)
    horloge.avance(0.25)
    sc.dessiner(app.ecran)
    installe = pixels(app.ecran)
    differents = sum(a != b for a, b in zip(en_cours, installe))
    print("   bulle : %d octets différents pendant l'entrée" % differents)
    assert differents > 5000, "la bulle doit entrer en coulissant (%d octets)" % differents


# ------------------------------------------------------------------ messages
def test_message_pop():
    """Un message frais s'affiche en grand puis reprend sa taille ; à 320 ms le pop est
    fini et le message ne bouge plus."""
    horloge = Horloge()
    app, sc = en_vol(horloge)
    u = sc.u
    debut = pixels(app.ecran)
    u.dire("Mission accomplie : essai", (120, 230, 140), 5)
    sc.dessiner(app.ecran)
    frais = pixels(app.ecran)
    assert frais != debut, "le message doit apparaître"
    u._periodique(0.02)
    sc.dessiner(app.ecran)
    encore = pixels(app.ecran)
    assert encore != frais, "à 20 ms le message doit encore rapetisser"
    u._periodique(0.30)
    sc.dessiner(app.ecran)
    pose = pixels(app.ecran)
    assert pose != encore, "à 320 ms le pop est fini"
    horloge.avance(0.1)
    sc.dessiner(app.ecran)
    assert pixels(app.ecran) == pose, "une fois posé, le message ne bouge plus"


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
            try:
                os.remove(f)
            except OSError:
                pass
    print("--- vivacité : %s" % ("OK" if not echecs else "%d échec(s) : %s" % (
        len(echecs), ", ".join(echecs))))
    sys.exit(1 if echecs else 0)
