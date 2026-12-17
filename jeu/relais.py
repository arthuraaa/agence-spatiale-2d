# -*- coding: utf-8 -*-
"""
Relais de communication : les sondes (vaisseaux sans capsule) ont besoin d'une liaison
radio vers la Terre pour être pilotées à distance. La radio intégrée aux sondes/rovers
couvre la Terre, la Lune, Vénus et Mars ; au-delà, il faut une antenne montée, un
relais en orbite (tout vaisseau porteur d'antenne en orbite stable) ou une base
porteuse d'antenne, déclarée « Fondre en base » (voir bases.py).

Tout est recalculé à la demande : rien à sauvegarder. La liaison d'un vaisseau est
"direct" (à portée de la Terre), "relais" (via un satellite porteur d'antenne en orbite)
ou "aucun" (perte de signal : le pilote automatique refuse ou s'arrête). Les vaisseaux
habités, comme les tutoriels et scénarios, sont toujours joignables.
"""
from math import hypot
from .textes import t

# Portée radio (m) par forme de pièce ; la portée du vaisseau est la plus forte montée.
PORTEES = {"sonde": 6e9, "rover": 6e9, "antenne": 2e10, "parabole": 6.5e10}


def portee(v):
    """Portée radio du vaisseau (0 s'il ne porte aucune pièce émettrice)."""
    return max([PORTEES.get(p.m.forme, 0.0) for p in v.pieces] or [0.0])


def etat(u, v):
    """'direct', 'relais' ou 'aucun' : la liaison du vaisseau vers la Terre."""
    if u.tutoriel or v.places() > 0:          # tutoriels/scénarios et habités : radio de secours
        return "direct"
    if v.corps is None:
        return "aucun"
    if v.mode == "pose" and v.corps.nom == "Terre":   # au pas de tir, le centre de contrôle entend tout
        return "direct"
    p = portee(v)
    x, y = u.position_absolue(v)
    xt, yt = u.position_absolue(u.par_nom["Terre"])
    if hypot(x - xt, y - yt) <= p:
        return "direct"
    for r in u.vaisseaux:                     # sinon, un relais porteur d'antenne ?
        if r is v or r.detruit or portee(r) <= p or r.energie <= 0.0:
            continue                          # portée inutile, ou batterie à plat (voir energie.py)
        au_sol = r.mode == "pose" and r.base and r.corps is not None \
            and r.corps.nom != "Terre"        # une base déclarée relaie depuis le sol
        if not (au_sol or (r.mode == "rails" and r.orbite.elliptique
                           and r.orbite.ra < r.corps.soi)):
            continue                          # en orbite stable ou base déclarée uniquement
        rx, ry = u.position_absolue(r)
        if hypot(x - rx, y - ry) <= min(p, portee(r)) \
                and hypot(rx - xt, ry - yt) <= portee(r):
            return "relais"
    return "aucun"


def perdu(u, v):
    """True si la liaison est morte : le pilote automatique refuse ou s'arrête."""
    return etat(u, v) == "aucun"


def suffixe(u, v):
    """Suite de la ligne de situation : ' · Relais' ou ' · Signal perdu' ('' si direct)."""
    if v.places() > 0 or u.tutoriel:
        return ""
    e = etat(u, v)
    if e == "relais":
        return " · " + t("Relais")
    if e == "aucun":
        return " · " + t("Signal perdu")
    return ""


def est_relais(s):
    """Satellite porteur d'antenne en orbite stable : un relais de communication."""
    if s.detruit or s.mode != "rails" or s.orbite is None:
        return False
    o = s.orbite
    return o.elliptique and o.ra < s.corps.soi and portee(s) > PORTEES["sonde"]
