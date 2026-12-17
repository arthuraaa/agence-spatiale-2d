# -*- coding: utf-8 -*-
"""Lumière du bloc « Ombre et lumière » : nuit profonde, crépuscule, éclairage du
vaisseau côté Soleil, ombres portées, reflet sur l'océan.

    python tests/test_lumiere.py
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
from jeu.vaisseau import construire


def luminance(c):
    return (c[0] * 299 + c[1] * 587 + c[2] * 114) // 1000


def camera_sur(u, c, rp_ecran, taille=(640, 480)):
    cam = Camera()
    cam.taille(*taille)
    cam.x, cam.y = u.position_corps(c)
    cam.zoom = rp_ecran / c.R
    return cam


def pixel_vers_soleil(surf, u, cam, c, f):
    """Pixel à f*R du centre du corps : f > 0 côté Soleil, f < 0 côté nuit."""
    bx, by = u.position_corps(c)
    sx, sy = cam.vers_ecran(bx, by)
    dx, dy = cam.direction_ecran(-bx, -by)             # vers le Soleil, à l'écran
    n = (dx * dx + dy * dy) ** 0.5 or 1.0
    dx, dy = dx / n, dy / n
    px = int(sx + dx * f * c.R * cam.zoom)
    py = int(sy + dy * f * c.R * cam.zoom)
    return surf.get_at((px, py))[:3]


def test_nuit_profonde():
    """Côté nuit d'un disque : au moins 2,5 fois plus sombre que le côté jour."""
    u = Univers(bac_a_sable=True)
    for nom in ("Terre", "Lune"):
        c = u.par_nom[nom]
        cam = camera_sur(u, c, 250.0)
        surf = pygame.Surface((640, 480)).convert()
        surf.fill((0, 0, 0))
        rendu._dessiner_corps(surf, u, cam, c, (0, 0, 0))
        jour = luminance(pixel_vers_soleil(surf, u, cam, c, 0.7))
        nuit = luminance(pixel_vers_soleil(surf, u, cam, c, -0.7))
        print("   %s : jour %d, nuit %d" % (nom, jour, nuit))
        assert nuit <= jour * 0.4, "%s : la nuit doit être vraiment sombre (%d vs %d)" % (nom, nuit, jour)


def test_crepuscule():
    """Bande orangée le long du terminateur pour les corps avec air, pas pour les autres."""
    surf_a = pygame.Surface((300, 300)).convert()
    surf_a.fill((150, 160, 190))
    rendu._ombre_nuit(surf_a, 150, 150, 120.0, 0.0, crepuscule=True)
    surf_b = pygame.Surface((300, 300)).convert()
    surf_b.fill((150, 160, 190))
    rendu._ombre_nuit(surf_b, 150, 150, 120.0, 0.0, crepuscule=False)
    # a0 = 0 : la nuit est vers +x. Nuit à +0.7R = (234, 150) ; bord jour à -0.15R = (132, 150)
    nuit_a = luminance(surf_a.get_at((234, 150))[:3])
    nuit_b = luminance(surf_b.get_at((234, 150))[:3])
    assert nuit_a <= nuit_b < luminance((150, 160, 190)), "l'ombre doit assombrir le côté nuit"
    a = surf_a.get_at((132, 150))[:3]
    b = surf_b.get_at((132, 150))[:3]
    print("   bord jour : avec air %s, sans air %s" % (a, b))
    assert (a[0] - a[2]) >= (b[0] - b[2]) + 6, "le bord jour doit être teinté d'orange côté atmosphère"
    assert luminance(a) >= luminance(b), "le crépuscule ne doit pas assombrir le bord jour"


def test_ombre_portee():
    """Un vaisseau près du sol projette une ombre à l'opposé du Soleil ; en altitude, plus rien."""
    v = construire("Ombre", ["capsule", "reservoir_m"], None)
    R = 17374.0
    u = type("U", (), {})()
    u.etat = lambda x: (R + 4.0, 0.0, 0.0, 0.0)
    u.altitude = lambda x: 4.0
    u.position_corps = lambda c: (0.0, 0.0)
    v.corps = type("C", (), {"R": R, "gazeux": False})()
    cam = Camera()
    cam.taille(400, 300)
    cam.x, cam.y = R + 4.0, 0.0
    cam.zoom = 6.0
    surf = pygame.Surface((400, 300)).convert()
    surf.fill((90, 110, 80))
    avant = sum(luminance(surf.get_at((x, y))) for x in range(0, 400, 6) for y in range(0, 300, 6))
    rendu._ombre_portee(surf, u, cam, v, v.geometrie())
    apres = sum(luminance(surf.get_at((x, y))) for x in range(0, 400, 6) for y in range(0, 300, 6))
    assert apres < avant, "l'ombre doit assombrir le sol près du vaisseau"
    # à 200 m d'altitude, l'ombre s'est effacée
    u.altitude = lambda x: 200.0
    surf2 = pygame.Surface((400, 300)).convert()
    surf2.fill((90, 110, 80))
    rendu._ombre_portee(surf2, u, cam, v, v.geometrie())
    assert sum(luminance(surf2.get_at((x, y))) for x in range(0, 400, 6) for y in range(0, 300, 6)) == avant, \
        "pas d'ombre marquée à 200 m"
    # corps gazeux : jamais d'ombre (pas de sol)
    v.corps = type("C", (), {"R": R, "gazeux": True})()
    surf3 = pygame.Surface((400, 300)).convert()
    surf3.fill((90, 110, 80))
    u.altitude = lambda x: 4.0
    rendu._ombre_portee(surf3, u, cam, v, v.geometrie())
    assert sum(luminance(surf3.get_at((x, y))) for x in range(0, 400, 6) for y in range(0, 300, 6)) == avant, \
        "pas d'ombre sur un géant gazeux"


def test_hublots_nuit():
    """La nuit, le hublot de la capsule s'allume (couleur chaude) ; le jour il reste sombre."""
    v = construire("Fenetres", ["capsule", "reservoir_m"], None)
    g = v.geometrie()

    def dessine(jour):
        surf = pygame.Surface((120, 420)).convert()
        surf.fill((0, 0, 0))
        rendu.dessiner_pile(surf, v, g, (60.0, 210.0), (0.0, -1.0), (30.0, 0.0), jour=jour)
        return surf

    def pixels_chauds(surf):
        return sum(1 for x in range(0, 120, 2) for y in range(0, 420, 2)
                   if (lambda c: c[0] > 180 and c[0] - c[2] > 70 and c[1] > 160)(surf.get_at((x, y))))

    jour = pixels_chauds(dessine(1.0))
    nuit = pixels_chauds(dessine(0.15))
    print("   hublots chauds : jour %d, nuit %d" % (jour, nuit))
    assert jour == 0, "aucun hublot allumé en plein jour"
    assert nuit >= 1, "la nuit, le hublot doit s'allumer"


def test_eclairage_directionnel():
    """Avec un Soleil à droite : le flanc gauche est assombri, le flanc droit pas plus sombre."""
    v = construire("Eclairage", ["reservoir_m"], None)
    g = v.geometrie()

    def dessine(soleil):
        surf = pygame.Surface((160, 420)).convert()
        surf.fill((0, 0, 0))
        rendu.dessiner_pile(surf, v, g, (80.0, 210.0), (0.0, -1.0), (30.0, 0.0), soleil=soleil)
        return surf

    neutre = dessine(None)
    avec = dessine((1.0, 0.0))
    ombre_avant = neutre.get_at((80 - 10, 210))[:3]
    ombre_apres = avec.get_at((80 - 10, 210))[:3]
    print("   flanc ombre : %s -> %s" % (ombre_avant, ombre_apres))
    assert luminance(ombre_apres) <= luminance(ombre_avant) - 12, "le flanc opposé au Soleil doit s'assombrir"
    bord_avant = neutre.get_at((80 + 24, 210))[:3]
    bord_apres = avec.get_at((80 + 24, 210))[:3]
    assert luminance(bord_apres) >= luminance(bord_avant) - 5, "le flanc éclairé ne doit pas s'assombrir"


def test_reflet_ocean():
    """Le reflet du Soleil éclaircit l'océan autour du point subsolaire, rien hors du disque."""
    u = Univers(bac_a_sable=True)
    c = u.par_nom["Terre"]
    cam = camera_sur(u, c, 300.0)
    surf = pygame.Surface((640, 480)).convert()
    surf.fill(c.couleur)
    rendu._reflet_ocean(surf, u, cam, c)
    bx, by = u.position_corps(c)
    sx, sy = cam.vers_ecran(bx, by)
    dx, dy = cam.direction_ecran(-bx, -by)
    n = (dx * dx + dy * dy) ** 0.5 or 1.0
    dx, dy = dx / n, dy / n
    pres = [surf.get_at((int(sx + dx * f * 300), int(sy + dy * f * 300)))[:3] for f in (0.0, 0.05, 0.1)]
    x0, y0 = int(sx + dx * 0.1 * 300), int(sy + dy * 0.1 * 300)
    zone = [surf.get_at((x0 + i, y0 + j))[:3] for i in range(-12, 13, 2) for j in range(-12, 13, 2)]
    lum_zone = sum(luminance(p) for p in zone) / len(zone)
    eclaircis = sum(1 for p in zone if luminance(p) > luminance(c.couleur) + 8)
    print("   zone subsolaire : moyenne +%.1f, %d pixels éclaircis" % (lum_zone - luminance(c.couleur), eclaircis))
    assert eclaircis >= 2 and lum_zone > luminance(c.couleur) + 2, "le chemin solaire doit éclaircir l'océan"
    assert surf.get_at((10, 10))[:3] == c.couleur, "le reflet ne doit pas sortir du disque"


def test_budget_sol():
    """Une image complète au pas de tir reste dans le budget (l'ajout doit être quasi gratuit)."""
    import time
    from math import hypot
    u = Univers(bac_a_sable=True)
    cam = Camera()
    cam.taille(1280, 720)
    bx, by = u.position_corps(u.terre)
    d = hypot(bx, by)
    cam.x = bx + (u.terre.R + 30.0) * bx / d
    cam.y = by + (u.terre.R + 30.0) * by / d
    cam.zoom = 4.0
    surf = pygame.Surface((1280, 720)).convert()
    for _ in range(20):
        rendu.dessiner_monde(surf, u, cam)
    deb = time.perf_counter()
    for _ in range(60):
        rendu.dessiner_monde(surf, u, cam)
    par_image = (time.perf_counter() - deb) / 60 * 1000
    print("--- %.1f ms par image (pas de tir, zoom 4)" % par_image)
    assert par_image < 25.0, "une image au sol ne doit pas dépasser 25 ms"


if __name__ == "__main__":
    test_nuit_profonde()
    test_crepuscule()
    test_ombre_portee()
    test_hublots_nuit()
    test_eclairage_directionnel()
    test_reflet_ocean()
    test_budget_sol()
    print("--- lumière : OK")
