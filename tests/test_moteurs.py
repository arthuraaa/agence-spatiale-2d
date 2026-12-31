# -*- coding: utf-8 -*-
"""Moteurs et anneaux : diamants de Mach, traînée de fumée (bornée, purgée par
le retour 30 s), halo solaire pré-rendu, anneaux en annelets avec division.

    python tests/test_moteurs.py
"""
import os
import random
import sys

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RACINE)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
pygame.init()
pygame.display.set_mode((640, 480))           # requis par Surface.convert()

from jeu import rendu, sauvegarde
from jeu.rendu import Camera
from jeu.univers import Univers


def test_diamants_mach():
    """La flamme montre des diamants de Mach dans l'air dense, pas dans le vide."""

    def dessine(vide):
        random.seed(42)                       # la flamme scintille : on fixe le hasard
        surf = pygame.Surface((200, 400)).convert()
        surf.fill((0, 0, 0))

        def P(x, y):                          # bouche à (100, 380), jet vers y négatif
            return (100 + x, 380 + y)

        rendu._flamme(surf, P, 12.0, 0.0, 20.0, 1.0, vide)
        return surf

    def blancs(surf, zone):
        x0, y0, x1, y1 = zone
        return sum(1 for x in range(x0, x1, 2) for y in range(y0, y1, 2)
                   if surf.get_at((x, y))[0] > 240 and surf.get_at((x, y))[1] > 240
                   and surf.get_at((x, y))[2] > 200)

    # la bande couvre la zone des diamants pour toute longueur de jet (66 à 90)
    bande = (60, 312, 140, 369)
    air = blancs(dessine(0.2), bande)
    espace = blancs(dessine(1.0), bande)
    print("   diamants : %d pixels blancs dans l'air, %d dans le vide" % (air, espace))
    assert air - espace >= 3, "les diamants de Mach doivent briller dans l'air dense"


def test_fumee():
    """La traînée : émise dans l'air dense, bornée à 60 bouffées, purgée par le retour 30 s."""
    u = Univers(bac_a_sable=True)
    u.lancer("Fumeur", ["capsule", "reservoir_m", "alize"])
    v = u.actif
    from math import cos, sin, pi
    v.x = (u.terre.R + 10.0) * cos(pi / 2)    # état physique cohérent : au-dessus du pas de tir
    v.y = (u.terre.R + 10.0) * sin(pi / 2)
    v.mode = "physique"                       # forcé : la physique ne tourne pas ici
    v.gaz = 1.0
    cam = Camera()
    cam.taille(400, 300)
    cam.x, cam.y = u.position_absolue(v)
    cam.zoom = 3.0
    surf = pygame.Surface((400, 300)).convert()
    for _ in range(240):
        rendu.dessiner_monde(surf, u, cam, 1.0 / 60.0)
    print("   bouffées après 240 images : %d" % len(u.fumee))
    assert 0 < len(u.fumee) <= 40, "la traînée doit exister et rester bornée"
    # le retour 30 s (relit un instantané) repart sans fumée
    u2 = sauvegarde.dict_vers_univers(sauvegarde.univers_vers_dict(u))
    assert len(u2.fumee) == 0, "la fumée doit disparaître au retour 30 s"


def test_halo():
    """Le halo solaire pré-rendu : photosphère opaque, lueur qui s'éteint au bord."""
    h = rendu._halo_solaire()
    n = h.get_width()
    centre = h.get_at((n // 2, n // 2))
    lueur = h.get_at((n // 2 + int(n * 0.40), n // 2))
    dehors = h.get_at((2, 2))
    print("   halo : centre %s, lueur %s, dehors %s" % (centre, lueur, dehors))
    assert centre[3] == 255, "la photosphère doit être opaque"
    assert 0 < lueur[3] < 200, "la lueur doit s'estomper autour du disque"
    assert dehors[3] == 0, "rien hors du halo"
    # la lueur se voit autour du disque dans une vraie image
    u = Univers(bac_a_sable=True)
    c = u.par_nom["Soleil"]
    cam = Camera()
    cam.taille(640, 480)
    cam.x, cam.y = u.position_corps(c)
    cam.zoom = 150.0 / c.R
    surf = pygame.Surface((640, 480)).convert()
    surf.fill((0, 0, 0))
    rendu._dessiner_corps(surf, u, cam, c, (0, 0, 0))
    px = surf.get_at((int(320 + 150 * 1.8), 240))[:3]
    print("   lueur à 1.8R : %s" % (px,))
    assert sum(px) > 25, "la lueur du halo doit se voir autour du disque"


def test_anneaux():
    """Les anneaux : annelets visibles, division de Cassini percée, nuit sombre."""
    u = Univers(bac_a_sable=True)
    c = u.par_nom["Saturne"]
    tex = rendu._anneaux_de(c)
    n = tex.get_width()
    centre = n // 2
    R = centre - 1.0
    r_int, r_ext = c.anneaux[0], c.anneaux[1]

    def au(f, angle=0.0):
        """Alpha du pixel à la fraction f entre les deux bords des anneaux."""
        r = (r_int + (r_ext - r_int) * f) / r_ext
        x = int(centre + R * r * pygame.math.Vector2(1, 0).rotate(
            -angle * 180.0 / 3.14159).x)
        y = int(centre + R * r * pygame.math.Vector2(1, 0).rotate(
            -angle * 180.0 / 3.14159).y)
        return tex.get_at((x, y))[3]

    plein = max(au(0.35, a * 0.8) for a in range(8))
    cassini = au(0.77)
    print("   anneaux : alpha max à 0.35 %d, dans Cassini %d" % (plein, cassini))
    assert plein > 60, "les annelets doivent être visibles"
    assert cassini < plein * 0.4, "la division de Cassini doit percer les anneaux"
    assert tex.get_at((centre, centre))[3] == 0, "le centre doit rester percé"
    # la nuit s'étend jusqu'aux anneaux : face nuit sombre, face jour éclairée
    cam = Camera()
    cam.taille(900, 900)
    cam.x, cam.y = u.position_corps(c)
    cam.zoom = 140.0 / c.R
    surf = pygame.Surface((900, 900)).convert()
    surf.fill((0, 0, 0))
    rendu._dessiner_corps(surf, u, cam, c, (0, 0, 0))
    bx, by = u.position_corps(c)
    sx, sy = cam.vers_ecran(bx, by)
    dx, dy = cam.direction_ecran(-bx, -by)
    nn = (dx * dx + dy * dy) ** 0.5 or 1.0
    dx, dy = dx / nn, dy / nn

    def lum(f, cote):
        r = c.R * cam.zoom * (c.anneaux[0] + (c.anneaux[1] - c.anneaux[0]) * f)
        cc = surf.get_at((int(sx + dx * cote * r), int(sy + dy * cote * r)))
        return (cc[0] * 299 + cc[1] * 587 + cc[2] * 114) // 1000

    nuit, jour = lum(0.70, -1.0), lum(0.70, 1.0)
    print("   anneau à 0.70 : nuit %d, jour %d" % (nuit, jour))
    assert nuit < jour * 0.45, "la face nuit des anneaux doit être sombre"


def test_budget():
    """Saturne et ses anneaux restent dans le budget."""
    import time
    u = Univers(bac_a_sable=True)
    c = u.par_nom["Saturne"]
    cam = Camera()
    cam.taille(1280, 720)
    cam.x, cam.y = u.position_corps(c)
    cam.zoom = 140.0 / c.R
    surf = pygame.Surface((1280, 720)).convert()
    for _ in range(20):
        rendu.dessiner_monde(surf, u, cam)
    deb = time.perf_counter()
    for _ in range(60):
        rendu.dessiner_monde(surf, u, cam)
    par_image = (time.perf_counter() - deb) / 60 * 1000
    print("--- %.1f ms par image (Saturne et ses anneaux)" % par_image)
    assert par_image < 25.0, "une image Saturne ne doit pas dépasser 25 ms"


def test_fumee_reste_pres_de_la_fusee():
    """La traînée reste autour de la fusée : ses bouffées vivent dans le repère du sol.
    (Rangées en coordonnées absolues, elles restaient sur place pendant que la Terre,
    à 3 km/s autour du Soleil, emportait la fusée : aucune n'était jamais visible.)"""
    from math import cos, sin, pi, hypot
    u = Univers(bac_a_sable=True)
    u.lancer("Fumeur", ["capsule", "reservoir_m", "alize"])
    v = u.actif
    v.x, v.y = (u.terre.R + 300.0) * cos(pi / 2), (u.terre.R + 300.0) * sin(pi / 2)
    v.mode = "physique"                       # la physique tourne : la Terre file sur son orbite
    v.gaz = 1.0
    cam = Camera()
    cam.taille(400, 300)
    cam.zoom = 3.0
    surf = pygame.Surface((400, 300)).convert()
    for _ in range(60):                       # une seconde de montée, moteur allumé
        u.avancer(1 / 60)
        cam.x, cam.y = u.position_absolue(v)
        rendu.dessiner_monde(surf, u, cam, 1.0 / 60.0)
    assert len(u.fumee) >= 8, "pas de traînée : %d bouffée(s)" % len(u.fumee)
    ax, ay = u.position_absolue(v)
    g = v.geometrie()
    bx, by = ax - cos(v.angle) * g.longueur * 0.5, ay - sin(v.angle) * g.longueur * 0.5
    d = sorted(hypot(x - bx, y - by) for x, y in (rendu.position_fumee(u, f) for f in u.fumee))
    print("   traînée : %d bouffées, de %.0f à %.0f m du pied de la fusée" % (len(d), d[0], d[-1]))
    assert d[0] < 30.0, "la plus jeune bouffée est à %.0f m du pied" % d[0]
    assert d[-1] < 250.0, "la plus ancienne bouffée est à %.0f m : la traînée est abandonnée" % d[-1]


if __name__ == "__main__":
    test_diamants_mach()
    test_fumee()
    test_fumee_reste_pres_de_la_fusee()
    test_halo()
    test_anneaux()
    test_budget()
    print("--- moteurs : OK")
