# -*- coding: utf-8 -*-
"""Bases permanentes : déclaration d'un vaisseau posé comme base, relais au sol,
jalon « première base » et mission « Trois foyers », survie du drapeau en sauvegarde.

    python tests/test_bases.py
"""
import os
import sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import bases, missions, jalons, reglages, relais, sauvegarde


def pose(u, nom, pieces_du_plan, corps):
    """Un vaisseau posé sur `corps` (comme une capsule qui vient d'atterrir)."""
    v = construire(nom, list(pieces_du_plan), corps)
    v.longitude = 1.0
    u.vaisseaux.append(v)
    return v


def test_declarer():
    """Un vaisseau posé hors de la Terre devient une base ; les autres cas refusent."""
    u = Univers(bac_a_sable=True)
    v = pose(u, "Avant-poste", ["capsule"], u.par_nom["Mars"])
    avant = reglages.STATS.get("bases", 0)
    assert bases.declarer(u, v), "posé sur Mars : doit devenir une base"
    assert v.base
    assert any("est devenue une base" in m[0] for m in u.messages)
    assert reglages.STATS.get("bases", 0) == avant + 1
    assert not bases.declarer(u, v), "déjà une base : refus"
    # posé sur la Terre : le pas de tir n'est pas une base
    v2 = pose(u, "Terrien", ["capsule"], u.par_nom["Terre"])
    assert not bases.declarer(u, v2)
    # en orbite (rails) : pas une base
    v3 = construire("Rails", ["capsule"], u.par_nom["Mars"])
    v3.mode = "rails"
    u.vaisseaux.append(v3)
    assert not bases.declarer(u, v3)
    # ni pendant un tutoriel
    u2 = Univers(bac_a_sable=True)
    u2.tutoriel = "x"
    v4 = pose(u2, "Tuto", ["capsule"], u2.par_nom["Lune"])
    assert not bases.declarer(u2, v4)
    print("OK    devenir base")


def test_base_relais():
    """Une base porteuse d'antenne, posée hors de la Terre, relaie les sondes."""
    u = Univers(bac_a_sable=True)
    sonde = construire("Sonde", ["sonde"], u.par_nom["Jupiter"])
    sonde.longitude = 1.0
    u.vaisseaux.append(sonde)
    # une sonde nue posée près de Jupiter : personne ne l'entend
    assert relais.etat(u, sonde) == "aucun"
    # un vaisseau posé mais non déclaré : pas un relais
    b = pose(u, "Avant-poste", ["sonde", "antenne"], u.par_nom["Europe"])
    assert relais.etat(u, sonde) == "aucun"
    # la base déclarée fait passer le signal
    assert bases.declarer(u, b)
    assert relais.etat(u, sonde) == "relais"
    print("OK    base relais")


def test_sauvegarde():
    """Le drapeau « base » survit à la sauvegarde ; une vieille sauvegarde vaut False."""
    u = Univers(bac_a_sable=True)
    v = pose(u, "Avant-poste", ["capsule"], u.par_nom["Mars"])
    assert sauvegarde.vaisseau_vers_dict(u, v)["base"] is False
    bases.declarer(u, v)
    d = sauvegarde.vaisseau_vers_dict(u, v)
    assert d["base"] is True
    # rechargement dans un univers neuf : la base reste une base
    u2 = sauvegarde.dict_vers_univers(sauvegarde.univers_vers_dict(u))
    w = next(x for x in u2.vaisseaux if x.nom == "Avant-poste")
    assert w.base
    print("OK    sauvegarde")


def test_jalon_mission():
    """Jalon dès la première base hors Terre ; mission « Trois foyers » : 3 corps différents."""
    if "premiere_base" in reglages.JALONS_FAITS:
        reglages.JALONS_FAITS.remove("premiere_base")
    u = Univers(bac_a_sable=True)
    bases.declarer(u, pose(u, "Avant-poste", ["capsule"], u.par_nom["Mars"]))
    jalons.verifier(u)
    assert "premiere_base" in reglages.JALONS_FAITS
    m = next(m for m in missions.MISSIONS if m.ident == "colonies")
    assert m.prime == 120_000
    assert not missions._trois_foyers(u, None), "une seule base : pas encore trois foyers"
    for nom, corps in (("Poste-2", "Lune"), ("Poste-3", "Titan")):
        bases.declarer(u, pose(u, nom, ["capsule"], u.par_nom[corps]))
    assert missions._trois_foyers(u, None), "Mars, Lune, Titan : trois foyers"
    # deux bases sur le même corps ne comptent qu'une fois
    bases.declarer(u, pose(u, "Doublon", ["capsule"], u.par_nom["Mars"]))
    assert missions._trois_foyers(u, None)
    print("OK    jalon et mission")


test_declarer()
test_base_relais()
test_sauvegarde()
test_jalon_mission()
print("test_bases : tout est bon")
