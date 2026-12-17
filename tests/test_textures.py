# -*- coding: utf-8 -*-
"""Textures du rendu : planètes pré-rendues (déterministes), cache borné sans
rotozoom superflu, rotation correcte des textures (miroir compris), décor de
sol déterministe qui varie d'un endroit à l'autre, détails des pièces.

    python tests/test_textures.py
"""
import os
import sys
import time
from math import cos, sin, pi
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import pygame
pygame.init()
pygame.display.set_mode((1200, 540))

from jeu import rendu
from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu.constantes import TEX_PLANETE

ROUGE_GTR = (190, 90, 70)          # la Grande Tache rouge de Jupiter (corps.py)


def pixels(surf):
    """La surface en octets RGBA (tobytes, vieux nom en secours)."""
    conv = getattr(pygame.image, "tobytes", None) or pygame.image.tostring
    return conv(surf, "RGBA")


def chercher_pixel(surf, centre, cible, demi=6, tol=40):
    """Cherche près de `centre` un pixel proche de `cible` ; renvoie la plus
    petite distance trouvée (grande si rien ne ressemble)."""
    cx, cy = int(centre[0]), int(centre[1])
    meilleur = 999.0
    for x in range(cx - demi, cx + demi + 1):
        for y in range(cy - demi, cy + demi + 1):
            if 0 <= x < surf.get_width() and 0 <= y < surf.get_height():
                p = surf.get_at((x, y))
                meilleur = min(meilleur, max(abs(p[i] - cible[i]) for i in range(3)))
    return meilleur


def dessine_jupiter(mx):
    """Univers + caméra cadrée sur Jupiter (200 px de rayon), miroir imposé
    (mx=1 : sans miroir, mx=-1 : vue du jeu, miroir horizontal)."""
    u = Univers(bac_a_sable=True)
    u.vaisseaux = []               # on veut juste les corps, pas la station
    u.t = 2525.0                   # Grande Tache rouge côté jour : la nuit, désormais profonde, l'assombrirait
    j = u.par_nom["Jupiter"]
    cam = rendu.Camera()
    cam.taille(1200, 540)
    cam.zoom = 200.0 / j.R
    bx, by = u.position_corps(j)
    cam.x, cam.y = bx + 400.0 / cam.zoom, by
    cam._mx = mx
    return u, cam, j


def grande_tache_ecran(u, cam, j):
    """Position écran théorique du centre de la Grande Tache rouge."""
    bx, by = u.position_corps(j)
    rot = j.angle_rotation(u.t)
    tx = bx + j.R * 0.70 * cos(2.0 + rot)
    ty = by + j.R * 0.70 * sin(2.0 + rot)
    return cam.vers_ecran(tx, ty)


def test_texture_deterministe_et_types():
    """Chaque corps a une texture carrée, cachée, déterministe ; les types de
    corps se distinguent (anneaux de nuages, cratères, calotte polaire)."""
    u = Univers(bac_a_sable=True)
    lune = rendu._texture_corps(u.par_nom["Lune"])
    assert lune is rendu._texture_corps(u.par_nom["Lune"]), "texture mise en cache"
    assert lune.get_size() == (TEX_PLANETE, TEX_PLANETE)
    assert lune.get_at((TEX_PLANETE // 2, TEX_PLANETE // 2))[:3] != (0, 0, 0), "disque plein au centre"
    assert lune.get_at((2, 2))[3] == 0, "hors du disque : transparent"
    # deux générations indépendantes : les mêmes octets (graine fixe)
    mars = rendu._texture_corps(u.par_nom["Mars"])
    assert mars.get_size() == (TEX_PLANETE, TEX_PLANETE)
    # Jupiter : plusieurs teintes le long de la verticale = bandes de nuages
    jup = rendu._texture_corps(u.par_nom["Jupiter"])
    teintes = {jup.get_at((128, y))[:3] for y in range(20, 236, 4)
               if jup.get_at((128, y))[3] > 200}
    assert len(teintes) >= 4, teintes
    # la Terre : calotte polaire blanche au centre
    terre = rendu._texture_corps(u.par_nom["Terre"])
    p = terre.get_at((128, 128))
    assert max(abs(p[i] - (240, 244, 250)[i]) for i in range(3)) < 40, p
    # la Lune : beaucoup de teintes dans le disque = cratères et mers
    teintes_lune = {lune.get_at((x, y))[:3]
                    for x in range(40, 216, 6) for y in range(40, 216, 6)
                    if lune.get_at((x, y))[3] > 200}
    assert len(teintes_lune) >= 8, len(teintes_lune)


def test_cache_et_rotation():
    """Image stable : zéro rotozoom (cache) ; un quart de tour de Jupiter fait
    tourner la Grande Tache rouge avec la planète, au bon endroit."""
    u, cam, j = dessine_jupiter(mx=1)                    # d'abord sans miroir
    surf = pygame.Surface((1200, 540)).convert()
    compte = {"n": 0, "grosses": 0}
    orig = pygame.transform.rotozoom

    def espion(source, angle, echelle):
        compte["n"] += 1
        if source.get_width() == TEX_PLANETE and source.get_height() == TEX_PLANETE:
            compte["grosses"] += 1
        return orig(source, angle, echelle)

    pygame.transform.rotozoom = espion
    try:
        rendu.dessiner_monde(surf, u, cam, 0.0)
        n1 = compte["n"]
        assert compte["grosses"] >= 1, "la texture de Jupiter doit être rotozoomée"
        assert chercher_pixel(surf, grande_tache_ecran(u, cam, j), ROUGE_GTR) < 40, \
            "tache rouge au bon endroit (rotation propre nulle)"
        # image stable : rien de neuf, tout vient du cache
        rendu.dessiner_monde(surf, u, cam, 0.0)
        rendu.dessiner_monde(surf, u, cam, 0.0)
        assert compte["n"] == n1, "image stable : aucun rotozoom de plus"
    finally:
        pygame.transform.rotozoom = orig


def test_rotation_texture():
    """La texture blitée tourne exactement comme les taches du dessin direct :
    quart de tour et demi-tour de rotation propre, avec et sans miroir."""
    u, cam, j = dessine_jupiter(mx=1)
    bx, by = u.position_corps(j)
    surf = pygame.Surface((1200, 540)).convert()
    for mx in (1, -1):
        cam._mx = mx
        cx, cy = cam.vers_ecran(bx, by)      # le centre écran dépend du miroir
        for rot in (0.0, pi / 2, pi):
            surf.fill((0, 0, 0))
            rendu._texture_ecran(surf, cam, j, cx, cy, 200.0, rot)
            attendu = cam.vers_ecran(bx + j.R * 0.70 * cos(2.0 + rot),
                                     by + j.R * 0.70 * sin(2.0 + rot))
            trouve = chercher_pixel(surf, attendu, ROUGE_GTR)
            assert trouve < 40, "GTR absente là où elle doit être (mx=%s, rot=%.2f)" % (mx, rot)


def test_rotation_avec_miroir():
    """Vue du jeu (miroir horizontal) : la tache reste au bon endroit."""
    u, cam, j = dessine_jupiter(mx=-1)
    surf = pygame.Surface((1200, 540)).convert()
    rendu.dessiner_monde(surf, u, cam, 0.0)
    assert chercher_pixel(surf, grande_tache_ecran(u, cam, j), ROUGE_GTR) < 40, \
        "tache rouge au bon endroit malgré le miroir"


def test_perfs():
    """60 images de vue planète : chaque image dans un budget raisonnable."""
    u, cam, j = dessine_jupiter(mx=-1)                   # miroir du jeu
    surf = pygame.Surface((1200, 540)).convert()
    rendu.dessiner_monde(surf, u, cam, 0.0)              # échauffement du cache
    deb = time.perf_counter()
    for _ in range(60):
        rendu.dessiner_monde(surf, u, cam, 0.0)
    par_image = (time.perf_counter() - deb) / 60
    print("--- %.1f ms par image (vue planète)" % (par_image * 1000))
    assert par_image < 0.05, "une image de vue planète ne doit pas dépasser 50 ms"


def test_decor_sol():
    """Le décor près du sol est déterministe, et change d'un endroit à l'autre."""
    u = Univers(bac_a_sable=True)
    lune = u.par_nom["Lune"]
    cam = rendu.Camera()
    cam.taille(300, 200)
    cam.zoom = 6.0                                       # mode « près » garanti
    u.t = 1000.0
    esp = 100.0                                          # esp de _decor_sol pour ce zoom
    rot = lune.angle_rotation(u.t)
    bx, by = u.position_corps(lune)                      # la Lune n'est pas à l'origine
    k = int(0.4 * lune.R / esp)
    lon = k * esp / lune.R + rot                         # la colonne k tombe sous la caméra
    r0 = lune.R + lune.relief(k * esp / lune.R)
    cam.x, cam.y = bx + r0 * cos(lon), by + r0 * sin(lon)
    s1 = pygame.Surface((300, 200)).convert()
    s1.fill((20, 20, 24))
    s2 = pygame.Surface((300, 200)).convert()
    s2.fill((20, 20, 24))
    rendu._decor_sol(s1, u, cam, lune, lune.couleur_sol)
    rendu._decor_sol(s2, u, cam, lune, lune.couleur_sol)
    assert pixels(s1) == pixels(s2), "le décor du sol doit être déterministe"
    # 400 m plus loin (4 colonnes) : un autre décor (cailloux, cratères, taches)
    cam.x, cam.y = bx + r0 * cos(lon) + 400.0, by + r0 * sin(lon)
    s3 = pygame.Surface((300, 200)).convert()
    s3.fill((20, 20, 24))
    rendu._decor_sol(s3, u, cam, lune, lune.couleur_sol)
    assert pixels(s1) != pixels(s3), "le décor doit varier avec la longitude"


def test_details_pieces():
    """Réservoir, capsule et moteur gagnent des détails dessinés (soudure,
    rivets, liseré, nervures) et la pile se dessine toujours."""
    v = construire("Detail", ["capsule", "reservoir_m", "alize"], None)
    caps, res, mot = v.pieces
    assert len(rendu.formes_piece(res, res.m.l, res.m.h)) >= 7, "détails du réservoir"
    assert len(rendu.formes_piece(caps, caps.m.l, caps.m.h)) >= 5, "détails de la capsule"
    assert len(rendu.formes_piece(mot, mot.m.l, mot.m.h)) >= 4, "nervures du moteur"
    surf = pygame.Surface((120, 420)).convert()
    dess = pygame.Surface((120, 420)).convert()
    rendu.dessiner_pile(surf, v, v.geometrie(), (60.0, 210.0), (0.0, -1.0), (30.0, 0.0))
    rendu.dessiner_pile(dess, v, v.geometrie(), (60.0, 210.0), (0.0, -1.0), (30.0, 0.0))
    assert surf.get_at((60, 210))[:3] != (0, 0, 0), "la pile se dessine"
    assert pixels(surf) == pixels(dess), "le dessin des pièces est déterministe"


if __name__ == "__main__":
    test_texture_deterministe_et_types()
    test_cache_et_rotation()
    test_rotation_texture()
    test_rotation_avec_miroir()
    test_perfs()
    test_decor_sol()
    test_details_pieces()
    print("--- textures : OK")
