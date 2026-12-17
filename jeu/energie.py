# -*- coding: utf-8 -*-
"""
Énergie solaire.

Chaque vaisseau porte une batterie (Vaisseau.energie, en unités), d'une capacité de
ENERGIE_CAPACITE augmentée par les pièces « batterie ». Les panneaux solaires la chargent au
prorata de l'ensoleillement : il décroît avec la distance au Soleil (avec un plancher, pour
que les missions lointaines restent jouables) et s'annule dans l'ombre du corps autour duquel
se trouve le vaisseau — la nuit, donc, et les éclipses en orbite. Posé sur la Terre, le
vaisseau est raccordé au réseau du pas de tir.

Deux choses consomment : la foreuse qui fore, et la radio d'un vaisseau non habité porteur
d'une antenne ou d'une parabole (le cœur d'un relais, voir relais.py). Batterie à plat, la
foreuse s'arrête et le vaisseau ne relaie plus. Pendant les tutoriels et les scénarios, rien
ne se consomme.

Seul le niveau de charge est gardé en sauvegarde ; tout le reste est recalculé.
"""
from math import hypot
from .constantes import (ENERGIE_CAPACITE, ENERGIE_FLUX_MIN, ENERGIE_FORAGE, ENERGIE_PANNEAU,
                         ENERGIE_RELAIS, ENERGIE_SECTEUR, ORANGE)
from .interface import fmt_nombre
from .textes import t


def capacite(v):
    """Capacité d'énergie du vaisseau (u) : la batterie intégrée et ses pièces « batterie »."""
    return ENERGIE_CAPACITE + sum(p.m.batterie for p in v._pieces_toutes())


def ensoleillement(u, v):
    """De 0 (dans l'ombre de son corps) à 1 (plein Soleil à la distance de la Terre) : ce
    que reçoit un panneau du vaisseau."""
    x, y = u.position_absolue(v)
    sx, sy = u.position_absolue(u.soleil)
    d = hypot(x - sx, y - sy)
    flux = ENERGIE_FLUX_MIN if d <= 0.0 else \
        max(ENERGIE_FLUX_MIN, min(1.0, (u.par_nom["Terre"].a / d) ** 2))
    c = v.corps
    if c is None or c.etoile:
        return flux
    cx, cy = u.position_corps(c)
    ux, uy = cx - sx, cy - sy                  # du Soleil vers le corps
    axe = hypot(ux, uy)
    if axe <= 0.0:
        return flux
    le_long = ((x - cx) * ux + (y - cy) * uy) / axe     # au-delà du corps : côté nuit
    le_cote = abs((x - cx) * uy - (y - cy) * ux) / axe  # écart à l'axe Soleil-corps
    if le_long > 0.0 and le_cote < c.R:
        return 0.0                              # dans le cylindre d'ombre du corps
    return flux


def bilan(u, v):
    """(production, consommation) du vaisseau, en u/s."""
    pieces = list(v._pieces_toutes())
    n_panneaux = sum(1 for p in pieces if p.m.forme == "panneaux")
    prod = n_panneaux * ENERGIE_PANNEAU * ensoleillement(u, v) if n_panneaux else 0.0
    if v.mode == "pose" and v.corps is not None and v.corps.nom == "Terre":
        prod += ENERGIE_SECTEUR                 # au pas de tir : raccordé au réseau
    conso = 0.0
    if u.tutoriel is None:
        if v.foreuse()[0] > 0.0:                # la foreuse mord le sol
            conso += ENERGIE_FORAGE
        if v.places() == 0:                     # sonde ou rover : la radio écoute en continu
            conso += max([ENERGIE_RELAIS.get(p.m.forme, 0.0) for p in pieces] or [0.0])
    return prod, conso


PAS = 5.0                           # la batterie évolue par pas de 5 s de jeu (Univers.avancer)
FORMES_ENERGIE = frozenset(("panneaux", "foreuse")) | frozenset(ENERGIE_RELAIS)


def concerne(v):
    """True si v a une pièce qui produit ou consomme de l'énergie (le cas le plus fréquent est
    « non » : on y répond en un parcours des pièces, sans rien calculer d'autre)."""
    a_voir = list(v.pieces)
    while a_voir:
        p = a_voir.pop()
        if p.m.forme in FORMES_ENERGIE:
            return True
        a_voir.extend(p.laterales)
    return False


def avancer(u, v, dt):
    """Fait évoluer la batterie de v pendant dt secondes de jeu ; avertit une fois à plat."""
    if not concerne(v):
        return
    prod, conso = bilan(u, v)
    if prod <= 0.0 and conso <= 0.0:
        return
    v.energie = max(0.0, min(capacite(v), v.energie + (prod - conso) * dt))
    if v.energie > 0.0:
        v.energie_plate = False
    elif not v.energie_plate:
        v.energie_plate = True
        u.dire(t("batterie_a_plat", nom=v.nom), ORANGE, 6)


def foreuse_alimentee(u, v):
    """True si la foreuse de v peut mordre : de la réserve, ou assez de production."""
    if v.energie > 0.0:
        return True
    prod, conso = bilan(u, v)
    return prod > 0.0 and prod >= conso


def fusionner(recepteur, annexe):
    """À l'amarrage : la charge de l'annexe rejoint celle du récepteur, dans la limite de sa
    capacité (appelée une fois les pièces réunies)."""
    recepteur.energie = min(capacite(recepteur), recepteur.energie + annexe.energie)


def partager(v, nouveau, charge):
    """À la séparation : la charge d'avant se répartit entre les deux vaisseaux au prorata
    de leurs capacités (une fois leurs pièces réparties), si bien qu'aucune énergie
    n'apparaît ni ne disparaît."""
    totale = capacite(nouveau) + capacite(v)
    part = charge * capacite(nouveau) / totale if totale > 0.0 else 0.0
    nouveau.energie = part
    v.energie = charge - part


def surveille(v):
    """True si le vaisseau a une énergie à surveiller au tableau de bord : panneaux, batteries,
    foreuse, ou radio de sonde. Un vaisseau ordinaire n'encombre pas son tableau de bord."""
    pieces = list(v._pieces_toutes())
    return (any(p.m.forme in ("panneaux", "foreuse") or p.m.batterie > 0.0 for p in pieces)
            or (v.places() == 0 and any(p.m.forme in ENERGIE_RELAIS for p in pieces)))


def pourcentage(v):
    return "%d %%" % round(100.0 * v.energie / capacite(v))


def ligne_foreuse(v, court=False):
    """La rangée « Foreuse » du tableau de bord, (libellé, valeur), quand la foreuse mord le
    sol — ou en resterait faute de courant ; None sinon. `court` : pour un panneau étroit."""
    if v.foreuse()[0] <= 0.0:
        return None
    if v.energie <= 0.0:
        return (t("Foreuse"), t("à l'arrêt") if court else t("à l'arrêt, batterie à plat"))
    debit = "+%s kg/s" % fmt_nombre(v.foreuse()[0], 1)
    if court:
        return (t("Foreuse"), debit)
    return (t("Foreuse"), "%s · %s" % (debit, t("Énergie {p}", p=pourcentage(v))))
