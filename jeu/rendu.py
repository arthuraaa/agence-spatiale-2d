# -*- coding: utf-8 -*-
"""
Dessin du monde : caméra, corps célestes, trajectoires, vaisseaux.

Une seule vue à zoom continu : de la fusée (40 px/m) au système solaire entier.
Astuce principale : quand un disque devient gigantesque à l'écran (planète vue
de près), on ne dessine que l'arc visible sous forme de polygone.
"""
import random
from math import cos, sin, atan2, hypot, pi, log10, ceil, acosh, acos, asin, log, exp, degrees, sqrt
from zlib import crc32
import pygame
from pygame import gfxdraw
from .constantes import (MIROIR_X, ZOOM_MIN, ZOOM_MAX, RAYON_GRAND_CERCLE, LONGITUDE_PAS_DE_TIR,
                         NOIR, BLANC, GRIS, CYAN, ORANGE, VERT, ROUGE, JAUNE, MAGENTA,
                         COULEURS_TRAJECTOIRE, COULEURS_PLAN, BLEU_PLAN, NOEUD_RAYON_POIGNEE,
                         TEX_PLANETE, TEX_RMAX, PEINTURES, TEINTE_PEINTURE)
from . import manoeuvre as mod_manoeuvre
from . import chocs as mod_chocs
from . import reglages
from .orbite import TAU, INFINI, angle_pi
from .corps import Corps
from .textes import t
from .interface import texte, fmt_distance, fmt_vitesse

SECOUSSE_X, SECOUSSE_Y = 16.0, 10.0     # décalage maximal (px) d'une secousse de traumatisme 1


def melange(c1, c2, f):
    """Couleur intermédiaire entre c1 (f = 0) et c2 (f = 1)."""
    f = max(0.0, min(1.0, f))
    return (int(c1[0] + (c2[0] - c1[0]) * f), int(c1[1] + (c2[1] - c1[1]) * f),
            int(c1[2] + (c2[2] - c1[2]) * f))


def degrade_vertical(surf, c_haut, c_bas, bandes=64):
    """Remplit l'écran d'un dégradé vertical (peu coûteux : 64 bandes rectangulaires)."""
    L, H = surf.get_size()
    for k in range(bandes):
        y0 = k * H // bandes
        y1 = max(y0 + 1, (k + 1) * H // bandes)
        surf.fill(melange(c_haut, c_bas, k / (bandes - 1)), (0, y0, L, y1 - y0))


# =============================================================================
# Caméra
# =============================================================================
class Camera:
    def __init__(self):
        self.x = self.y = 0.0          # position visée (repère absolu, m)
        self.zoom = 4.0                # pixels par mètre
        self.angle = 0.0               # rotation de la vue (rad)
        self.focus = None              # None = vaisseau actif, sinon un Corps ou un Vaisseau
        self.dx = self.dy = 0.0        # décalage libre de la vue (on la fait glisser), en m
        self.retour = False            # retour animé vers le vaisseau en cours
        self.zoom_vise = None          # zoom à atteindre pendant ce retour
        self.mode = "auto"             # auto | horizon | nord
        self.l, self.h = 1280, 720
        self.echantillons = []         # [(x_ecran, y_ecran, instant)] le long de la trajectoire
        self.poignees = []             # [(nom, (x, y), (dx, dy))] du nœud de manœuvre
        self.rayon_poignee = NOEUD_RAYON_POIGNEE   # plus grand sur écran tactile
        self._c, self._s = 1.0, 0.0
        self._mx = -1.0 if MIROIR_X else 1.0
        self.tremble = 0.0             # traumatisme de secousse (0 à 1) : l'amplitude est son carré
        self.echelle = 1.0             # coup de zoom d'un gros choc (1.0 = repos)
        self._t = 0.0                  # horloge de la secousse : des sinusoïdes, jamais du hasard
        self._jx = self._jy = 0.0      # vibration de la frame courante, en pixels

    def taille(self, l, h):
        self.l, self.h = l, h

    def zoomer(self, facteur):
        self.zoom = max(ZOOM_MIN, min(ZOOM_MAX, self.zoom * facteur))
        self.retour, self.zoom_vise = False, None      # le joueur reprend la main sur la vue

    def glisser(self, p0, p1):
        """Fait glisser la vue (souris ou doigt) : le point du monde sous p0 vient sous p1."""
        x0, y0 = self.vers_monde(*p0)
        x1, y1 = self.vers_monde(*p1)
        self.dx += x0 - x1
        self.dy += y0 - y1
        self.x += x0 - x1
        self.y += y0 - y1
        self.retour, self.zoom_vise = False, None

    def hors_vaisseau(self, u):
        """Vrai si la vue a quitté le vaisseau actif : centrée ailleurs, décalée, ou fusée réduite à un point."""
        a = u.actif
        if a is None or self.retour:
            return False
        return (self.focus is not None or hypot(self.dx, self.dy) * self.zoom > 60.0
                or a.geometrie().longueur * self.zoom < 2.0)

    def revenir(self, u):
        """Retour animé sur le vaisseau actif ; on rezoome si la fusée n'est plus qu'un point."""
        a = u.actif
        if a is None:
            return
        ax, ay = u.position_absolue(a)
        self.dx, self.dy = self.x - ax, self.y - ay     # on part de la vue actuelle
        self.focus = None
        g = a.geometrie()
        self.zoom_vise = None
        if g.longueur * self.zoom < 20.0:
            self.zoom_vise = max(ZOOM_MIN, min(ZOOM_MAX, 0.18 * self.h / max(g.longueur, 6.0)))
        self.retour = True

    def _animer_retour(self, dt):
        """D'abord glisser jusqu'à la fusée au zoom actuel, puis zoomer sur elle."""
        f = min(1.0, 10.0 * dt)
        self.dx -= self.dx * f
        self.dy -= self.dy * f
        if self.zoom_vise is not None and hypot(self.dx, self.dy) * self.zoom < 40.0:
            self.zoom *= exp(log(self.zoom_vise / self.zoom) * min(1.0, 5.0 * dt))
        if hypot(self.dx, self.dy) * self.zoom < 0.5 and \
                (self.zoom_vise is None or abs(log(self.zoom_vise / self.zoom)) < 0.02):
            self.dx = self.dy = 0.0
            if self.zoom_vise is not None:
                self.zoom = self.zoom_vise
            self.retour, self.zoom_vise = False, None

    def suivre(self, u, dt):
        """Place la caméra sur son sujet et règle la rotation de la vue."""
        sujet = self.focus if self.focus is not None else u.actif
        if sujet is not None and getattr(sujet, "detruit", False):
            sujet = self.focus = None
        if self.retour:
            self._animer_retour(dt)
        if sujet is not None:
            sx, sy = u.position_absolue(sujet)
            self.x, self.y = sx + self.dx, sy + self.dy
        cible = 0.0
        if sujet is not None and not isinstance(sujet, Corps):
            e = u.etat(sujet)
            pres = self.zoom * sujet.corps.R > 900.0
            if self.mode == "horizon" or (self.mode == "auto" and pres):
                cible = atan2(e[1], e[0]) - pi / 2      # verticale locale vers le haut de l'écran
        ecart = angle_pi(cible - self.angle)
        self.angle = angle_pi(self.angle + ecart * min(1.0, 6.0 * dt))
        self._c, self._s = cos(self.angle), sin(self.angle)
        # une secousse unique par frame : tout le monde bouge ensemble (pas de lignes déchirées).
        # Des sinusoïdes de fréquences non multiples, sous un traumatisme dont l'amplitude est
        # le carré : un petit choc décale à peine, un gros secoue, et tout retombe tout seul.
        # (Un tirage aléatoire par image fait un fourmillement, pas un choc.)
        self._t += dt
        if self.tremble > 0.0:
            s = self.tremble * self.tremble
            self._jx = SECOUSSE_X * s * (0.6 * sin(self._t * 11.0) + 0.4 * sin(self._t * 23.0))
            self._jy = SECOUSSE_Y * s * (0.6 * sin(self._t * 10.3 + 1.7) + 0.4 * sin(self._t * 21.7 + 3.4))
        else:
            self._jx = self._jy = 0.0

    def vers_ecran(self, ax, ay):
        dx, dy = ax - self.x, ay - self.y
        rx = dx * self._c + dy * self._s
        ry = -dx * self._s + dy * self._c
        z = self.zoom * self.echelle
        return (self.l / 2 + self._mx * rx * z + self._jx,
                self.h / 2 - ry * z + self._jy)

    def direction_ecran(self, dx, dy):
        """Transforme une direction du monde en direction à l'écran (y vers le bas)."""
        return self._mx * (dx * self._c + dy * self._s), -(-dx * self._s + dy * self._c)

    def vers_monde(self, sx, sy):
        z = self.zoom * self.echelle
        rx = (sx - self._jx - self.l / 2) / z * self._mx
        ry = -(sy - self._jy - self.h / 2) / z
        return self.x + rx * self._c - ry * self._s, self.y + rx * self._s + ry * self._c


# =============================================================================
# Primitives robustes (gros cercles, lignes hors écran)
# =============================================================================
def disque(surf, couleur, cx, cy, r):
    """Disque plein, même s'il est immense (on ne dessine alors que la partie visible)."""
    L, H = surf.get_size()
    if cx + r < 0 or cx - r > L or cy + r < 0 or cy - r > H:
        return
    if r < 1.0:
        surf.fill(couleur, (int(cx), int(cy), 2, 2))
        return
    if r <= RAYON_GRAND_CERCLE:
        pygame.draw.circle(surf, couleur, (int(cx), int(cy)), int(r))
        return
    mx, my, demi = L / 2, H / 2, hypot(L, H) / 2
    d = hypot(mx - cx, my - cy)
    if d - demi > r:
        return
    if d + demi < r:
        surf.fill(couleur)
        return
    a0 = atan2(my - cy, mx - cx)
    # r - demi peut s'annuler (disque immense centré sur un grand écran) : on borne, et
    # l'ouverture est alors clampée à pi (le polygone couvre le disque entier)
    ouverture = min(pi, 2.2 * demi / max(r - demi, 1e-6) + 0.02)
    n = 48
    pts = [(cx + r * cos(a0 - ouverture + 2 * ouverture * k / n),
            cy + r * sin(a0 - ouverture + 2 * ouverture * k / n)) for k in range(n + 1)]
    r_int = r - 3 * demi
    if r_int > 0:
        pts += [(cx + r_int * cos(a0 + ouverture - 2 * ouverture * k / 8),
                 cy + r_int * sin(a0 + ouverture - 2 * ouverture * k / 8)) for k in range(9)]
    else:
        pts.append((cx, cy))
    pygame.draw.polygon(surf, couleur, pts)


def cercle(surf, couleur, cx, cy, r, epaisseur=1):
    """Contour de cercle, même immense."""
    L, H = surf.get_size()
    if r < 1.0 or cx + r < 0 or cx - r > L or cy + r < 0 or cy - r > H:
        return
    if r <= RAYON_GRAND_CERCLE:
        pygame.draw.circle(surf, couleur, (int(cx), int(cy)), int(r), epaisseur)
        return
    mx, my, demi = L / 2, H / 2, hypot(L, H) / 2
    d = hypot(mx - cx, my - cy)
    if d < 1e-9 or abs(d - r) > demi:
        return
    c = (r * r + d * d - demi * demi) / (2 * r * d)
    ouverture = acos(max(-1.0, min(1.0, c))) * 1.05 + 1e-4
    a0 = atan2(my - cy, mx - cx)
    n = 64
    pts = [(cx + r * cos(a0 - ouverture + 2 * ouverture * k / n),
            cy + r * sin(a0 - ouverture + 2 * ouverture * k / n)) for k in range(n + 1)]
    pygame.draw.lines(surf, couleur, False, pts, epaisseur)


def _couper(x0, y0, x1, y1, xmin, ymin, xmax, ymax):
    """Découpe un segment sur un rectangle (Liang-Barsky). Renvoie None s'il est dehors."""
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - xmin), (dx, xmax - x0), (-dy, y0 - ymin), (dy, ymax - y0)):
        if p == 0:
            if q < 0:
                return None
        else:
            r = q / p
            if p < 0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
    return x0 + t0 * dx, y0 + t0 * dy, x0 + t1 * dx, y0 + t1 * dy


def ligne_brisee(surf, couleur, pts, epaisseur=1):
    """Polyligne dont les points peuvent être très loin hors de l'écran."""
    if len(pts) < 2:
        return
    L, H = surf.get_size()
    if all(-20000 < x < 20000 and -20000 < y < 20000 for x, y in pts):
        if epaisseur == 1:
            pygame.draw.aalines(surf, couleur, False, pts)
        else:
            pygame.draw.lines(surf, couleur, False, pts, epaisseur)
        return
    x0, y0 = pts[0]
    for x1, y1 in pts[1:]:
        s = _couper(x0, y0, x1, y1, -40, -40, L + 40, H + 40)
        if s is not None:
            pygame.draw.line(surf, couleur, (s[0], s[1]), (s[2], s[3]), epaisseur)
        x0, y0 = x1, y1


def pointilles(surf, couleur, p0, p1, pas=8):
    d = hypot(p1[0] - p0[0], p1[1] - p0[1])
    if d < 1 or d > 6000:
        return
    n = int(d / pas)
    for k in range(0, n, 2):
        a, b = k / n, min(1.0, (k + 1) / n)
        pygame.draw.line(surf, couleur, (p0[0] + (p1[0] - p0[0]) * a, p0[1] + (p1[1] - p0[1]) * a),
                         (p0[0] + (p1[0] - p0[0]) * b, p0[1] + (p1[1] - p0[1]) * b))


# =============================================================================
# Pièces et vaisseaux
# =============================================================================
def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _demi_polygone(pts, signe):
    """Coupe un polygone par le demi-plan x * signe >= 0 (la moitié d'une pièce)."""
    out = []
    for k in range(len(pts)):
        (x0, y0), (x1, y1) = pts[k], pts[(k + 1) % len(pts)]
        d0, d1 = x0 * signe, x1 * signe
        if d0 >= 0.0:
            out.append((x0, y0))
        if (d0 >= 0.0) != (d1 >= 0.0):
            f = d0 / (d0 - d1)
            out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    return out


def _hublots(surf, P, p, l, h, retournee, yb, yh):
    """Fenêtres allumées de l'intérieur la nuit (couleur brute : une lumière ne s'assombrit pas)."""
    if p.m.forme == "capsule":
        rects = ((-l * .11, h * .45, l * .11, h * .66),)
    else:                                          # module : les deux petites fenêtres
        rects = ((-0.3, h * .18, 0.3, h * .28), (-0.3, h * .68, 0.3, h * .78))
    for x0, y0, x1, y1 in rects:
        if retournee:
            pts = [P(x0, yh - y0), P(x1, yh - y0), P(x1, yh - y1), P(x0, yh - y1)]
        else:
            pts = [P(x0, yb + y0), P(x1, yb + y0), P(x1, yb + y1), P(x0, yb + y1)]
        pygame.draw.polygon(surf, (255, 214, 125), pts)


def _lumiere_piece(surf, P, formes, l, h, bx, by, soleil, teinte, retournee=False,
                   yb=0.0, yh=0.0):
    """Éclairage directionnel d'une pièce : la moitié à l'opposé du Soleil s'assombrit,
    le flanc éclairé garde un liseré clair. (bx, by) : vecteur latéral écran."""
    n = hypot(bx, by) or 1.0
    s = (bx * soleil[0] + by * soleil[1]) / n
    if abs(s) <= 0.15:
        return                                     # Soleil de face : pas de flanc ombré
    cote = 1.0 if s > 0.0 else -1.0                # côté x local éclairé
    for couleur, pts in formes:
        moitie = _demi_polygone(pts, -cote)
        if len(moitie) < 3:
            continue
        if retournee:
            poly = [P(x, yh - y) for x, y in moitie]
        else:
            poly = [P(x, yb + y) for x, y in moitie]
        try:
            gfxdraw.filled_polygon(surf, [(int(x), int(y)) for x, y in poly], (10, 14, 26, 84))
        except (OverflowError, pygame.error):
            pass
    corps = max(formes, key=lambda cp: len(cp[1]))     # silhouette de la pièce
    if any(abs(x - cote * l / 2) < 0.03 for x, _ in corps[1]):
        coul = teinte(melange(corps[0], BLANC, 0.45))
        if retournee:
            a, b = P(cote * l / 2, yh - 0.06 * h), P(cote * l / 2, yh - 0.94 * h)
        else:
            a, b = P(cote * l / 2, yb + 0.06 * h), P(cote * l / 2, yb + 0.94 * h)
        pygame.draw.line(surf, coul, a, b, 1)


_teintees = {}                  # clé de réservoir -> couleur de son corps, teintée par la peinture
_teinte_courante = None         # peinture dont _teintees est issue (le cache suit le réglage)


def couleur_peinture(m):
    """Couleur du corps d'un réservoir : la peinture de l'agence recouvre sa couleur d'origine."""
    if not reglages.PEINTURE:
        return m.couleur
    global _teinte_courante
    if _teinte_courante != reglages.PEINTURE:
        _teintees.clear()
        _teinte_courante = reglages.PEINTURE
    if m.cle not in _teintees:
        _teintees[m.cle] = melange(m.couleur, PEINTURES[reglages.PEINTURE], TEINTE_PEINTURE)
    return _teintees[m.cle]


def couleur_fanion():
    """Couleur du fanion des drapeaux plantés : la peinture de l'agence (rouge sans peinture)."""
    return PEINTURES.get(reglages.PEINTURE, (215, 40, 35))


def formes_piece(p, l, h):
    """Polygones d'une pièce en coordonnées locales (x latéral, y de 0 en bas à h en haut)."""
    f = p.m.forme
    c = couleur_peinture(p.m) if p.m.categorie == "Réservoirs" else p.m.couleur
    d = l / 2
    if f == "radial":                     # dessiné à part : les attaches entre cœur et booster
        return []
    if f == "capsule":
        return [(c, [(-d, 0), (d, 0), (l * .3, h * .85), (l * .18, h), (-l * .18, h), (-l * .3, h * .85)]),
                ((70, 60, 56), [(-d, 0), (d, 0), (l * .47, h * .1), (-l * .47, h * .1)]),
                ((40, 72, 116), _rect(-l * .11, h * .45, l * .11, h * .66)),
                (melange(c, BLANC, 0.22), _rect(-l * .29, h * .85, l * .29, h * .88)),   # liseré d'ablation
                ((160, 150, 140), _rect(-l * .47, 0, -l * .28, h * .08)),                # pattes du bouclier
                ((160, 150, 140), _rect(l * .28, 0, l * .47, h * .08))]
    if f == "sonde":
        return [(c, _rect(-d, 0, d, h)), ((60, 50, 30), _rect(-d, h * .35, d, h * .5)),
                ((200, 200, 205), _rect(-0.03, h, 0.03, h + 0.5))]
    if f == "antenne":
        return [(c, _rect(-0.06, 0, 0.06, h)),                                 # le mât
                ((150, 154, 166), _rect(-d * .7, h * .42, d * .7, h * .55)),   # les traverses
                ((150, 154, 166), _rect(-d * .45, h * .6, d * .45, h * .72)),
                ((230, 140, 50), _rect(-0.14, h, 0.14, h + 0.35))]             # la pointe lumineuse
    if f == "parabole":
        return [(c, _rect(-0.09, 0, 0.09, h * .5)),                            # le pied
                ((150, 154, 166), _rect(-0.05, h * .5, 0.05, h * .78)),        # l'axe
                ((225, 228, 235), [(-d, h * .5), (d, h * .5), (d * .5, h), (-d * .5, h)]),  # l'assiette
                ((58, 60, 68), _rect(-0.045, h * .68, 0.045, h * .95))]        # la source au foyer
    if f == "coiffe":
        return [(c, [(-d, 0), (d, 0), (l * .3, h * .6), (l * .1, h * .93), (0, h), (-l * .1, h * .93),
                     (-l * .3, h * .6)]),
                ((200, 70, 60), [(-l * .1, h * .93), (l * .1, h * .93), (0, h)])]
    if f == "reservoir":
        bande = (235, 130, 50) if l <= 1.6 else (70, 110, 190)
        out = [(c, _rect(-d, 0, d, h)), (bande, _rect(-d, h * .78, d, h * .78 + min(0.5, h * .12))),
               ((150, 154, 166), _rect(-d, 0, d, 0.08)), ((150, 154, 166), _rect(-d, h - 0.08, d, h)),
               (melange(c, NOIR, 0.22), _rect(-d, h * .30, d, h * .30 + 0.05)),          # soudure circulaire
               (melange(c, BLANC, 0.14), _rect(-d, h * .30 + 0.05, d, h * .30 + 0.09))]
        for k in range(4):                     # rivets de la jupe basse
            xk = -d + l * (k + 0.5) / 4
            out.append(((90, 94, 104), _rect(xk - 0.04, 0.1, xk + 0.04, 0.22)))
        return out
    if f == "moteur":
        haut = (95, 98, 108) if p.m.cle != "atome" else c
        return [(haut, _rect(-l * .28, h * .6, l * .28, h)),
                ((58, 60, 68), [(-l * .2, h * .62), (l * .2, h * .62), (l * .46, 0), (-l * .46, 0)]),
                ((128, 132, 144), _rect(-l * .46, 0, l * .46, h * .06)),
                ((80, 82, 90), _rect(-l * .28, h * .41, l * .28, h * .43)),   # nervures de la tuyère
                ((80, 82, 90), _rect(-l * .39, h * .14, l * .39, h * .16))]
    if f == "decoupleur":
        return [(c, _rect(-d, 0, d, h)), ((230, 200, 60), _rect(-d, h * .35, d, h * .65))]
    if f == "port":
        return [((120, 126, 140), _rect(-l * .38, 0, l * .38, h * .55)), (c, _rect(-d, h * .55, d, h)),
                ((60, 64, 74), _rect(-l * .2, h * .88, l * .2, h))]
    if f == "train":
        return [(c, _rect(-d, 0, d, h))]
    if f == "module":
        k = 0.45
        return [(c, [(-d + k, 0), (d - k, 0), (d, k), (d, h - k), (d - k, h), (-d + k, h), (-d, h - k), (-d, k)]),
                ((90, 130, 200), _rect(-d, h * .47, d, h * .53)),
                ((40, 72, 116), _rect(-0.3, h * .18, 0.3, h * .28)),
                ((40, 72, 116), _rect(-0.3, h * .68, 0.3, h * .78))]
    if f == "batterie":
        return [(c, _rect(-d, 0, d, h)),                              # caisse
                ((58, 60, 68), _rect(-d, h * .1, d, h * .16)),        # nervures
                ((58, 60, 68), _rect(-d, h * .84, d, h * .9)),
                ((230, 200, 60), _rect(-l * .28, h * .3, l * .28, h * .7)),   # étiquette
                ((58, 60, 68), _rect(-l * .2, h * .47, l * .2, h * .53)),     # le « − »
                ((58, 60, 68), _rect(-0.03, h * .35, 0.03, h * .65))]        # le « + »
    if f == "foreuse":
        return [(c, _rect(-d, h * .45, d, h)),                       # caisse et mécanique
                ((150, 154, 166), _rect(-d, h * .82, d, h)),         # bandeau
                ((58, 60, 68), [(-l * .22, h * .45), (l * .22, h * .45), (l * .1, 0), (-l * .1, 0)]),
                ((200, 200, 205), _rect(-l * .07, 0, l * .07, h * .5)),   # tube de forage
                ((230, 200, 60), _rect(-l * .3, h * .55, l * .3, h * .65))]  # voyant d'activité
    if f == "rover":
        return [(c, _rect(-d, h * .42, d, h * .85)),                          # châssis
                ((90, 130, 200), _rect(-d * .45, h * .85, d * .45, h)),       # cabine
                ((150, 154, 166), _rect(-d * .8, h * .5, d * .8, h * .62)),   # panneau solaire
                ((58, 60, 68), _rect(-d * .95, 0, -d * .3, h * .42)),         # roue arrière
                ((58, 60, 68), _rect(d * .3, 0, d * .95, h * .42))]           # roue avant
    if f == "panneaux":
        out = [(c, _rect(-d, 0, d, h)), ((150, 154, 166), _rect(-d - 6.4, h * .46, d + 6.4, h * .54))]
        for s in (-1, 1):
            out.append(((36, 62, 140), _rect(s * (d + 0.5), h * .1, s * (d + 6.4), h * .9)))
            for k in range(1, 5):
                xk = s * (d + 0.5 + 5.9 * k / 5)
                out.append(((80, 110, 200), _rect(xk - 0.04, h * .1, xk + 0.04, h * .9)))
        return out
    return [(c, _rect(-d, 0, d, h))]


def _flamme(surf, P, demi_ouv, yb, l, flamme, vide):
    """Flamme d'un moteur actif, en couches superposées : halo translucide,
    corps orange, cœur clair, pointe blanche. Scintille (longueur et inclinaison
    tirées au hasard à chaque image). demi_ouv : demi-largeur à la tuyère, en m."""
    lf = l * (1.3 + 2.6 * flamme) * (0.85 + 0.3 * random.random())
    g = (random.random() - 0.5) * 0.18 * l             # petit tremblement latéral
    try:                                               # halo diffus autour du jet
        gfxdraw.filled_polygon(surf, [P(-demi_ouv * 1.6, yb), P(demi_ouv * 1.6, yb),
                                      P(g, yb - lf * 1.25)], (255, 110, 20, 60))
    except (OverflowError, pygame.error):
        pass
    pygame.draw.polygon(surf, (255, 150, 40), [P(-demi_ouv, yb), P(demi_ouv, yb), P(g, yb - lf)])
    pygame.draw.polygon(surf, (255, 225, 140), [P(-demi_ouv * .55, yb), P(demi_ouv * .55, yb),
                                                P(g * .5, yb - lf * .6)])
    pygame.draw.polygon(surf, (255, 255, 240), [P(-demi_ouv * .22, yb), P(demi_ouv * .22, yb),
                                                P(g * .3, yb - lf * .32)])
    if vide < 0.6:                                # diamants de Mach dans l'air dense
        for k in range(3):
            fk = 0.18 + 0.24 * k + 0.04 * random.random()
            wd = demi_ouv * (1.0 - fk * 0.9)
            hd = l * 0.11 * (1.0 - fk * 0.5)
            pygame.draw.polygon(surf, (255, 255, 240),
                                [P(0, yb - lf * fk + hd), P(wd * 0.8, yb - lf * fk),
                                 P(0, yb - lf * fk - hd), P(-wd * 0.8, yb - lf * fk)])


def _fumee(surf, P, yb, l, z, vide):
    """Panne de fumée sous la tuyère quand l'air est dense (vide proche de 0)."""
    for k in range(5):
        f = (k + 1) / 5.0
        d = l * (1.5 + 4.0 * f) * (1.2 - vide)         # plus bas : panache qui s'étale
        r = max(2.0, l * (0.45 + 1.2 * f) * z)
        jx = (random.random() - 0.5) * r / z
        x, y = P(jx, yb - d)
        try:
            gfxdraw.filled_circle(surf, int(x), int(y), int(r),
                                  (185, 185, 192, int(75 * (1.0 - f))))
        except (OverflowError, pygame.error):
            pass


def chaleur_rentree(rho, vitesse_air):
    """Chaleur de rentrée (0 à 1) : le flux monte en v³ et ne démarre qu'aux
    vitesses orbitales — rampe douce entre 250 et 400 m/s pour qu'un décollage
    rapide à basse altitude ne rogue pas. Sert au plasma (rendu), à la voile
    incandescente et au grondement/vibration de l'écran de vol."""
    if vitesse_air < 250.0:
        return 0.0
    s = min(1.0, (vitesse_air - 250.0) / 150.0)
    return min(1.0, s * rho * vitesse_air ** 3 / 20000000.0)


def _plasma(surf, sx, sy, ux, uy, taille, chaleur):
    """Traînée de plasma derrière un vaisseau qui rentre dans l'atmosphère.
    (ux, uy) : direction du sillage à l'écran ; chaleur dans (0, 1)."""
    L = taille * (1.2 + 3.0 * chaleur)
    try:                                           # halo incandescent contre la coque
        gfxdraw.filled_circle(surf, int(sx), int(sy), int(max(3, L * 0.18)),
                              (255, 120, 40, int(70 * chaleur)))
    except (OverflowError, pygame.error):
        pass
    for k, (d, ep, coul) in enumerate(((0.55, 0.10, (255, 90, 30)),
                                       (0.85, 0.07, (255, 170, 80)),
                                       (1.0, 0.045, (255, 240, 200)))):
        e = ep * L
        try:
            gfxdraw.filled_polygon(surf, [
                (int(sx - uy * e), int(sy + ux * e)), (int(sx + uy * e), int(sy - ux * e)),
                (int(sx + ux * L * d + uy * e * 2), int(sy + uy * L * d - ux * e * 2)),
                (int(sx + ux * L * d * 1.05), int(sy + uy * L * d * 1.05)),
                (int(sx + ux * L * d - uy * e * 2), int(sy + uy * L * d + ux * e * 2))],
                (coul[0], coul[1], coul[2], int(80 * chaleur * (1.0 - k * 0.2))))
        except (OverflowError, pygame.error):
            pass


def dessiner_pile(surf, v, g, origine, axe, perp, flamme=0.0, vide=1.0, selection=None,
                  jour=1.0, soleil=None):
    """
    Dessine toutes les pièces d'un vaisseau.
    origine : position écran du centre de masse ; axe / perp : vecteurs écran (px par mètre)
    correspondant à « vers le nez » et « latéral ». Sert aussi au hangar.
    jour : éclairage solaire (1 = plein jour, 0.14 = côté nuit).
    soleil : direction du Soleil à l'écran (nx, ny) ; None = éclairage neutre (hangar).
    """
    ox, oy = origine
    ax, ay = axe
    bx, by = perp
    nuit = 1.0 - jour

    def P(x, y):
        return ox + ax * y + bx * x, oy + ay * y + by * x

    def teinte(couleur):
        return melange(couleur, (22, 28, 46), nuit) if nuit > 0.0 else couleur

    bas_pile = -(g.longueur - g.haut)
    i_moteur = None
    if flamme > 0.0:
        from .vaisseau import indice_moteur
        i_moteur = indice_moteur(v.pieces)
    for i, (p, (yh, yb), l) in enumerate(zip(v.pieces, g.segments, g.largeurs)):
        h = p.m.h
        if p.m.forme == "train":                       # jambes du train d'atterrissage
            efficace = yb - bas_pile < 6.0
            pied = bas_pile - 0.5 if efficace else yb - 1.0
            for s in (-1, 1):
                x0, x1 = s * l / 2, s * (l / 2 + (1.7 if efficace else 0.8))
                pygame.draw.polygon(surf, teinte((120, 124, 136)), [P(x0, yb + h), P(x0, yb), P(x1, pied),
                                                            P(x1 - s * 0.25, pied)])
                pygame.draw.polygon(surf, teinte((70, 72, 80)), [P(x1 - s * 0.6, pied), P(x1 + s * 0.4, pied),
                                                         P(x1 + s * 0.4, pied - 0.15), P(x1 - s * 0.6, pied - 0.15)])
        formes = formes_piece(p, l, h)
        for couleur, pts in formes:
            if p.retournee:
                poly = [P(x, yh - y) for x, y in pts]
            else:
                poly = [P(x, yb + y) for x, y in pts]
            pygame.draw.polygon(surf, teinte(couleur), poly)
        if hypot(bx, by) * l >= 9.0:                   # assez large à l'écran pour la lumière
            if nuit > 0.45 and p.m.forme in ("capsule", "module"):
                _hublots(surf, P, p, l, h, p.retournee, yb, yh)
            if soleil is not None:
                _lumiere_piece(surf, P, formes, l, h, bx, by, soleil, teinte,
                               p.retournee, yb, yh)
        if selection is p:
            pygame.draw.polygon(surf, CYAN, [P(-l / 2, yb), P(l / 2, yb), P(l / 2, yh), P(-l / 2, yh)], 2)
        if i == i_moteur:                              # flamme du moteur actif
            _flamme(surf, P, l * (0.34 + 0.3 * vide), yb, l, flamme, vide)
            if vide < 0.85:                            # fumée quand l'air est dense
                _fumee(surf, P, yb, l, hypot(ax, ay), vide)
        if p.parachute == "ouvert" and p.ouverture > 0.0:
            _voile(surf, P, p, l, yh)
    _dessiner_boosters(surf, v, g, P, flamme, vide, selection, nuit, soleil, bx, by)


def _dessiner_boosters(surf, v, g, P, flamme, vide, selection, nuit, soleil=None,
                       bx=0.0, by=0.0):
    """Piles latérales : les boosters à gauche ET à droite du cœur, une annexe amarrée
    (port latéral) seulement à droite."""
    from .vaisseau import porteurs_actifs, moteur_et_reservoirs, indice_moteur
    actifs = porteurs_actifs(v.pieces) if flamme > 0.0 else []
    for chemin, pile, ecart, segs, flanc, n in getattr(g, "laterales", []):
        i_moteur = None
        # seuls les boosters du premier niveau poussent : les sous-annexes sont des modules
        if len(chemin) == 1 and v.pieces[chemin[0]] in actifs and \
                sum(r.carburant for r in moteur_et_reservoirs(pile)[1]) > 0:
            i_moteur = indice_moteur(pile)
        haut_b, bas_b = segs[0][0], segs[-1][1]
        l_b = max(q.m.l for q in pile)
        for cote in ((-1.0, 1.0) if n == 2 else (1.0,)):
            # deux attaches (le découpleur radial) entre la pile centrale et le booster
            for ya in (haut_b - 0.9, bas_b + 1.2):
                x0, x1 = cote * flanc, cote * (ecart - l_b / 2)
                pygame.draw.polygon(surf, melange((60, 62, 70), (22, 28, 46), nuit),
                                    [P(x0, ya), P(x1, ya), P(x1, ya - 0.35), P(x0, ya - 0.35)])
            for j, (q, (yh, yb)) in enumerate(zip(pile, segs)):
                l, h = q.m.l, q.m.h
                xc = cote * ecart

                def Q(x, y, xc=xc, yb=yb):
                    return P(xc + x, yb + y)

                formes = formes_piece(q, l, h)
                for couleur, pts in formes:
                    pygame.draw.polygon(surf, melange(couleur, (22, 28, 46), nuit),
                                        [P(xc + x, yb + y) for x, y in pts])
                if soleil is not None and hypot(bx, by) * l >= 9.0:
                    teinte_b = (lambda c: melange(c, (22, 28, 46), nuit))
                    _lumiere_piece(surf, Q, formes, l, h, bx, by, soleil, teinte_b)
                if selection is q:
                    pygame.draw.polygon(surf, CYAN, [P(xc - l / 2, yb), P(xc + l / 2, yb),
                                                     P(xc + l / 2, yh), P(xc - l / 2, yh)], 2)
                if j == i_moteur:
                    _flamme(surf, lambda x, y, xc=xc: P(xc + x, y),
                            l * (0.34 + 0.3 * vide), yb, l, flamme, vide)


def _voile(surf, P, p, l, yh):
    """Parachute ouvert au-dessus de la pièce p."""
    o = p.ouverture
    yc, rc = yh + 3 + 8 * o, 0.8 + 4.2 * o
    voile = [P(rc * cos(pi * k / 12), yc + rc * 0.8 * sin(pi * k / 12)) for k in range(13)]
    pygame.draw.line(surf, (220, 220, 220), P(-l * .18, yh), voile[-1])
    pygame.draw.line(surf, (220, 220, 220), P(l * .18, yh), voile[0])
    pygame.draw.polygon(surf, (240, 130, 40), voile)
    pygame.draw.polygon(surf, (250, 240, 230), voile, 1)


def icone_vaisseau(surf, cam, v, sx, sy, couleur):
    t = v.type()
    if t == "debris":
        pygame.draw.line(surf, couleur, (sx - 3, sy - 3), (sx + 3, sy + 3))
        pygame.draw.line(surf, couleur, (sx - 3, sy + 3), (sx + 3, sy - 3))
    elif t == "station":
        pygame.draw.polygon(surf, couleur, [(sx, sy - 6), (sx + 6, sy), (sx, sy + 6), (sx - 6, sy)], 2)
    else:
        dx, dy = cam.direction_ecran(cos(v.angle), sin(v.angle))
        pygame.draw.polygon(surf, couleur, [(sx + dx * 9, sy + dy * 9),
                                            (sx - dx * 5 - dy * 5, sy - dy * 5 + dx * 5),
                                            (sx - dx * 5 + dy * 5, sy - dy * 5 - dx * 5)])


# =============================================================================
# Le monde
# =============================================================================
# Côté nuit des planètes : disque d'ombre précalculé une fois (alpha par pixel,
# dégradé lisse depuis le terminateur), tourné vers l'anti-Soleil à chaque image.
# Les polygones semi-transparents ne conviennent pas : gfxdraw repeint deux fois
# les arêtes partagées et laisse des rayures radiales.
_OMBRE = pygame.Surface((128, 128), pygame.SRCALPHA)
for _j in range(128):
    _yy = (_j + 0.5) / 64.0 - 1.0
    for _i in range(64, 128):                      # moitié droite = côté nuit
        _xx = (_i + 0.5) / 64.0 - 1.0
        if _xx * _xx + _yy * _yy <= 1.0:
            _OMBRE.set_at((_i, _j), (3, 5, 14, int(235 * _xx ** 0.35)))
# la même pour les corps avec air : une bande orangée le long du terminateur, côté jour
_OMBRE_ATMO = _OMBRE.copy()
for _i in range(42, 64):
    _xx = (_i + 0.5) / 64.0 - 1.0
    f = max(0.0, 1.0 - abs(_xx + 0.14) / 0.24)     # s'estompe des deux côtés de la bande
    if f <= 0.0:
        continue
    for _j in range(128):
        _yy = (_j + 0.5) / 64.0 - 1.0
        if _xx * _xx + _yy * _yy <= 1.0:
            _OMBRE_ATMO.set_at((_i, _j), (255, 148, 66, int(56 * f)))
_OMBRES = {}          # cache des ombres tournées / mises à l'échelle


def _ombre_nuit(surf, sx, sy, rp, a0, crepuscule=False):
    """Assombrit le côté nuit d'un corps (centre sx,sy, rayon rp, nuit vers a0).
    crepuscule : corps avec air, une bande orangée le long du terminateur côté jour."""
    plein = max(16, int(2 * rp))                        # l'ombre doit couvrir tout le corps
    taille = min((min(plein, 3 * RAYON_GRAND_CERCLE) + 31) // 32 * 32, 2048)
    cle = (int(a0 * 28.65 / 4), taille, crepuscule)     # angle quantisé par pas de 4°
    ombre = _OMBRES.get(cle)
    if ombre is None:
        ombre = pygame.transform.rotozoom(_OMBRE_ATMO if crepuscule else _OMBRE,
                                          -degrees(a0), taille / 128.0)
        _OMBRES[cle] = ombre
        # budget mémoire : les grosses ombres coûtent cher, on jette les plus anciennes
        pixels = sum(o.get_width() * o.get_height() for o in _OMBRES.values())
        while len(_OMBRES) > 1 and pixels > 12_000_000:
            vieille = _OMBRES.pop(next(iter(_OMBRES)))
            pixels -= vieille.get_width() * vieille.get_height()
    if plein > ombre.get_width():                       # corps plus grand que le cap du cache :
        ombre = pygame.transform.scale(ombre, (plein, plein))   # on agrandit (rapide), jamais de rotozoom géant
    surf.blit(ombre, ombre.get_rect(center=(int(sx), int(sy))))


# =============================================================================
# Textures des corps : chaque planète/lune est pré-rendue une fois pour toutes
# (cratères, continents, anneaux de nuages...), puis blitée à la bonne taille.
# Comme pour l'ombre de nuit : le détail coûte à la génération, jamais par
# image (clés quantisées, cache borné).
# =============================================================================
_TEXTURES_BASE = {}    # nom du corps -> texture carrée pré-rendue (opaque dans le disque)
_TEXTURES_ECRAN = {}   # (nom, taille, angle, miroir) -> texture agrandie / tournée
_DETAILS = {}          # nom du corps -> {"crateres": [...], "amas": [...], "bandes": [...]}

# tout ce qui déborde du disque est masqué (les détails restent à l'intérieur)
_MASQUE_TEX = pygame.Surface((TEX_PLANETE, TEX_PLANETE), pygame.SRCALPHA)
_MASQUE_TEX.fill((255, 255, 255, 0))
pygame.draw.circle(_MASQUE_TEX, (255, 255, 255, 255),
                   (TEX_PLANETE // 2, TEX_PLANETE // 2), int(TEX_PLANETE / 2 - 1))


def _texture_corps(c):
    """Texture carrée pré-rendue d'un corps, déterministe (graine = son nom, comme
    le relief). Remplit aussi _DETAILS : les gros détails, redessinés à la main
    quand le corps dépasse TEX_RMAX px à l'écran (la texture ne suffit plus)."""
    tex = _TEXTURES_BASE.get(c.nom)
    if tex is not None:
        return tex
    n = TEX_PLANETE
    R = n / 2.0 - 1.0
    tex = pygame.Surface((n, n), pygame.SRCALPHA)
    rng = random.Random(crc32(c.nom.encode("utf-8")) + 99991)
    sombre = melange(c.couleur, NOIR, 0.18)       # cuvette de cratère
    clair = melange(c.couleur, BLANC, 0.18)       # bord éclairé des cratères, nuages
    dets = {"crateres": [], "amas": [], "bandes": []}
    pygame.draw.circle(tex, c.couleur, (n // 2, n // 2), int(R))
    if c.etoile:
        for _ in range(50):                       # granulations claires du photosphère
            r = R * sqrt(rng.random())
            a = rng.random() * TAU
            pygame.draw.circle(tex, melange(c.couleur, BLANC, 0.06 + 0.10 * rng.random()),
                               (int(n / 2 + r * cos(a)), int(n / 2 + r * sin(a))),
                               max(2, int(R * (0.02 + 0.06 * rng.random() ** 2))))
        for _ in range(3):                        # taches solaires sombres
            r = R * sqrt(rng.random()) * 0.8
            a = rng.random() * TAU
            pygame.draw.circle(tex, melange(c.couleur, NOIR, 0.35),
                               (int(n / 2 + r * cos(a)), int(n / 2 + r * sin(a))),
                               max(2, int(R * (0.03 + 0.05 * rng.random()))))
    elif c.gazeux:
        # zones équatoriales (taches à dist == 0, de la plus large à la plus étroite)
        # : rubans horizontaux ondulés imbriqués — la silhouette « Jupiter » — puis
        # tempêtes (la Grande Tache rouge etc.) par-dessus
        for taille, coul in sorted(((ta, co) for _a, di, ta, co in c.taches if di == 0),
                                   reverse=True):
            f = min(taille, 0.92)
            dets["bandes"].append((f, coul))
            phase = rng.random() * TAU
            L = sqrt(max(0.0, 1.0 - f * f)) * R + 4.0     # corde : le masque coupe le débord
            haut, bas = [], []
            for j in range(25):
                x = -L + 2.0 * L * j / 24.0
                v = R * 0.012 * (sin(x / R * 5.0 + phase) + 0.5 * sin(x / R * 9.0 - phase))
                haut.append((n / 2 + x, n / 2 - f * R + v))
                bas.append((n / 2 + x, n / 2 + f * R + v))
            pygame.draw.polygon(tex, coul, haut + bas[::-1])
        for ang, dist, taille, coul in c.taches:  # la Grande Tache rouge etc.
            if dist > 0:
                dets["amas"].append((ang, dist, taille * 0.55, coul))
                px, py = n / 2 + R * dist * cos(ang), n / 2 - R * dist * sin(ang)
                pygame.draw.circle(tex, melange(coul, c.couleur, 0.4),
                                   (int(px), int(py)), max(2, int(R * taille)))
                pygame.draw.circle(tex, coul, (int(px), int(py)), max(2, int(R * taille * 0.65)))
    elif c.atm_h == 0:
        # monde sans air : mers sombres diffuses puis cratères (cuvette sombre et
        # liseré clair tout autour : rien ne définit de direction de lumière)
        for ang, dist, taille, coul in c.taches:
            if dist > 0:
                pygame.draw.circle(tex, melange(coul, c.couleur, 0.55),
                                   (int(n / 2 + R * dist * cos(ang)), int(n / 2 - R * dist * sin(ang))),
                                   max(2, int(R * taille)))
        for _ in range(4):                        # grandes plaines diffuses
            rf = 0.25 + 0.30 * rng.random()
            d = (1.0 - rf) * sqrt(rng.random())
            a = rng.random() * TAU
            pygame.draw.circle(tex, melange(c.couleur, NOIR, 0.05 + 0.07 * rng.random()),
                               (int(n / 2 + R * d * cos(a)), int(n / 2 - R * d * sin(a))), int(R * rf))
        crateres = []                             # (rf, ang, dist) : du plus grand au plus petit
        for _ in range(70):
            rf = 0.008 + 0.09 * rng.random() ** 2.5
            d = (1.0 - rf) * sqrt(rng.random())
            crateres.append((rf, rng.random() * TAU, d))
        crateres.sort(reverse=True)
        dets["crateres"] = [(ang, d, rf) for rf, ang, d in crateres if rf > 0.045]
        for rf, ang, d in crateres:
            r = max(2, int(R * rf))
            px, py = int(n / 2 + R * d * cos(ang)), int(n / 2 - R * d * sin(ang))
            pygame.draw.circle(tex, sombre, (px, py), r)
            pygame.draw.circle(tex, clair, (px, py), r, max(1, r // 5))
    else:
        # monde avec air : continents en amas irréguliers (les taches du corps),
        # calotte polaire au centre du disque ; une couche de nuages séparée (rendu)
        for ang, dist, taille, coul in c.taches:
            if dist > 0:
                coul_cont = melange(coul, c.couleur, 0.25)
                px, py = n / 2 + R * dist * cos(ang), n / 2 - R * dist * sin(ang)
                r = max(2, R * taille)
                if c.ocean:                       # liseré d'eau claire autour des côtes
                    pygame.draw.circle(tex, melange(c.couleur, BLANC, 0.28),
                                       (int(px), int(py)), int(r * 1.22))
                pygame.draw.circle(tex, coul_cont, (int(px), int(py)), int(r))
                dets["amas"].append((ang, dist, taille * 0.55, coul_cont))
                for _ in range(5):                # satellites : une côte découpée
                    ra = rng.random() * TAU
                    rr = r * (0.6 + 0.8 * rng.random())
                    if c.ocean:                   # le liseré suit chaque presqu'île
                        pygame.draw.circle(tex, melange(c.couleur, BLANC, 0.28),
                                           (int(px + rr * cos(ra)), int(py + rr * sin(ra))),
                                           max(2, int(r * (0.3 + 0.5 * rng.random()) * 1.18)))
                    pygame.draw.circle(tex, coul_cont,
                                       (int(px + rr * cos(ra)), int(py + rr * sin(ra))),
                                       max(2, int(r * (0.3 + 0.5 * rng.random()))))
                if c.ocean:                       # une baie découpée dans la côte
                    ra = rng.random() * TAU
                    rb = r * (0.55 + 0.30 * rng.random())
                    pygame.draw.circle(tex, c.couleur,
                                       (int(px + rb * cos(ra)), int(py + rb * sin(ra))),
                                       max(2, int(r * 0.32)))
                if c.villes:                      # des lumières sur les côtes, pour la nuit
                    villes = _VILLES.setdefault(c.nom, [])
                    for _ in range(18):
                        ra = rng.random() * TAU
                        rr = r * (0.98 + 0.16 * rng.random())
                        vx, vy = px + rr * cos(ra), py + rr * sin(ra)
                        d = hypot(vx - n / 2, vy - n / 2)
                        if d < R * 0.92:
                            villes.append((d / R, atan2(n / 2 - vy, vx - n / 2),
                                           1.2 + 1.6 * rng.random(), 0.5 + 0.5 * rng.random()))
            else:
                # calotte polaire : au centre du disque (vue du pôle), bord irrégulier
                pygame.draw.circle(tex, coul, (n // 2, n // 2), max(2, int(R * taille)))
                for _ in range(6):
                    ra = rng.random() * TAU
                    rr = R * taille * (1.0 + 0.7 * rng.random())
                    pygame.draw.circle(tex, coul,
                                       (int(n / 2 + rr * cos(ra)), int(n / 2 + rr * sin(ra))),
                                       max(2, int(R * taille * 0.5)))
        if not dets["amas"]:                      # Titan : mers sombres d'hydrocarbures
            for _ in range(6):
                rf = 0.10 + 0.20 * rng.random()
                d = (0.85 - rf) * sqrt(rng.random())
                a = rng.random() * TAU
                coul = melange(c.couleur, NOIR, 0.12 + 0.10 * rng.random())
                pygame.draw.circle(tex, coul,
                                   (int(n / 2 + R * d * cos(a)), int(n / 2 - R * d * sin(a))), int(R * rf))
                dets["amas"].append((a, d, rf * 0.55, coul))
        if c.nuages > 0.0:                        # la couche de nuages dérive à part (rendu)
            _NUAGES[c.nom] = _texture_nuages(c)
        if c.villes and c.nom not in _VILLES:     # des mers sans continent : quelques côtes
            _VILLES.setdefault(c.nom, [])
    # limb darkening : le bord du disque s'assombrit (deux contours fins)
    pygame.draw.circle(tex, melange(c.couleur, NOIR, 0.22), (n // 2, n // 2), int(R), 2)
    pygame.draw.circle(tex, melange(c.couleur, NOIR, 0.10), (n // 2, n // 2), int(R) - 3, 2)
    tex.blit(_MASQUE_TEX, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    _TEXTURES_BASE[c.nom] = tex
    _DETAILS[c.nom] = dets
    return tex


def _details_de(c):
    """Les gros détails d'un corps (cratères, amas, bandes de nuages), générés
    avec sa texture au besoin."""
    if c.nom not in _DETAILS:
        _texture_corps(c)
    return _DETAILS[c.nom]


_VILLES = {}       # nom du corps -> lumières des villes : (dist, angle, taille, éclat)
_NUAGES = {}       # nom du corps -> couche de nuages pré-rendue (transparente hors du disque)


def _texture_nuages(c):
    """Couche de nuages pré-rendue d'un corps avec air : des voiles clairs semi-
    transparents (virgules de cinq amas, contours antialiasés), blités avec une
    rotation propre (ils dérivent par rapport au sol)."""
    n = TEX_PLANETE
    R = n / 2.0 - 1.0
    tex = pygame.Surface((n, n), pygame.SRCALPHA)
    rng = random.Random(crc32(c.nom.encode("utf-8")) + 777)
    coul = melange((250, 250, 252), c.couleur_ciel, 0.22)
    nb = 5 + int(30 * c.nuages)
    r_base = R * (0.05 + 0.10 * c.nuages)
    for _ in range(nb):
        d = 0.92 * sqrt(rng.random())
        a = rng.random() * TAU
        px, py = n / 2 + R * d * cos(a), n / 2 - R * d * sin(a)
        r = r_base * (0.7 + 0.8 * rng.random())
        alpha = int(70 + 90 * rng.random())
        dr = rng.random() * TAU                   # la virgule s'étire dans une direction
        for k in range(5):
            ff = (k - 2) / 2.0
            cx = px + cos(dr) * r * ff * 1.4 + (rng.random() - 0.5) * r * 0.5
            cy = py + sin(dr) * r * ff * 1.4 + (rng.random() - 0.5) * r * 0.5
            rr = max(2, int(r * (1.0 - abs(ff) * 0.35)))
            try:
                gfxdraw.filled_circle(tex, int(cx), int(cy), rr, coul + (alpha,))
                gfxdraw.aacircle(tex, int(cx), int(cy), rr, coul + (alpha,))
            except (OverflowError, pygame.error):
                pass
    tex.blit(_MASQUE_TEX, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return tex


def _nuages_de(c):
    """La couche de nuages d'un corps (générée avec sa texture au besoin ; None si sans air)."""
    if c.nuages <= 0.0:
        return None
    if c.nom not in _NUAGES:
        _texture_corps(c)                         # remplit _NUAGES au passage
    return _NUAGES[c.nom]


def _angle_nuages(c, t):
    """Angle de la couche de nuages : la rotation du sol, plus une dérive lente."""
    return c.angle_rotation(t) + c.vitesse_rotation * 0.06 * t


def _villes_de(c):
    """Les lumières des villes d'un corps (générées avec sa texture au besoin)."""
    if not c.villes:
        return None
    if c.nom not in _VILLES:
        _texture_corps(c)
    return _VILLES[c.nom]


_ANNEAUX = {}      # nom du corps -> texture annulaire pré-rendue (stries + division)


def _anneaux_de(c):
    """La texture annulaire d'un corps, générée au besoin (None sans anneaux)."""
    if c.anneaux is None:
        return None
    if c.nom not in _ANNEAUX:
        _ANNEAUX[c.nom] = _texture_anneaux(c)
    return _ANNEAUX[c.nom]


def _texture_anneaux(c):
    """Les anneaux en annelets : l'opacité varie finement avec le rayon (stries,
    division de Cassini, fondus aux bords). Une passe par pixel, une fois pour toutes
    (les cercles concentriques de pygame laissent des failles qu'on voit en pointillés)."""
    n = 256
    centre = n / 2.0
    R = centre - 1.0
    r_int, r_ext = c.anneaux[0], c.anneaux[1]
    coul = c.anneaux[2]
    phi = (crc32(c.nom.encode("utf-8")) % 997) / 997.0 * 0.9
    alphas = []
    for d in range(int(R) + 1):
        f = (d / R * r_ext - r_int) / (r_ext - r_int)
        if f <= 0.0 or f >= 1.0:
            alphas.append(0)
            continue
        dense = 0.65 + 0.35 * sin(f * 34.0 + phi)
        if 0.72 < f < 0.82:
            dense *= 0.10                            # la division de Cassini
        if f < 0.06:
            dense *= f / 0.06                        # fondu au bord interne
        if f > 0.94:
            dense *= (1.0 - f) / 0.06                # fondu au bord externe
        alphas.append(int(235 * max(0.0, min(1.0, dense))))
    tex = pygame.Surface((n, n), pygame.SRCALPHA)
    for y in range(n):
        dy = y - centre + 0.5
        for x in range(n):
            d = int(hypot(x - centre + 0.5, dy))
            a = alphas[d] if d < len(alphas) else 0
            if a > 0:
                tex.set_at((x, y), (coul[0], coul[1], coul[2], a))
    return tex


_HALO = None       # disque dégradé du halo solaire (pré-rendu une fois)


def _halo_solaire():
    """Le halo du Soleil : une photosphère opaque entourée d'une lueur crème qui
    s'éteint en douceur (pré-rendu une fois, blité à l'échelle ensuite)."""
    global _HALO
    if _HALO is None:
        n = 128
        _HALO = pygame.Surface((n, n), pygame.SRCALPHA)
        R = n / 2.0 - 1.0
        for r in range(int(R), 0, -1):
            f = r / R
            a = 255 if f < 0.45 else int(255 * ((1.0 - f) / 0.55) ** 1.6)
            pygame.draw.circle(_HALO, (255, 214, 120, a), (n // 2, n // 2), r)
    return _HALO


def _blit_couche(surf, cam, c, sx, sy, rp, ang_ref, base, cache, prefixe="", budget=8_000_000,
                 taille_base=TEX_PLANETE):
    """Blit une couche carrée pré-rendue (texture du corps, nuages, halo) : agrandie au
    bon diamètre, tournée selon l'angle voulu et le miroir de la caméra. Clé quantisée
    (taille par 16 px, angle par 2°) : image stable = aucun calcul."""
    l, h = surf.get_size()
    if sx + rp < 0 or sx - rp > l or sy + rp < 0 or sy - rp > h:
        return                                    # la couche est entièrement hors écran
    taille = max(16, (int(2.0 * rp) + 15) // 16 * 16)
    taille = min(taille, int(max(l, h) * 1.5))    # jamais plus grand que l'écran (halo proche)
    dx, dy = cam.direction_ecran(cos(ang_ref), sin(ang_ref))
    deg = degrees(atan2(dy, dx))
    # rotation à appliquer à la couche (flippée si miroir) pour que le détail
    # d'angle `ang_ref` à l'écran tombe là où vers_ecran le met
    ang = 180.0 - deg if cam._mx < 0 else -deg
    ang = round(ang / 2.0) * 2.0                  # quantisé : une clé par orientation
    cle = (prefixe + c.nom, taille, int(ang / 2.0), cam._mx)
    tex = cache.get(cle)
    if tex is None:
        if cam._mx < 0:
            base = pygame.transform.flip(base, True, False)
        tex = pygame.transform.rotozoom(base, ang, taille / taille_base)
        cache[cle] = tex
        # budget mémoire : comme pour les ombres, la plus ancienne sort en premier
        pixels = sum(t.get_width() * t.get_height() for t in cache.values())
        while len(cache) > 1 and pixels > budget:
            vieille = cache.pop(next(iter(cache)))
            pixels -= vieille.get_width() * vieille.get_height()
    surf.blit(tex, tex.get_rect(center=(int(sx), int(sy))))


def _texture_ecran(surf, cam, c, sx, sy, rp, rot):
    """Blit la texture pré-rendue du corps (voir _blit_couche)."""
    _blit_couche(surf, cam, c, sx, sy, rp, rot, _texture_corps(c), _TEXTURES_ECRAN)


_rng = random.Random(7)
# Étoiles : (rayon normalisé, angle, luminosité, taille, phase, vitesse de
# scintillement, teinte de température : négative = rougeâtre, positive = bleutée).
# Dessinées en carrés de 1-2 px : le scintillement (sin) est réservé aux
# brillantes, les faibles (la très grande majorité) coûtent un seul fill.
_ETOILES = [(_rng.random() ** 0.5, _rng.random() * TAU,
             _rng.choice((40, 55, 70, 90, 90, 110, 120, 150, 200, 255)),
             _rng.choice((1, 1, 1, 1, 1, 2)), _rng.random() * TAU,
             _rng.choice((1.5, 2.5, 4.0, 7.0)), _rng.choice((-25, -15, 0, 0, 0, 15, 30)))
            for _ in range(340)]
# Voie lactée : une bande de points pâles précalculés (le long de la bande, écart
# gaussien, luminosité, taille, teinte crème), qui pivote en bloc avec le ciel.
_VL_RNG = random.Random(99)
_VOIE_LACTEE = [(2.0 * _VL_RNG.random() - 1.0,
                 max(-0.5, min(0.5, _VL_RNG.gauss(0.0, 0.13))),
                 _VL_RNG.choice((24, 30, 38, 48, 60)),
                 _VL_RNG.choice((1, 1, 1, 2)),
                 _VL_RNG.choice((-8, -4, 0, 6, 14)))
                for _ in range(360)]
TH0_VOIE_LACTEE = 0.92                     # orientation de la bande (rad)


def _dessiner_voie_lactee(surf, cam, noit):
    """La bande laiteuse du ciel profond : des points pâles précalculés, dessinés
    le long d'une diagonale fixe du ciel qui pivote avec la caméra."""
    demi = hypot(cam.l, cam.h) / 2
    s = -1.0 if MIROIR_X else 1.0
    th0 = TH0_VOIE_LACTEE + s * cam.angle
    ux, uy = cos(th0), sin(th0)
    for t_along, ecart, lum0, taille, bleu in _VOIE_LACTEE:
        lum = int(lum0 * noit)
        if lum < 8:
            continue
        x = int(cam.l / 2 + (ux * t_along - uy * ecart) * demi * 1.15)
        y = int(cam.h / 2 + (uy * t_along + ux * ecart) * demi * 1.15)
        if -2 < x < cam.l + 2 and -2 < y < cam.h + 2:
            surf.fill((lum, lum, min(255, max(lum + 12 + bleu, 0))), (x, y, taille, taille))


def _fond(surf, u, cam):
    """Ciel en dégradé (horizon clair, zénith sombre ; noir dans l'espace) puis étoiles."""
    ciel = 0.0
    fond = NOIR
    jour = 1.0
    a = cam.focus if cam.focus is not None else u.actif
    c = None
    if a is not None and not isinstance(a, Corps) and a.corps.atm_h > 0 and cam.zoom * a.corps.R > 900:
        c = a.corps
        e = u.etat(a)
        r = hypot(e[0], e[1])
        ciel = min(1.0, (3.0 * c.densite(r - c.R) / c.rho0) ** 0.5)
        bx, by = u.position_corps(c)
        ds = hypot(bx, by) or 1.0
        jour = max(0.06, min(1.0, 0.5 + 1.2 * (-(e[0] * bx + e[1] * by) / (r * ds))))
        ciel *= jour
    if ciel > 0.02:
        bas = melange(NOIR, c.couleur_ciel, min(1.0, ciel * 1.3))
        crep = max(0.0, 1.0 - abs(jour - 0.32) / 0.32)     # Soleil bas : aube ou crépuscule
        if crep > 0.0:
            bas = melange(bas, (255, 140, 68), crep * 0.45)
        degrade_vertical(surf, melange(NOIR, c.couleur_ciel, ciel * 0.35), bas)
        fond = melange(NOIR, c.couleur_ciel, ciel)
    else:
        surf.fill(NOIR)
    if ciel < 0.7:
        instant = pygame.time.get_ticks() / 1000.0
        demi = hypot(cam.l, cam.h) / 2
        s = -1.0 if MIROIR_X else 1.0
        noit = 1.0 - ciel / 0.7
        for rr, th, lum0, taille, phase, vit, bleu in _ETOILES:
            if lum0 <= 120 and taille == 1:            # étoile faible : fixe, pas de sin
                lum = int(lum0 * noit)
            else:
                lum = int(lum0 * noit * (0.75 + 0.25 * sin(instant * vit + phase)))
            if lum < 10:
                continue
            ang = th + s * cam.angle
            x = int(cam.l / 2 + rr * demi * cos(ang))
            y = int(cam.h / 2 + rr * demi * sin(ang))
            coul = (lum, lum, min(255, max(lum + 15 + bleu, 0)))
            surf.fill(coul, (x, y, taille, taille))
            if lum0 == 255 and lum > 150:              # croix sur les plus brillantes
                pygame.draw.line(surf, coul, (x - 3 * taille, y), (x + 4 * taille, y))
                pygame.draw.line(surf, coul, (x, y - 3 * taille), (x, y + 4 * taille))
        if ciel < 0.25:                                # Voie lactée, dans le noir profond
            _dessiner_voie_lactee(surf, cam, 1.0 - ciel / 0.25)
        if ciel < 0.15:                                # étoile filante, une toutes les 17 s
            periode = 17.0
            phase = (instant % periode) / periode
            if phase < 0.05:
                f = phase / 0.05
                alea = random.Random(int(instant / periode))
                x0, y0 = alea.random() * cam.l * 0.8, alea.random() * cam.h * 0.4
                vx, vy = 400 + 300 * alea.random(), 150 + 100 * alea.random()
                lum = int(220 * sin(pi * f))           # s'allume puis s'éteint
                if lum > 40:
                    xa, ya = x0 + vx * f, y0 + vy * f
                    xb, yb = x0 + vx * (f - 0.06), y0 + vy * (f - 0.06)
                    pygame.draw.aaline(surf, (lum, lum, min(255, lum + 20)), (xb, yb), (xa, ya))
    return fond


def _dessiner_corps(surf, u, cam, c, fond):
    L, H = surf.get_size()
    bx, by = u.position_corps(c)
    sx, sy = cam.vers_ecran(bx, by)
    rp = c.R * cam.zoom
    # orbite du corps autour de son parent (cachée quand le corps est gros à l'écran)
    if c.parent is not None and rp < 40 and not c.asteroide:   # pas d'orbite pour les astéroïdes :
        px, py = cam.vers_ecran(*u.position_corps(c.parent))  # trois cercles sur celui de la Terre
        ro = c.a * cam.zoom
        if 12 < ro <= 40.0 * max(L, H):       # au-delà, l'arc traverse l'écran en ligne droite
            cercle(surf, melange(NOIR, c.couleur, 0.35), px, py, ro)
    r_max = max(rp * (c.anneaux[1] if c.anneaux else 1.0), (c.R + c.atm_h) * cam.zoom, 4)
    if sx + r_max < 0 or sx - r_max > L or sy + r_max < 0 or sy - r_max > H:
        return
    if rp < 2.0:
        petit = (c.parent and c.parent.parent) or c.asteroide
        pygame.draw.circle(surf, c.couleur, (int(sx), int(sy)), 2 if petit else 3)
    else:
        soleil_x, soleil_y = cam.direction_ecran(-bx, -by)        # direction du Soleil à l'écran
        if c.etoile:
            _blit_couche(surf, cam, c, sx, sy, rp * 2.2, 0.0, _halo_solaire(),
                         _TEXTURES_ECRAN, "h", taille_base=128)
        if c.anneaux:
            if rp >= 14:                          # annelets pré-rendus, division de Cassini
                _blit_couche(surf, cam, c, sx, sy, rp * c.anneaux[1], 0.0,
                             _anneaux_de(c), _TEXTURES_ECRAN, "a")
            else:
                disque(surf, c.anneaux[2], sx, sy, rp * c.anneaux[1])
        if c.atm_h > 0 and hypot(cam.x - bx, cam.y - by) > c.R + c.atm_h:
            # halo atmosphérique, vu de l'espace seulement : de l'intérieur, les
            # disques recouvriraient tout l'écran et écraseraient le dégradé du ciel
            for k, f in enumerate((0.07, 0.15, 0.26, 0.4, 0.58)):
                disque(surf, melange(fond, c.couleur_ciel, f), sx, sy, (c.R + c.atm_h * (1 - k / 5)) * cam.zoom)
        # vu de près : éclairage local. Aussi depuis l'intérieur de l'air quand le disque
        # déborde l'écran : les couches « vues de l'espace » (disque, détails, nuages) y
        # bavent sur le ciel sinon (capture du 31/12 : voiles sombres en escalier au-dessus
        # de l'horizon à 2,4 km, zooms intermédiaires)
        dedans = c.atm_h > 0 and hypot(cam.x - bx, cam.y - by) < c.R + c.atm_h \
            and rp * 2 > hypot(cam.l, cam.h)
        if (rp > RAYON_GRAND_CERCLE or dedans) and not c.etoile:
            ds = hypot(bx, by) or 1.0
            dx, dy = cam.x - bx, cam.y - by
            dd = hypot(dx, dy) or 1.0
            jour = max(0.0, min(1.0, 0.5 + 1.5 * (-(dx * bx + dy * by) / (dd * ds))))
            # en se rapprochant, la couleur « vue de l'espace » devient la couleur du sol
            f = min(1.0, (rp - RAYON_GRAND_CERCLE) / (3.0 * RAYON_GRAND_CERCLE))
            sol = melange(melange(c.couleur_nuit, c.couleur, jour),
                          melange(c.couleur_sol_nuit, c.couleur_sol, jour), f)
            disque(surf, sol, sx, sy, rp)
            pts_terrain = _terrain_relief(surf, u, cam, c, bx, by, sol)
            _decor_sol(surf, u, cam, c, melange(sol, NOIR, 0.15))
            if c.ocean:
                _reflet_ocean(surf, u, cam, c)
            if c.atm_h > 0 and pts_terrain:           # brume d'altitude sur le sol proche
                rcx, rcy = cam.x - bx, cam.y - by
                rb = hypot(rcx, rcy) or 1.0
                ds = hypot(bx, by) or 1.0
                jour_b = max(0.06, min(1.0, 0.5 + 1.2 * (-(rcx * bx + rcy * by) / (rb * ds))))
                brume = min(1.0, (3.0 * c.densite(max(0.0, rb - c.R)) / c.rho0) ** 0.5) \
                    if c.rho0 > 0.0 else 0.0
                brume *= jour_b
                if brume > 0.1:
                    ciel = c.couleur_ciel
                    try:                      # silhouette grossière : SDL_gfx ralentit
                        pts_b = pts_terrain[::8]          #   sur les polygones longs
                        gfxdraw.filled_polygon(surf, [(int(x), int(y)) for x, y in pts_b],
                                               (ciel[0], ciel[1], ciel[2], int(60 * brume)))
                    except (OverflowError, pygame.error):
                        pass
        else:
            if rp <= TEX_RMAX:                    # texture pré-rendue : tous les détails
                _texture_ecran(surf, cam, c, sx, sy, rp, c.angle_rotation(u.t))
                if c.nuages > 0.0 and rp >= 60.0:  # les nuages dérivent : couche tournée à part
                    _blit_couche(surf, cam, c, sx, sy, rp, _angle_nuages(c, u.t),
                                 _nuages_de(c), _TEXTURES_ECRAN, "n")
            else:
                disque(surf, c.couleur, sx, sy, rp)
                if rp > 10:
                    rot = c.angle_rotation(u.t)
                    sombre = melange(c.couleur, NOIR, 0.18)
                    clair = melange(c.couleur, BLANC, 0.18)
                    dets = _details_de(c)

                    def tache(ang, dist, taille, ced, coul):
                        tx, ty = cam.vers_ecran(bx + c.R * dist * cos(ang + rot),
                                                by + c.R * dist * sin(ang + rot))
                        rt = max(1, int(rp * taille))
                        if rt < 3:                     # trop petit pour un bord adouci
                            pygame.draw.circle(surf, coul, (int(tx), int(ty)), rt)
                        else:                          # bord adouci : auréole puis cœur
                            if ced and dist > 0:       # eaux claires autour des côtes
                                pygame.draw.circle(surf, melange(c.couleur, BLANC, 0.3),
                                                   (int(tx), int(ty)), int(rt * 1.22))
                            pygame.draw.circle(surf, melange(coul, c.couleur, 0.5), (int(tx), int(ty)), rt)
                            pygame.draw.circle(surf, coul, (int(tx), int(ty)), int(rt * 0.65))

                    if c.gazeux:
                        # zones équatoriales en bandes : chaque zone = le disque
                        # tronqué entre deux latitudes (deux arcs, fermeture par les
                        # cordes) — la même image que les rubans de la texture
                        ux, uy = cam.direction_ecran(cos(rot + pi / 2), sin(rot + pi / 2))
                        ex, ey = cam.direction_ecran(cos(rot), sin(rot))
                        for f, coul in dets["bandes"]:
                            sa = asin(f)
                            pts = []
                            for a in (sa - 2.0 * sa * i / 8.0 for i in range(9)):
                                pts.append((sx + rp * (ux * sin(a) + ex * cos(a)),
                                            sy + rp * (uy * sin(a) + ey * cos(a))))
                            for a in (pi + sa - 2.0 * sa * i / 8.0 for i in range(9)):
                                pts.append((sx + rp * (ux * sin(a) + ex * cos(a)),
                                            sy + rp * (uy * sin(a) + ey * cos(a))))
                            pygame.draw.polygon(surf, coul, pts)
                        for ang, dist, taille, coul in c.taches:
                            if dist > 0:               # tempêtes au-dessus des bandes
                                tache(ang, dist, taille, c.ocean, coul)
                    else:
                        for ang, dist, taille, coul in c.taches:
                            tache(ang, dist, taille, c.ocean, coul)
                        if c.atm_h == 0:
                            for ang, d, rf in dets["crateres"]:  # les plus gros cratères, tournés
                                tx, ty = cam.vers_ecran(bx + c.R * d * cos(ang + rot), by + c.R * d * sin(ang + rot))
                                rt = int(rp * rf)
                                if rt > 3:
                                    pygame.draw.circle(surf, sombre, (int(tx), int(ty)), rt)
                                    pygame.draw.circle(surf, clair, (int(tx), int(ty)), rt, max(1, rt // 5))
                        else:
                            for ang, d, rf, coul in dets["amas"]:   # satellites des continents
                                tx, ty = cam.vers_ecran(bx + c.R * d * cos(ang + rot), by + c.R * d * sin(ang + rot))
                                rt = int(rp * rf)
                                if rt > 2:
                                    pygame.draw.circle(surf, coul, (int(tx), int(ty)), rt)
            if not c.etoile and rp > 5 and abs(sx) < 9000 and abs(sy) < 9000:
                a0 = atan2(-soleil_y, -soleil_x)                  # direction de la nuit
                # avec air : l'ombre gagne le halo, et le terminateur s'orange
                r_ombre = max(rp, (c.R + c.atm_h) * cam.zoom) if c.atm_h > 0 else rp
                if c.anneaux:
                    r_ombre = max(r_ombre, rp * c.anneaux[1])   # la nuit gagne les anneaux
                _ombre_nuit(surf, sx, sy, r_ombre, a0, crepuscule=c.atm_h > 0)
            if c.villes and 25.0 < rp <= TEX_RMAX:    # les villes s'allument côté nuit
                _lumiere_villes(surf, u, cam, c)
    # sphère d'influence et nom
    rs = c.soi * cam.zoom if c.soi < INFINI else 0
    if 40 < rs < 30000 and rp < 400:
        cercle(surf, melange(fond, c.couleur, 0.22), sx, sy, rs)
    # astéroïde : son nom vient dès que son écart à la Terre tient à l'écran (26 px)
    ecart = abs(c.a - u.terre.a) * cam.zoom if c.asteroide else c.a * cam.zoom
    if rp < 90 and (c.parent is None or ecart > (26 if c.asteroide else 45)):
        texte(surf, t(c.nom), (sx, sy + max(rp, 3) + 4), 13, melange(GRIS, c.couleur, 0.4), ancre="hc")


def _terrain_relief(surf, u, cam, c, bx, by, couleur):
    """Silhouette bosselée du terrain, vue de près : remplace le bord lisse du disque.
    Renvoie le polygone dessiné (pour la brume), ou None si rien n'est dessiné."""
    if c.relief_max <= 0.0:
        return None
    z = cam.zoom
    ang0 = atan2(cam.y - by, cam.x - bx)              # direction du sol sous la caméra
    # demi-largeur angulaire : le coin de l'écran, plus une marge bornée (40 px, pas 0.05*R*z !)
    demi = min(pi, (hypot(cam.l, cam.h) / 2 + 40) / z / c.R)
    pas = max(2, min(500, int(demi * c.R * z / 8.0)))  # un point tous les ~8 px, 500 au plus
    rot = c.angle_rotation(u.t)
    pts = []
    for i in range(-pas, pas + 1):
        a = ang0 + demi * i / pas
        r = c.R + c.relief(a - rot)
        pts.append(cam.vers_ecran(bx + r * cos(a), by + r * sin(a)))
    # referme juste sous le bord (en espace écran) : fermer par l'intérieur du corps
    # ferait un polygone aux coordonnées énormes, que pygame scanne très lentement
    bas = cam.l + cam.h + 100.0                       # assez bas pour couvrir l'écran
    pts.append((pts[-1][0], pts[-1][1] + bas))
    pts.append((pts[0][0], pts[0][1] + bas))
    pygame.draw.polygon(surf, couleur, pts)
    return pts


def _decor_sol(surf, u, cam, c, couleur):
    """Décor près du sol : cailloux, petits cratères et taches de couleur,
    déterministes (graine = colonne k + nom du corps) : la surface défile avec
    une vraie sensation de terrain, et chaque lieu a son décor."""
    bx, by = u.position_corps(c)
    rot = c.angle_rotation(u.t)
    # altitude au-dessus du terrain réel (relief compris), pas de la sphère moyenne :
    # posé sur un relief haut, la distance à c.R suffit à tuer le décor autrement
    alt = hypot(cam.x - bx, cam.y - by) - c.R - c.relief(atan2(cam.y - by, cam.x - bx) - rot)
    if alt * cam.zoom > hypot(cam.l, cam.h):
        return
    esp = 10.0 ** ceil(log10(90.0 / cam.zoom))
    k0 = int(round((atan2(cam.y - by, cam.x - bx) - rot) * c.R / esp))
    graine = crc32(c.nom.encode("utf-8"))
    fonce = melange(couleur, NOIR, 0.35)
    clair = melange(couleur, BLANC, 0.22)
    taches_couleur = [tc for _, d, _, tc in c.taches if d > 0] or [fonce]
    cratere = c.atm_h == 0 and not c.gazeux and not c.etoile
    dxs, dys = cam.direction_ecran(-bx, -by)       # vers le Soleil à l'écran
    dn = hypot(dxs, dys) or 1.0
    dxs, dys = -dxs / dn, -dys / dn                # vers l'anti-Soleil : les ombres vivent là

    def ombre_caillou(t, ox, oy):
        try:
            gfxdraw.filled_ellipse(surf, int(ox + dxs * (t + 1.5)), int(oy + dys * (t + 1.5)),
                                   int(t * 0.9) + 1, int(t * 0.5) + 1, (15, 18, 30, 55))
        except (OverflowError, pygame.error):
            pass

    for k in range(k0 - 14, k0 + 15):
        ang = k * esp / c.R + rot
        h = (k * 2654435761 + graine) & 0xffff
        t = 2 + h % 5
        rh = c.R + c.relief(k * esp / c.R) - 0.2 * t / cam.zoom
        px, py = cam.vers_ecran(bx + rh * cos(ang), by + rh * sin(ang))
        if -14 < px < cam.l + 14 and -14 < py < cam.h + 14:
            mode = (h >> 5) & 3
            if mode == 0 or (not cratere and mode == 1):
                ombre_caillou(t, px, py)
                pygame.draw.circle(surf, fonce, (int(px), int(py)), t)                  # caillou sombre
            elif cratere and mode == 1:
                r = 3 + (h >> 7) % 9                                                    # cratère au sol
                pygame.draw.circle(surf, melange(couleur, NOIR, 0.28), (int(px), int(py)), r)
                pygame.draw.circle(surf, clair, (int(px), int(py)), r, max(1, r // 4))
            elif mode == 2:
                pygame.draw.circle(surf, taches_couleur[h % len(taches_couleur)],
                                   (int(px), int(py)), 3 + (h >> 9) % 7)                # tache de couleur
            else:
                ombre_caillou(t, px, py)
                pygame.draw.circle(surf, clair, (int(px), int(py)), 2 + (h >> 11) % 6)  # caillou clair


_REFLETS = {}      # nom du corps -> liste d'étincelles (le long du Soleil, écart latéral, taille, éclat)


def _reflet_ocean(surf, u, cam, c):
    """Chemin d'étincelles du Soleil sur un océan, vu de près : de petits éclats clairs
    dispersés autour du point subsolaire, précalculés (déterministes, coût nul par image
    en dehors des cercles eux-mêmes)."""
    bx, by = u.position_corps(c)
    sx, sy = cam.vers_ecran(bx, by)
    rp = c.R * cam.zoom
    dx, dy = cam.direction_ecran(-bx, -by)         # vers le Soleil à l'écran
    n = hypot(dx, dy) or 1.0
    dx, dy = dx / n, dy / n
    etincelles = _REFLETS.get(c.nom)
    if etincelles is None:
        rng = random.Random(crc32(c.nom.encode("utf-8")) + 4242)
        etincelles = [(0.04 + 0.22 * rng.random() ** 1.6, (rng.random() - 0.5) * 0.14,
                       0.8 + 1.8 * rng.random(), 0.35 + 0.65 * rng.random()) for _ in range(26)]
        _REFLETS[c.nom] = etincelles
    for f, lat, taille, eclat in etincelles:
        try:
            gfxdraw.filled_circle(surf, int(sx + (dx * f - dy * lat) * rp),
                                  int(sy + (dy * f + dx * lat) * rp), int(taille),
                                  (255, 246, 214, int(60 * eclat)))
        except (OverflowError, pygame.error):
            pass


def _lumiere_villes(surf, u, cam, c):
    """Les lumières des villes d'un corps peuplé, la nuit : des petits points jaunes
    sur la face sombre, atténués près du terminateur et éteints côté jour. Précalculées
    avec la texture, tournées comme elle."""
    bx, by = u.position_corps(c)
    sx, sy = cam.vers_ecran(bx, by)
    rp = c.R * cam.zoom
    rot = c.angle_rotation(u.t)
    soleil_x, soleil_y = cam.direction_ecran(-bx, -by)
    a0 = atan2(-soleil_y, -soleil_x)              # direction de la nuit, à l'écran
    dnx, dny = cos(a0), sin(a0)
    for d, ang, taille, eclat in _villes_de(c):
        fx, fy = cam.vers_ecran(bx + c.R * d * cos(ang + rot), by + c.R * d * sin(ang + rot))
        f = ((fx - sx) * dnx + (fy - sy) * dny) / rp      # > 0 : côté nuit
        if f <= 0.10:
            continue                              # plein jour : le Soleil l'emporte
        alpha = int(215 * min(1.0, (f - 0.10) * 2.5) * eclat)
        if alpha < 12:
            continue
        try:
            gfxdraw.filled_circle(surf, int(fx), int(fy), int(taille), (255, 212, 128, alpha))
        except (OverflowError, pygame.error):
            pass


def _pas_de_tir(surf, u, cam):
    if cam.zoom < 0.08:
        return
    c = u.terre
    bx, by = u.position_corps(c)
    ang = LONGITUDE_PAS_DE_TIR + c.angle_rotation(u.t)
    ox, oy = cam.vers_ecran(bx + c.R * cos(ang), by + c.R * sin(ang))
    if not (-400 < ox < cam.l + 400 and -400 < oy < cam.h + 400):
        return
    hx, hy = cam.direction_ecran(cos(ang), sin(ang))              # vers le haut
    ex, ey = cam.direction_ecran(-sin(ang), cos(ang))             # vers l'est
    z = cam.zoom

    def P(e, h):
        return ox + (ex * e + hx * h) * z, oy + (ey * e + hy * h) * z

    pygame.draw.polygon(surf, (120, 124, 132), [P(-14, -2.5), P(14, -2.5), P(14, 0), P(-14, 0)])
    pygame.draw.polygon(surf, (90, 94, 102), [P(-14, -0.5), P(14, -0.5), P(14, 0), P(-14, 0)])
    pygame.draw.polygon(surf, (150, 64, 54), [P(-9.5, 0), P(-7.5, 0), P(-7.5, 30), P(-9.5, 30)])
    for h in range(4, 30, 5):
        pygame.draw.line(surf, (200, 110, 95), P(-9.5, h), P(-7.5, h + 3))
    pygame.draw.polygon(surf, (150, 64, 54), [P(-7.5, 19), P(-2.5, 19), P(-2.5, 20), P(-7.5, 20)])
    # balise rouge clignotante au sommet de la tour
    if pygame.time.get_ticks() % 1100 < 450:
        tx, ty = P(-8.5, 30.5)
        pygame.draw.circle(surf, (255, 70, 55), (int(tx), int(ty)), 2)
        pygame.draw.circle(surf, (255, 70, 55), (int(tx), int(ty)), 4, 1)


def _drapeaux_sol(surf, u, cam):
    """Les drapeaux plantés (univers.drapeaux_sol) : un petit mât et un fanion rouge."""
    if cam.zoom < 0.06 or not u.drapeaux_sol:
        return
    positions = {}                    # centre de chaque corps (la liste peut en répéter)
    for d in u.drapeaux_sol:
        c = u.par_nom.get(d["corps"])
        if c is None:                 # corps inconnu (sauvegarde d'une autre version)
            continue
        if c not in positions:
            positions[c] = u.position_corps(c)
        bx, by = positions[c]
        ang = d["longitude"] + c.angle_rotation(u.t)
        r = c.R + c.relief(d["longitude"])
        ox, oy = cam.vers_ecran(bx + r * cos(ang), by + r * sin(ang))
        if not (-20 < ox < cam.l + 20 and -20 < oy < cam.h + 20):
            continue
        hx, hy = cam.direction_ecran(cos(ang), sin(ang))          # vers le haut
        ex, ey = cam.direction_ecran(-sin(ang), cos(ang))         # vers l'est
        z = cam.zoom

        def P(e, h, ox=ox, oy=oy, hx=hx, hy=hy, ex=ex, ey=ey, z=z):
            return ox + (ex * e + hx * h) * z, oy + (ey * e + hy * h) * z

        pygame.draw.line(surf, (200, 204, 214), P(0, 0), P(0, 2.5))
        pygame.draw.polygon(surf, couleur_fanion(), [P(0, 2.5), P(1.4, 2.15), P(0, 1.8)])


def _anomalies_troncon(tr, t, n, dense):
    """Anomalies (E ou H) échantillonnées le long d'un tronçon, du présent vers la fin."""
    orb = tr.orbite
    ta = max(t, tr.t0)
    A0 = orb.anomalie(ta)
    ferme = tr.fin in (None, "revoir") and orb.elliptique
    if ferme:
        A1 = A0 + TAU
    elif tr.t1 < INFINI:
        A1 = orb.anomalie(tr.t1)
    else:
        A1 = max(A0 + 0.5, acosh(max(1.0, (60.0 * orb.rp / -orb.a + 1.0) / orb.e)))
    out = []
    for k in range(n + 1):
        f = k / n
        if ferme:
            f = f - sin(TAU * f) / TAU          # points resserrés près du vaisseau
        elif dense:
            f = f ** 1.7
        out.append(A0 + (A1 - A0) * f)
    return out


def point_trajectoire(u, cam, tr, indice, t):
    """Position dans le monde d'un point de trajectoire, à l'instant t."""
    x, y = tr.orbite.position(t)
    corps = tr.corps
    if indice > 0 and tr.entree and cam.focus is not corps:   # survol futur : là où sera le corps
        ox, oy = u.position_corps(corps.parent)
        cx, cy = corps.position_relative(t)
        return ox + cx + x, oy + cy + y
    ox, oy = u.position_corps(corps)
    return ox + x, oy + y


def _dessiner_trajectoire(surf, u, cam, troncons, couleurs, marqueurs=True, echantillons=None,
                          depart=None):
    t = u.t
    for i, tr in enumerate(troncons):
        if tr.t1 <= t and tr.fin is not None:
            continue
        orb, c = tr.orbite, tr.corps
        couleur = couleurs[i % len(couleurs)]
        dans_parent = i > 0 and tr.entree and cam.focus is not c
        if dans_parent:                        # survol futur : dessiné là où sera le corps
            ox, oy = u.position_corps(c.parent)
        else:
            ox, oy = u.position_corps(c)
        # nombre de points selon la taille de l'orbite à l'écran : inutile d'en mettre
        # 150 pour un cercle de 40 px (et chaque point coûte du trig + une projection)
        if echantillons is not None:
            n = 150 if i == 0 else 90          # résolution complète pour les aides au pilotage
        else:
            r_ecran = (orb.ra if orb.ra < INFINI else orb.rp) * cam.zoom
            n = 150 if r_ecran > 600 else 90 if r_ecran > 200 else 48 if r_ecran > 60 else 24
        pts = []
        for A in _anomalies_troncon(tr, t, n, i == 0):
            x, y = orb.position_depuis_anomalie(A)
            tA = orb.temps_de_anomalie(A) if (dans_parent or echantillons is not None) else 0.0
            if dans_parent:
                cx, cy = c.position_relative(tA)
                x, y = x + cx, y + cy
            p = cam.vers_ecran(ox + x, oy + y)
            pts.append(p)
            if echantillons is not None:
                echantillons.append((p[0], p[1], tA))
        if i == 0 and depart is not None:
            pts[0] = depart                      # la ligne part de la vraie position du vaisseau
        ligne_brisee(surf, couleur, pts)
        if not marqueurs:
            continue

        taille = (orb.ra if orb.elliptique and orb.ra < INFINI else 4.0 * orb.rp) * cam.zoom

        def marque(delai, libelle, coul):
            if taille < 45 or delai is None or (max(t, tr.t0) + delai > tr.t1 and tr.fin not in (None, "revoir")):
                return
            tm = max(t, tr.t0) + delai
            x, y = orb.position(tm)
            if dans_parent:
                cx, cy = c.position_relative(tm)
                x, y = x + cx, y + cy
            px, py = cam.vers_ecran(ox + x, oy + y)
            if -50 < px < cam.l + 50 and -50 < py < cam.h + 50:
                pygame.draw.circle(surf, coul, (int(px), int(py)), 4, 1)
                texte(surf, libelle, (px + 7, py - 8), 12, coul)

        base = max(t, tr.t0)
        nom = (" " + c.nom) if i > 0 else ""
        marque(orb.delai_periapside(base), "Pe%s %s" % (nom, fmt_distance(orb.rp - c.R)), couleur)
        if orb.elliptique and orb.ra < c.soi:
            marque(orb.delai_apoapside(base), "Ap%s %s" % (nom, fmt_distance(orb.ra - c.R)), couleur)
        if tr.fin in ("atmo", "impact", "sortie", "entree") and pts:
            px, py = pts[-1]
            if -50 < px < cam.l + 50 and -50 < py < cam.h + 50:
                if tr.fin in ("atmo", "impact"):
                    pygame.draw.line(surf, ROUGE, (px - 5, py - 5), (px + 5, py + 5), 2)
                    pygame.draw.line(surf, ROUGE, (px - 5, py + 5), (px + 5, py - 5), 2)
                else:
                    pygame.draw.circle(surf, couleur, (int(px), int(py)), 3)
        if dans_parent:                        # fantôme du corps au moment du survol
            d = orb.delai_periapside(tr.t0)
            tm = tr.t0 + (d if d is not None and tr.t0 + d < tr.t1 else 0.0)
            cx, cy = c.position_relative(tm)
            px, py = cam.vers_ecran(ox + cx, oy + cy)
            cercle(surf, melange(NOIR, c.couleur, 0.6), px, py, max(3, c.R * cam.zoom))
            cercle(surf, melange(NOIR, c.couleur, 0.3), px, py, c.soi * cam.zoom)


def _ombre_portee(surf, u, cam, v, g):
    """Ombre du vaisseau projetée au sol : ellipse sombre décalée à l'opposé du Soleil,
    qui pâlit et s'étire avec l'altitude (un repère précieux à l'atterrissage)."""
    c = v.corps
    if c.gazeux:
        return                                     # pas de sol sur un géant gazeux
    alt = u.altitude(v)
    if alt * cam.zoom > 90.0:
        return                                     # trop haut : l'ombre s'est effacée
    e = u.etat(v)
    r = hypot(e[0], e[1]) or 1.0
    bx, by = u.position_corps(c)
    rx, ry = e[0] / r, e[1] / r                    # verticale locale (vers le haut)
    sxw, syw = -(bx + e[0]), -(by + e[1])          # direction du Soleil depuis le vaisseau
    sn = hypot(sxw, syw) or 1.0
    pr = (sxw * rx + syw * ry) / sn
    tx, ty = sxw / sn - pr * rx, syw / sn - pr * ry    # le long du sol, vers le Soleil
    tn = hypot(tx, ty)
    dec = min(6.0, 0.9 * alt)                      # décalage de l'ombre (m), borné
    if tn > 1e-6:
        tx, ty = tx / tn * dec, ty / tn * dec
    else:
        tx = ty = 0.0                              # Soleil au zénith : l'ombre reste dessous
    px, py = cam.vers_ecran(bx + (r - alt) * rx + tx, by + (r - alt) * ry + ty)
    if not (-40 < px < cam.l + 40 and -40 < py < cam.h + 40):
        return
    alpha = int(115 * exp(-alt / 30.0))
    if alpha < 10:
        return
    if tn > 1e-6:
        ex, ey = cam.direction_ecran(tx, ty)
        en = hypot(ex, ey) or 1.0
        ex, ey = ex / en, ey / en
    else:
        ex, ey = cam.direction_ecran(rx, ry)
        en = hypot(ex, ey) or 1.0
        ex, ey = -ex / en, -ey / en
    lpx = g.longueur * 0.55 * cam.zoom * (1.0 + alt / 60.0)
    wpx = max(1.5, max(g.largeurs) * 0.55 * cam.zoom)
    try:
        pts = [(int(px + (ex * cos(TAU * k / 14) - ey * sin(TAU * k / 14) * wpx / lpx) * lpx),
                int(py + (ey * cos(TAU * k / 14) + ex * sin(TAU * k / 14) * wpx / lpx) * lpx))
               for k in range(14)]
        gfxdraw.filled_polygon(surf, pts, (10, 12, 20, alpha))
    except (OverflowError, pygame.error):
        pass


def _vieillir_fumee(u, dt_r):
    """Fait vieillir la traînée de fumée (temps réel : les bouffées flottent dans l'air)."""
    fumee = getattr(u, "fumee", None)
    if not fumee:
        return
    for k in range(len(fumee) - 1, -1, -1):
        corps, lon, r, vt, vr, age, ti = fumee[k]
        age += dt_r
        if age > 4.0:
            fumee.pop(k)
        else:
            frein = 1.0 - 0.3 * dt_r
            fumee[k] = (corps, lon + vt * dt_r / max(r, 1.0), r + vr * dt_r,
                        vt * frein, vr * frein, age, ti)


def _au_monde(u, corps, lon, r):
    """Position absolue d'un point rangé dans le repère tournant d'un corps : le corps a
    tourné et parcouru son orbite depuis, le point est resté sur son sol."""
    cx, cy = u.position_corps(corps)
    ang = lon + corps.angle_rotation(u.t)
    return cx + r * cos(ang), cy + r * sin(ang)


def position_fumee(u, f):
    """Position absolue d'une bouffée de la traînée de fumée."""
    return _au_monde(u, f[0], f[1], f[2])


def position_bouffee(u, b):
    """Position absolue d'une bouffée de gaz, d'étincelles ou de poussière (jeu/chocs.py)."""
    return _au_monde(u, b[0], b[1], b[2])


def _dessiner_fumee(surf, u, cam):
    """La traînée de fumée du décollage : bouffées grises qui s'éloignent du pied du
    moteur, grandissent et pâlissent."""
    for f in getattr(u, "fumee", []):
        sx, sy = cam.vers_ecran(*position_fumee(u, f))
        age, ti = f[5], f[6]
        r = max(2.0, ti * 2.6 * cam.zoom * (0.5 + 1.4 * age))
        if -r < sx < cam.l + r and -r < sy < cam.h + r:
            try:
                gfxdraw.filled_circle(surf, int(sx), int(sy), int(r),
                                      (150, 150, 156, int(80 * (1.0 - age / 4.0))))
            except (OverflowError, pygame.error):
                pass


def _dessiner_vaisseaux(surf, u, cam, dt, flexion=None):
    a = u.actif
    for v in u.vaisseaux:
        if v.detruit:
            continue
        ax, ay = u.position_absolue(v)
        sx, sy = cam.vers_ecran(ax, ay)
        if not (-600 < sx < cam.l + 600 and -600 < sy < cam.h + 600):
            continue
        g = v.geometrie()
        couleur = BLANC if v is a else (MAGENTA if v is u.cible else
                                        (GRIS if v.type() == "debris" else CYAN))
        if g.longueur * cam.zoom > 12:
            dx, dy = cam.direction_ecran(cos(v.angle), sin(v.angle))
            px, py = cam.direction_ecran(-sin(v.angle), cos(v.angle))
            z = cam.zoom
            flamme = 0.0
            rho = v.corps.densite(u.altitude(v))
            if v.mode == "physique" and v.gaz > 0 and (v.carburant_actif()[0] > 0 or
                                                      v.carburant_boosters()[0] > 0):
                flamme = v.gaz
                fumee = getattr(u, "fumee", None)
                if fumee is not None and rho > 0.25:      # traînée dans l'air dense
                    u.fumee_chrono += dt
                    while u.fumee_chrono > 0.075 and len(fumee) < 40:
                        u.fumee_chrono -= 0.075
                        # rangée dans le repère tournant de la planète : la bouffée reste dans
                        # l'air où le moteur l'a laissée (en absolu, la Terre file à 3 km/s)
                        nx, ny = cos(v.angle), sin(v.angle)
                        fumee.append((v.corps,) + mod_chocs.au_sol(
                            v.corps, u.position_corps(v.corps), u.t,
                            ax - nx * g.longueur * 0.5 + (random.random() - 0.5) * g.longueur * 0.4,
                            ay - ny * g.longueur * 0.5 + (random.random() - 0.5) * g.longueur * 0.4,
                            -nx * 22.0 + (random.random() - 0.5) * 10.0,
                            -ny * 22.0 + (random.random() - 0.5) * 10.0) + (0.0, 1.0))
            # éclairage solaire : le vaisseau s'assombrit du côté nuit, comme les planètes
            e = u.etat(v)
            bx, by = u.position_corps(v.corps)
            r = hypot(e[0], e[1]) or 1.0
            ds = hypot(bx, by) or 1.0
            jour = max(0.14, min(1.0, 0.5 + 1.2 * (-(e[0] * bx + e[1] * by) / (r * ds))))
            sn = hypot(bx + e[0], by + e[1]) or 1.0     # direction du Soleil à l'écran
            soleil_ecran = cam.direction_ecran(-(bx + e[0]) / sn, -(by + e[1]) / sn)
            _ombre_portee(surf, u, cam, v, g)
            kl, kw = flexion(v) if flexion is not None else (1.0, 1.0)   # tassement à la pose
            dessiner_pile(surf, v, g, (sx, sy), (dx * z * kl, dy * z * kl),
                          (px * z * kw, py * z * kw), flamme,
                          1.0 - min(1.0, rho / 1.225), jour=jour, soleil=soleil_ecran)
            # plasma de rentrée : la coque chauffe quand l'air est dense et la vitesse forte
            w = v.corps.vitesse_rotation
            chaleur = chaleur_rentree(rho, hypot(e[2] + w * e[1], e[3] - w * e[0]))
            if chaleur > 0.05:
                cvx, cvy = cam.direction_ecran(e[2], e[3])
                nv = hypot(cvx, cvy) or 1.0
                _plasma(surf, sx, sy, -cvx / nv, -cvy / nv, g.longueur * z, chaleur)
            if v is a and v.rcs and (u.commandes.avant or u.commandes.cote) and v.mono() > 0:
                s = 1.0 if MIROIR_X else -1.0
                fx = -(u.commandes.avant * dx + u.commandes.cote * s * px)
                fy = -(u.commandes.avant * dy + u.commandes.cote * s * py)
                for k in (g.haut * 0.6, -(g.longueur - g.haut) * 0.6):
                    bx, by = sx + dx * k * z, sy + dy * k * z
                    pygame.draw.line(surf, BLANC, (bx, by), (bx + fx * (8 + 1.5 * z), by + fy * (8 + 1.5 * z)), 2)
            # couloirs d'approche des ports libres
            if (v is u.cible or v is a) and u.cible is not None and not isinstance(u.cible, Corps):
                e = u.etat(v)
                for ext in v.ports_libres():
                    qx, qy, qdx, qdy = v.point_port(e, ext)
                    cx, cy = u.position_corps(v.corps)
                    p0 = cam.vers_ecran(cx + qx, cy + qy)
                    p1 = cam.vers_ecran(cx + qx + qdx * (40 if v is u.cible else 12),
                                        cy + qy + qdy * (40 if v is u.cible else 12))
                    pointilles(surf, VERT if v is u.cible else JAUNE, p0, p1)
        else:
            icone_vaisseau(surf, cam, v, sx, sy, couleur)
            if v is a:
                pygame.draw.circle(surf, BLANC, (int(sx), int(sy)), 13, 1)
            if v.type() != "debris":
                texte(surf, v.nom, (sx + 12, sy + 6), 12, couleur)
        if v is u.cible:
            pygame.draw.rect(surf, MAGENTA, (int(sx) - 16, int(sy) - 16, 32, 32), 1)


def dessiner_noeud(surf, u, cam, v):
    """Dessine le nœud de manœuvre et ses poignées. Renvoie [(nom, (x, y), (dx, dy)), ...]."""
    n = v.noeud
    tr = mod_manoeuvre.troncon_a(v, n.t)
    if tr is None or tr not in v.troncons:
        return []
    wx, wy = point_trajectoire(u, cam, tr, v.troncons.index(tr), n.t)
    sx, sy = cam.vers_ecran(wx, wy)
    if not (-100 < sx < cam.l + 100 and -100 < sy < cam.h + 100):
        return []
    (px, py), (rx, ry) = mod_manoeuvre.reperes(tr.orbite, n.t)
    ep, er = cam.direction_ecran(px, py), cam.direction_ecran(rx, ry)
    R = cam.rayon_poignee
    poignees = []
    for nom, (dx, dy), coul, tire in (("pro", ep, VERT, n.pro > 0.0),
                                      ("retro", (-ep[0], -ep[1]), VERT, n.pro < 0.0),
                                      ("rad+", er, CYAN, n.rad > 0.0),
                                      ("rad-", (-er[0], -er[1]), CYAN, n.rad < 0.0)):
        hx, hy = sx + dx * R, sy + dy * R
        pygame.draw.line(surf, melange(NOIR, coul, 0.5), (sx + dx * 11, sy + dy * 11), (hx, hy))
        pointe = [(hx + dx * 8, hy + dy * 8),
                  (hx - dx * 4 - dy * 6, hy - dy * 4 + dx * 6),
                  (hx - dx * 4 + dy * 6, hy - dy * 4 - dx * 6)]
        pygame.draw.polygon(surf, coul, pointe, 0 if tire else 1)
        poignees.append((nom, (hx, hy), (dx, dy)))
    # le nœud lui-même, et la direction dans laquelle il faut pointer le vaisseau
    dv = mod_manoeuvre.impulsion(v, n)
    total = hypot(dv[0], dv[1]) if dv else 0.0
    if total > 1e-6:
        ax, ay = cam.direction_ecran(dv[0] / total, dv[1] / total)
        bout = (sx + ax * (R + 26), sy + ay * (R + 26))
        pygame.draw.line(surf, BLEU_PLAN, (sx + ax * 12, sy + ay * 12), bout, 2)
        pygame.draw.polygon(surf, BLEU_PLAN, [(bout[0] + ax * 9, bout[1] + ay * 9),
                                              (bout[0] - ay * 5, bout[1] + ax * 5),
                                              (bout[0] + ay * 5, bout[1] - ax * 5)])
        texte(surf, fmt_vitesse(total), (bout[0] + ax * 14, bout[1] + ay * 14 - 7), 13, BLEU_PLAN,
              ancre="hc" if abs(ax) < 0.7 else ("hg" if ax > 0 else "hd"))
    pygame.draw.circle(surf, NOIR, (int(sx), int(sy)), 10)
    pygame.draw.circle(surf, BLEU_PLAN, (int(sx), int(sy)), 10, 2)
    pygame.draw.circle(surf, BLEU_PLAN, (int(sx), int(sy)), 3)
    poignees.append(("centre", (sx, sy), (0.0, 0.0)))
    return poignees


def _marqueurs_approche(surf, cam, u, approche, couleur):
    """Petits triangles reliant le vaisseau et la cible au moment de leur approche mini."""
    tm, d, pv, pc, parent = approche
    ox, oy = u.position_corps(parent)
    p0 = cam.vers_ecran(ox + pv[0], oy + pv[1])
    p1 = cam.vers_ecran(ox + pc[0], oy + pc[1])
    if hypot(p0[0] - p1[0], p0[1] - p1[1]) <= 6:
        return
    for p in (p0, p1):
        if -50 < p[0] < cam.l + 50 and -50 < p[1] < cam.h + 50:
            pygame.draw.polygon(surf, couleur, [(p[0], p[1] - 6), (p[0] + 5, p[1] + 4),
                                                (p[0] - 5, p[1] + 4)], 1)
    pointilles(surf, couleur, p0, p1, 6)


def _dessiner_effets(surf, u, cam):
    """Explosions : flash, boule de feu, débris projetés et onde de choc."""
    for e in u.effets:
        c = e["corps"]
        bx, by = u.position_corps(c)
        ang = e["lon"] + c.angle_rotation(u.t)
        sx, sy = cam.vers_ecran(bx + e["r"] * cos(ang), by + e["r"] * sin(ang))
        age = e["age"]
        r = max(5.0, e["taille"] * cam.zoom * (0.4 + 1.8 * age))
        if r > 900 or not (-r < sx < cam.l + r and -r < sy < cam.h + r):
            continue
        f = max(0.0, 1.0 - age / 1.6)
        if f > 0.15:                       # débris : éclats qui s'éloignent en pâlissant
            for k in range(12):
                a = ang + k * TAU / 12 + ((k * 2654435761) % 97) / 97.0
                d = r * (1.3 + 1.5 * ((k * 7919) % 7) / 6.0)
                ff = f * (0.55 + 0.45 * ((k * 31) % 10) / 9.0)
                pygame.draw.circle(surf, (int(255 * ff), int(170 * ff), int(70 * ff)),
                                   (int(sx + d * cos(a)), int(sy + d * sin(a))), 2)
        pygame.draw.circle(surf, (int(255 * f), int(120 * f), int(30 * f)), (int(sx), int(sy)), int(r))
        pygame.draw.circle(surf, (int(255 * f), int(220 * f), int(120 * f)), (int(sx), int(sy)), int(r * 0.6))
        if age < 0.5:
            pygame.draw.circle(surf, (255, 255, 235), (int(sx), int(sy)), int(r * 0.3))
        if age < 0.7:                      # onde de choc : cercle qui grandit et s'estompe
            pygame.draw.circle(surf, melange((255, 210, 140), NOIR, age / 0.7),
                               (int(sx), int(sy)), int(r * 1.45), 2)


_voiles_rentree = {}                       # (l, h) -> surface orange, une par taille d'écran


def _halo_rentree(surf, u):
    """Voile incandescent sur tout l'écran quand la coque du vaisseau actif chauffe."""
    a = u.actif
    if a is None or a.detruit or a.mode != "physique":
        return
    alt = u.altitude(a)
    c = a.corps
    rho = c.densite(alt) if alt < c.atm_h else 0.0
    if rho <= 0.0:
        return
    x, y, vx, vy = u.etat(a)              # vitesse air : on enlève la rotation de la planète
    w = c.vitesse_rotation
    chaleur = chaleur_rentree(rho, hypot(vx + w * y, vy - w * x))
    if chaleur < 0.25:                    # le plasma près de la coque suffit en dessous
        return
    l, h = surf.get_size()
    voile = _voiles_rentree.get((l, h))
    if voile is None:                     # une surface orange réutilisée d'une frame à l'autre
        voile = _voiles_rentree[(l, h)] = pygame.Surface((l, h)).convert()
        voile.fill((255, 84, 20))
    voile.set_alpha(int(120 * (chaleur - 0.25) / 0.75))
    surf.blit(voile, (0, 0))


def _dessiner_bouffees(surf, u, cam, bouffees):
    """Gaz froid d'une séparation, étincelles d'un amarrage, poussière d'une pose : des
    cercles qui s'éloignent, grandissent et pâlissent (temps réel, comme la fumée)."""
    for b in bouffees:
        sx, sy = cam.vers_ecran(*position_bouffee(u, b))
        age, duree, taille, coul = b[5], b[6], b[7], b[8]
        k = age / duree
        r = max(1.0, taille * cam.zoom * (0.6 + 1.6 * k))
        if -r < sx < cam.l + r and -r < sy < cam.h + r:
            try:
                gfxdraw.filled_circle(surf, int(sx), int(sy), int(r),
                                      tuple(coul[:3]) + (int(170 * (1.0 - k)),))
            except (OverflowError, pygame.error):
                pass


_teintes = {}                              # (l, h, couleur) -> surface pleine, une par écran


def teinte_plein_ecran(surf, couleur, alpha):
    """Voile d'un choc fort sur tout l'écran : éclair blanc bref, ou teinte orange (sans flashs)."""
    l, h = surf.get_size()
    voile = _teintes.get((l, h, couleur))
    if voile is None:
        voile = _teintes[(l, h, couleur)] = pygame.Surface((l, h)).convert()
        voile.fill(couleur)
    voile.set_alpha(max(0, min(255, int(alpha))))
    surf.blit(voile, (0, 0))


def dessiner_monde(surf, u, cam, dt=1.0 / 60.0, bouffees=None, flexion=None):
    """Dessine toute la scène spatiale (dt : temps écoulé depuis l'image précédente)."""
    _vieillir_fumee(u, dt)
    fond = _fond(surf, u, cam)
    for c in u.corps:
        _dessiner_corps(surf, u, cam, c, fond)
    _pas_de_tir(surf, u, cam)
    _drapeaux_sol(surf, u, cam)
    a = u.actif
    cible = u.cible
    if cible is not None and not isinstance(cible, Corps) and cible.mode == "rails" and cible.troncons:
        _dessiner_trajectoire(surf, u, cam, cible.troncons[:1], [(150, 70, 130)], marqueurs=False)
    cam.echantillons, cam.poignees = [], []
    # dans l'air, moteur allumé : la prédiction part quasi à l'horizontale (la vitesse du
    # sol domine la montée) et barre l'écran d'une ligne qui n'apprend rien : on la cache
    montee_dans_air = a is not None and a.gaz > 0.0 and u.altitude(a) < a.corps.atm_h
    if a is not None and a.mode != "pose" and a.troncons and a.orbite is not None \
            and not montee_dans_air:
        # départ ancré sur la vraie position : entre deux rafraîchissements de la
        # prédiction, l'orbite stockée prend du retard (vaisseau qui pousse) et la
        # ligne se mettait à trembler au décollage
        ex, ey, _, _ = u.etat(a)
        _dessiner_trajectoire(surf, u, cam, a.troncons, COULEURS_TRAJECTOIRE,
                              echantillons=cam.echantillons, depart=cam.vers_ecran(ex, ey))
    if a is not None and a.plan:                     # trajectoire prévue après la manœuvre
        _dessiner_trajectoire(surf, u, cam, a.plan, COULEURS_PLAN)
    if u.approche is not None and a is not None:
        _marqueurs_approche(surf, cam, u, u.approche, MAGENTA)
    if u.approche_plan is not None and a is not None:
        _marqueurs_approche(surf, cam, u, u.approche_plan, BLEU_PLAN)
    if a is not None and a.noeud is not None and a.troncons:
        cam.poignees = dessiner_noeud(surf, u, cam, a)
    _dessiner_fumee(surf, u, cam)
    if bouffees:
        _dessiner_bouffees(surf, u, cam, bouffees)
    _dessiner_vaisseaux(surf, u, cam, dt, flexion)
    _dessiner_effets(surf, u, cam)
    _halo_rentree(surf, u)


def objet_sous_souris(u, cam, pos, tolerance=14.0):
    """Vaisseau ou corps sous le pointeur (ou None). Les vrais vaisseaux passent avant les débris.
    `tolerance` (px) : rayon minimal de la zone cliquable (plus grand pour un doigt)."""
    meilleur, dmin = None, 1e18
    for v in u.vaisseaux:
        sx, sy = cam.vers_ecran(*u.position_absolue(v))
        d = hypot(sx - pos[0], sy - pos[1])
        if d < max(tolerance, v.geometrie().longueur * cam.zoom * 0.5):
            d += 1000.0 if v.type() == "debris" else 0.0
            if d < dmin:
                meilleur, dmin = v, d
    if meilleur is not None:
        return meilleur
    for c in u.corps:
        sx, sy = cam.vers_ecran(*u.position_corps(c))
        if hypot(sx - pos[0], sy - pos[1]) < max(tolerance - 2.0, c.R * cam.zoom) and c.R < dmin:
            meilleur, dmin = c, c.R       # à l'intérieur de plusieurs disques : le plus petit corps
    return meilleur
