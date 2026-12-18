# -*- coding: utf-8 -*-
"""Ciel et planètes vivantes : crépuscule, étoiles colorées, Voie lactée,
couche de nuages qui dérive, lumières des villes la nuit, eaux des côtes.

    python tests/test_ciel.py
"""
import os
import sys

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RACINE)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
pygame.init()
pygame.display.set_mode((640, 480))           # requis par Surface.convert()

from jeu import rendu
from jeu.rendu import Camera
from jeu.univers import Univers


def jour_au_vaisseau(u, v):
    """Éclairage solaire du vaisseau posé (la même formule que le rendu)."""
    from math import hypot
    e = u.etat(v)
    bx, by = u.position_corps(v.corps)
    r = hypot(e[0], e[1]) or 1.0
    ds = hypot(bx, by) or 1.0
    return max(0.06, min(1.0, 0.5 + 1.2 * (-(e[0] * bx + e[1] * by) / (r * ds))))


def trouve_les_heures(u, v):
    """Deux instants du premier jour : midi (jour plein) et crépuscule (Soleil bas)."""
    midi = soir = None
    for t in range(0, 90_000, 900):
        u.t = float(t)
        j = jour_au_vaisseau(u, v)
        if j >= 0.95 and midi is None:
            midi = float(t)
        if 0.18 <= j <= 0.42 and soir is None:
            soir = float(t)
    return midi, soir


def fond_depuis_pas_de_tir(u, t, taille=(640, 480)):
    """Le ciel dessiné par _fond pour un vaisseau posé au pas de tir, à l'instant t."""
    cam = Camera()
    cam.taille(*taille)
    u.t = float(t)
    ex, ey = u.position_absolue(u.actif)
    cam.x, cam.y = ex, ey
    cam.zoom = 4.0
    surf = pygame.Surface(taille).convert()
    surf.fill((0, 0, 0))
    rendu._fond(surf, u, cam)
    return surf


def test_crepuscule():
    """Quand le Soleil est bas, l'horizon du dégradé vire à l'orangé ; à midi, non."""
    u = Univers(bac_a_sable=True)
    u.lancer("Sonde", ["capsule"])
    v = u.actif
    midi, soir = trouve_les_heures(u, v)
    print("   midi t=%s (jour %.2f), crépuscule t=%s" % (midi, jour_au_vaisseau(u, v), soir))
    assert midi is not None and soir is not None, "les deux instants doivent exister"
    c_midi = fond_depuis_pas_de_tir(u, midi).get_at((320, 470))[:3]
    c_soir = fond_depuis_pas_de_tir(u, soir).get_at((320, 470))[:3]
    print("   horizon : midi %s, crépuscule %s" % (c_midi, c_soir))
    assert (c_soir[0] - c_soir[2]) >= (c_midi[0] - c_midi[2]) + 15, \
        "l'horizon au crépuscule doit tirer sur l'orange"


def test_etoiles():
    """Des centaines d'étoiles, dont des faibles fixes et des teintes des deux bouts du spectre."""
    assert len(rendu._ETOILES) >= 300, len(rendu._ETOILES)
    faibles = [e for e in rendu._ETOILES if e[2] <= 90 and e[3] == 1]
    assert len(faibles) >= 120, "les faibles doivent être nombreuses (et fixes)"
    bleus = [e for e in rendu._ETOILES if e[6] > 0]
    rouges = [e for e in rendu._ETOILES if e[6] < 0]
    print("   étoiles : %d, %d bleutées, %d rougeâtres" % (len(rendu._ETOILES), len(bleus), len(rouges)))
    assert bleus and rouges, "les deux teintes de température doivent exister"


def test_voie_lactee():
    """La bande laiteuse existe et s'allume dans le noir profond, en pivotant avec le ciel."""
    assert len(rendu._VOIE_LACTEE) >= 250, len(rendu._VOIE_LACTEE)

    def dessine(angle):
        cam = Camera()
        cam.taille(640, 480)
        cam.angle = angle
        surf = pygame.Surface((640, 480)).convert()
        surf.fill((0, 0, 0))
        rendu._dessiner_voie_lactee(surf, cam, 1.0)
        return sum(1 for x in range(0, 640, 4) for y in range(0, 480, 4)
                   if sum(surf.get_at((x, y))[:3]) > 25)

    n0 = dessine(0.0)
    n1 = dessine(1.2)
    print("   points lait : angle 0 -> %d, angle 1.2 -> %d" % (n0, n1))
    assert n0 > 20, "la Voie lactée doit s'allumer dans le noir"
    assert n0 != n1, "la bande doit pivoter avec la caméra"


def test_nuages():
    """Les corps avec air ont une couche de nuages pré-rendue qui dérive avec le temps."""
    u = Univers(bac_a_sable=True)
    terre = u.par_nom["Terre"]
    n = rendu._nuages_de(terre)
    visibles = sum(1 for x in range(0, 256, 3) for y in range(0, 256, 3) if n.get_at((x, y))[3] > 60)
    print("   nuages Terre : %d échantillons visibles" % visibles)
    assert visibles > 12, "la couche de nuages doit contenir des nuages"
    assert rendu._nuages_de(u.par_nom["Vénus"]) is not None
    a0 = rendu._angle_nuages(terre, 0.0)
    a1 = rendu._angle_nuages(terre, 1800.0)
    print("   angle nuages : t=0 %.4f, t=1800 %.4f" % (a0, a1))
    assert abs(a1 - a0) > 0.05, "les nuages doivent dériver avec le temps"
    assert rendu._nuages_de(u.par_nom["Lune"]) is None, "pas de nuages sans atmosphère"


def test_villes():
    """Les lumières des villes de la Terre brillent côté nuit et s'éteignent côté jour."""
    u = Univers(bac_a_sable=True)
    c = u.par_nom["Terre"]
    assert rendu._villes_de(c) is not None and len(rendu._villes_de(c)) >= 60
    cam = Camera()
    cam.taille(640, 480)
    cam.x, cam.y = u.position_corps(c)
    cam.zoom = 250.0 / c.R
    surf = pygame.Surface((640, 480)).convert()
    surf.fill((0, 0, 0))
    rendu._dessiner_corps(surf, u, cam, c, (0, 0, 0))
    bx, by = u.position_corps(c)
    sx, sy = cam.vers_ecran(bx, by)
    dx, dy = cam.direction_ecran(-bx, -by)
    n = (dx * dx + dy * dy) ** 0.5 or 1.0
    dx, dy = dx / n, dy / n

    def jaunes(cote):
        total = 0
        for x in range(0, 640, 2):
            for y in range(0, 480, 2):
                cc = surf.get_at((x, y))
                cote_pixel = (x - sx) * dx + (y - sy) * dy
                if cc[0] >= 200 and cc[0] - cc[2] >= 60 and cote_pixel * cote > 0:
                    total += 1
        return total

    nuit = jaunes(-1.0)      # côté anti-solaire : les lumières de la face nuit
    jour = jaunes(1.0)       # côté solaire : les lumières doivent y être éteintes
    print("   villes : %d pixels jaunes côté nuit, %d côté jour" % (nuit, jour))
    assert nuit >= 1, "des lumières doivent briller côté nuit"
    assert jour == 0, "les lumières doivent s'éteindre côté jour"


def test_cotes():
    """La texture de la Terre a un liseré d'eau claire le long des côtes."""
    u = Univers(bac_a_sable=True)
    c = u.par_nom["Terre"]
    tex = rendu._texture_corps(c)
    cible = rendu.melange(c.couleur, (235, 238, 245), 0.28)
    compte = sum(1 for x in range(0, 256, 2) for y in range(0, 256, 2)
                 if tex.get_at((x, y))[3] > 200
                 and max(abs(tex.get_at((x, y))[i] - cible[i]) for i in range(3)) < 30)
    print("   pixels d'eau claire : %d" % compte)
    assert compte >= 15, "les côtes doivent avoir leur liseré d'eau claire"


def test_budget():
    """Une image vue planète (texture + nuages + villes) reste dans le budget."""
    import time
    u = Univers(bac_a_sable=True)
    c = u.par_nom["Terre"]
    cam = Camera()
    cam.taille(1280, 720)
    cam.x, cam.y = u.position_corps(c)
    cam.zoom = 300.0 / c.R
    surf = pygame.Surface((1280, 720)).convert()
    for _ in range(20):
        rendu.dessiner_monde(surf, u, cam)
    deb = time.perf_counter()
    for _ in range(60):
        rendu.dessiner_monde(surf, u, cam)
    par_image = (time.perf_counter() - deb) / 60 * 1000
    print("--- %.1f ms par image (Terre vue de loin)" % par_image)
    assert par_image < 25.0, "une image vue planète ne doit pas dépasser 25 ms"


if __name__ == "__main__":
    test_crepuscule()
    test_etoiles()
    test_voie_lactee()
    test_nuages()
    test_villes()
    test_cotes()
    test_budget()
    print("--- ciel : OK")
