# -*- coding: utf-8 -*-
"""Énergie solaire : batterie, panneaux, nuit, foreuse et relais qui consomment, pièce
Batterie, partage de l'énergie à l'amarrage et à la séparation, mission de forage de nuit.

    python tests/test_energie.py
"""
import os
import sys
from math import sqrt, cos, sin, pi
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("AGENCE_LANGUE", "fr")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.constantes import (ENERGIE_CAPACITE, ENERGIE_FORAGE, ENERGIE_FLUX_MIN, ENERGIE_PANNEAU,
                            ENERGIE_RELAIS, ENERGIE_SECTEUR)
from jeu.pieces import CATALOGUE
from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import bases, energie, missions, relais, sauvegarde

DT = 1.0 / 30.0
MINE = ["capsule", "reservoir_m", "foreuse"]


def sur_rails(u, v, corps, angle):
    """Met v (déjà dans la partie) sur une orbite circulaire à 200 km de `corps`."""
    r = corps.R + 200_000.0
    vit = sqrt(corps.mu / r)
    u._mettre_sur_rails(v, (r * cos(angle), r * sin(angle), -vit * sin(angle), vit * cos(angle)))


def pose(u, nom, cles, corps_nom, longitude=1.0):
    """Un vaisseau posé sur `corps_nom`, réservoirs vidés."""
    v = construire(nom, list(cles), u.par_nom[corps_nom])
    v.longitude = longitude
    u.vaisseaux.append(v)
    for p in v.pieces:
        p.carburant, p.mono = 0.0, 0.0
    return v


def longitude(u, corps, nuit):
    """Une longitude de `corps` où un vaisseau posé est dans l'ombre (nuit) ou en plein Soleil."""
    for k in range(96):
        sonde = construire("Sonde", ["sonde"], corps)
        sonde.longitude = k * 2 * pi / 96
        e = energie.ensoleillement(u, sonde)
        if (e == 0.0) if nuit else (e > 0.99):
            return sonde.longitude
    raise AssertionError("aucune longitude de %s trouvée pour %s" % ("nuit" if nuit else "jour", corps.nom))


def angle_au_soleil(u, v, corps, plein=True):
    """Une position de l'orbite circulaire de `v` hors de l'ombre de `corps` (et au flux
    maximal si `plen` : près du Soleil, le flux ne dépend alors que de l'ombre)."""
    for k in range(96):
        sur_rails(u, v, corps, k * 2 * pi / 96)
        e = energie.ensoleillement(u, v)
        if e > 0.0 and (not plein or e >= 0.99):
            return k * 2 * pi / 96
    raise AssertionError("aucune position au soleil autour de %s" % corps.nom)


def proche(a, b, tolerance=1e-6):
    return abs(a - b) <= tolerance


def test_ensoleillement():
    """Jour et nuit sur la Lune ; le flux décroît avec la distance, sans tomber sous le plancher."""
    u = Univers(bac_a_sable=True)
    lune = u.par_nom["Lune"]
    v = construire("Sonde", ["sonde"], lune)
    v.longitude = longitude(u, lune, nuit=False)
    assert 0.99 <= energie.ensoleillement(u, v) <= 1.0, energie.ensoleillement(u, v)
    v.longitude = longitude(u, lune, nuit=True)
    v.cache_etat = (None, None)                  # on a déplacé le vaisseau : sa position est à recalculer
    assert energie.ensoleillement(u, v) == 0.0
    loin = construire("Lointaine", ["sonde"], u.par_nom["Pluton"])
    u.vaisseaux.append(loin)
    angle_au_soleil(u, loin, u.par_nom["Pluton"], plein=False)
    assert energie.ensoleillement(u, loin) == ENERGIE_FLUX_MIN, energie.ensoleillement(u, loin)
    print("OK    ensoleillement")


def test_panneaux_et_relais():
    """Les panneaux rechargent le jour ; un relais à antenne se vide sans eux ; à plat, il ne
    relaie plus ; posé sur la Terre, tout se recharge sur secteur ; en tutoriel, rien ne se vide."""
    u = Univers(bac_a_sable=True)
    s = construire("Panneaux", ["sonde", "panneaux"], u.terre)
    u.vaisseaux.append(s)
    angle_au_soleil(u, s, u.terre)
    s.energie = 100.0
    e = energie.ensoleillement(u, s)
    assert e >= 0.99
    energie.avancer(u, s, 10.0)
    assert proche(s.energie, 100.0 + ENERGIE_PANNEAU * e * 10.0), s.energie
    # sans panneaux, un vaisseau non habité porteur d'antenne écoute la radio en continu
    b = pose(u, "Avant-poste", ["sonde", "antenne"], "Europe")
    assert bases.declarer(u, b)
    sonde = pose(u, "Sonde", ["sonde"], "Jupiter")
    assert relais.etat(u, sonde) == "relais"
    plein = b.energie
    assert plein == energie.capacite(b) == ENERGIE_CAPACITE
    energie.avancer(u, b, 10.0)
    assert proche(b.energie, plein - ENERGIE_RELAIS["antenne"] * 10.0), b.energie
    b.energie = 0.0
    assert relais.etat(u, sonde) == "aucun", "un relais à plat ne relaie plus"
    b.energie = 5.0
    assert relais.etat(u, sonde) == "relais"
    # posé sur la Terre : le réseau du pas de tir recharge
    p = pose(u, "AuPas", ["sonde", "antenne"], "Terre")
    p.energie = 0.0
    energie.avancer(u, p, 10.0)
    assert proche(p.energie, ENERGIE_SECTEUR * 10.0 - ENERGIE_RELAIS["antenne"] * 10.0), p.energie
    # pendant un tutoriel ou un scénario, la radio n'écoute rien
    u.tutoriel = "x"
    b.energie = 10.0
    energie.avancer(u, b, 10.0)
    assert b.energie == 10.0
    print("OK    panneaux et relais")


def test_foreuse():
    """La foreuse consomme ; batterie à plat, elle s'arrête (message) ; des panneaux au soleil
    la font tourner en continu, une batterie prolonge la nuit."""
    u = Univers(bac_a_sable=True)
    lune = u.par_nom["Lune"]
    jour = longitude(u, lune, nuit=False)
    v = pose(u, "Mine", MINE, "Lune", jour)
    assert v.energie == ENERGIE_CAPACITE, "un vaisseau neuf est plein"
    v.energie = 0.5 * ENERGIE_FORAGE * DT         # de quoi fore un cran, puis plus rien
    u.avancer(DT)
    assert sum(p.carburant for p in v.pieces) > 0.0, "encore du courant : la foreuse mord"
    energie.avancer(u, v, DT)                      # la batterie se vide (le jeu le fait par pas)
    assert v.energie == 0.0 and v.energie_plate
    assert not energie.foreuse_alimentee(u, v), "plus de courant : la foreuse s'arrête"
    assert any("batterie" in m[0].lower() for m in u.messages), u.messages
    extrait = sum(p.carburant for p in v.pieces)
    for _ in range(5):
        u.avancer(DT)
    assert sum(p.carburant for p in v.pieces) == extrait, "batterie à plat : la foreuse s'arrête"
    # deux panneaux en plein Soleil : ça fore sans finir, et la batterie remonte
    w = pose(u, "Solaire", MINE + ["panneaux", "panneaux"], "Lune", jour)
    w.energie = 1.0
    u.actif = w
    for _ in range(1800):                          # une minute de jeu
        u.avancer(DT)
    assert sum(p.carburant for p in w.pieces) > 100.0, "deux panneaux au soleil : ça fore"
    assert w.energie > 1.0, w.energie
    # la nuit, sans soleil : la batterie intégrée tient vingt minutes de forage
    n = pose(u, "Nuit", MINE + ["panneaux"], "Lune", longitude(u, lune, nuit=True))
    assert proche(n.energie, ENERGIE_CAPACITE)
    for _ in range(1500):                          # 50 s de jeu
        u.avancer(DT)
    assert sum(p.carburant for p in n.pieces) > 0.0 and n.energie < ENERGIE_CAPACITE
    print("OK    foreuse")


def test_piece_batterie():
    """La pièce Batterie ajoute de la capacité ; un vaisseau neuf est plein ; pas de débordement."""
    u = Univers(bac_a_sable=True)
    m = CATALOGUE["batterie"]
    assert m.categorie == "Station" and m.batterie > 0 and m.prix > 0 and m.debloque_par
    v = pose(u, "Réserve", ["sonde", "batterie", "batterie"], "Mars")
    assert energie.capacite(v) == ENERGIE_CAPACITE + 2 * m.batterie
    assert v.energie == energie.capacite(v), "un vaisseau neuf est plein"
    s = construire("Sonde", ["sonde", "panneaux"], u.par_nom["Mars"])
    u.vaisseaux.append(s)
    mars = u.par_nom["Mars"]
    angle_au_soleil(u, s, mars, plein=False)      # à la distance de Mars, le flux vaut 43 %
    assert 0.4 < energie.ensoleillement(u, s) < 0.5
    s.energie = energie.capacite(s)
    energie.avancer(u, s, 100.0)
    assert s.energie == energie.capacite(s), "pas de débordement"
    # la triche « faire le plein » recharge aussi la batterie
    from jeu import triche
    s.energie = 0.0
    triche.faire_le_plein(s)
    assert s.energie == energie.capacite(s)
    print("OK    pièce batterie")


def test_amarrage_et_separation():
    """À l'amarrage les énergies s'additionnent ; à la séparation elles se partagent au prorata
    des capacités : aucune énergie n'apparaît ni ne disparaît."""
    u = Univers(bac_a_sable=True)
    a = construire("Relève", ["port", "capsule", "reservoir_s", "moustique"], u.terre)
    b = construire("Astro", ["port", "module", "panneaux", "batterie", "module", "port"], u.terre)
    u.vaisseaux += [a, b]
    sur_rails(u, a, u.terre, 0.0)
    sur_rails(u, b, u.terre, 0.5)
    a.energie, b.energie = 100.0, 250.0
    total = a.energie + b.energie
    u.actif = a
    u._amarrer(a, b, "haut", "haut", u.etat(a), u.etat(b))
    assert a.energie == total, a.energie
    u.desamarrer()

    def morceaux(univers):
        return [v for v in univers.vaisseaux
                if any(p.proprietaire in ("Relève", "Astro") for p in v.pieces)]

    morc = morceaux(u)
    assert len(morc) == 2
    assert proche(sum(v.energie for v in morc), total), [v.energie for v in morc]
    assert all(v.energie > 0 for v in morc)
    grosse = max(morc, key=energie.capacite)
    assert grosse.energie > total / 2.0, "le morceau qui a le plus de capacité en garde plus"
    print("OK    amarrage et séparation")


def test_sauvegarde():
    """Le niveau de batterie survit ; une vieille sauvegarde (sans « energie ») est pleine."""
    u = Univers(bac_a_sable=True)
    v = pose(u, "Avant-poste", ["sonde", "antenne"], "Europe")
    v.energie = 123.0
    assert sauvegarde.vaisseau_vers_dict(u, v)["energie"] == 123.0
    w = next(x for x in sauvegarde.dict_vers_univers(sauvegarde.univers_vers_dict(u)).vaisseaux
             if x.nom == "Avant-poste")
    assert w.energie == 123.0
    d = sauvegarde.univers_vers_dict(u)
    for x in d["vaisseaux"]:
        x.pop("energie", None)                    # format d'avant la v1.22.0
    w3 = next(x for x in sauvegarde.dict_vers_univers(d).vaisseaux if x.nom == "Avant-poste")
    assert w3.energie == energie.capacite(w3)
    print("OK    sauvegarde")


def test_mission_nuit():
    """Forer dans l'ombre de son corps pose le drapeau « nuit:<corps> » (mission « Minuit au
    fond du cratère ») ; en plein Soleil, pas de drapeau."""
    u = Univers(bac_a_sable=True)
    lune = u.par_nom["Lune"]
    v = pose(u, "Nuit", MINE + ["batterie"], "Lune", longitude(u, lune, nuit=True))
    u.avancer(DT)
    assert sum(p.carburant for p in v.pieces) > 0.0 and "nuit:Lune" in v.drapeaux, v.drapeaux
    w = pose(u, "Jour", MINE, "Lune", longitude(u, lune, nuit=False))
    u.actif = w
    u.avancer(DT)
    assert "nuit:Lune" not in w.drapeaux and "extraction:Lune" in w.drapeaux
    m = next(m for m in missions.MISSIONS if m.ident == "forage_nuit")
    assert m.prime > 0 and m.test(u, v)
    print("OK    mission forage de nuit")


test_ensoleillement()
test_panneaux_et_relais()
test_foreuse()
test_piece_batterie()
test_amarrage_et_separation()
test_sauvegarde()
test_mission_nuit()
print("test_energie : tout est bon")
