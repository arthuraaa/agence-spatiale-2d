# -*- coding: utf-8 -*-
"""Récupération des étages : « tout récupérer » depuis le hangar rembourse tous
les vaisseaux posés sur la Terre (contrôlables ou non), jalon et mission.

    python tests/test_recuperation.py
"""
import os
import sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.constantes import FONDS_DEPART, LONGITUDE_PAS_DE_TIR, TAUX_RECUPERATION
from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import jalons, missions, reglages


def pose(u, nom, cles, corps, longitude=1.0):
    """Un vaisseau posé sur `corps`, comme un étage qui vient de retomber."""
    v = construire(nom, list(cles), corps)
    v.longitude = longitude
    u.vaisseaux.append(v)
    return v


def test_tout_recuperer():
    """Tout récupérer ramène les vaisseaux posés sur Terre et pas les autres."""
    u = Univers(bac_a_sable=False)
    e1 = pose(u, "Étage A", ["reservoir_m", "mistral"], u.par_nom["Terre"], 2.0)
    e2 = pose(u, "Étage B", ["capsule"], u.par_nom["Terre"], -1.5)
    base = pose(u, "Avant-poste", ["capsule"], u.par_nom["Lune"])
    base.base = True
    attendu = sum(int(v.prix() * TAUX_RECUPERATION) for v in (e1, e2))
    avant_stats = reglages.STATS.get("recuperations", 0)
    n, total = u.tout_recuperer()
    assert n == 2 and total == attendu, (n, total, attendu)
    assert u.fonds == FONDS_DEPART + attendu
    assert base in u.vaisseaux, "la base posée hors Terre doit rester"
    assert reglages.STATS.get("recuperations", 0) == avant_stats + 2
    assert not any(s.mode == "pose" and s.corps is u.par_nom["Terre"] for s in u.vaisseaux)
    print("OK    tout récupérer")


def test_pas_de_tir_silencieux():
    """Le nettoyage automatique du pas de tir (au lancer) ne compte pas comme une récupération."""
    u = Univers(bac_a_sable=False)
    pose(u, "Rebut", ["reservoir_m", "mistral"], u.par_nom["Terre"], LONGITUDE_PAS_DE_TIR + 1e-5)
    avant = reglages.STATS.get("recuperations", 0)
    u.lancer("Essai", ["capsule"])
    assert reglages.STATS.get("recuperations", 0) == avant, "nettoyage silencieux : pas de stat"
    print("OK    pas de tir silencieux")


def test_bac_a_sable():
    """En bac à sable, tout récupérer fait le ménage sans toucher aux fonds."""
    u = Univers(bac_a_sable=True)
    pose(u, "Rebut", ["capsule"], u.par_nom["Terre"], 3.0)
    n, total = u.tout_recuperer()
    assert n == 1 and total == 0 and u.fonds == FONDS_DEPART
    assert not u.vaisseaux or not any(s.mode == "pose" for s in u.vaisseaux)
    print("OK    bac à sable")


def test_jalon_mission():
    """Un jalon dès la première récupération ; mission « Réutilisateur » à trois."""
    if "recuperation" in reglages.JALONS_FAITS:
        reglages.JALONS_FAITS.remove("recuperation")
    u = Univers(bac_a_sable=False)
    pose(u, "A", ["capsule"], u.par_nom["Terre"], 1.0)
    u.tout_recuperer()
    jalons.verifier(u)
    assert "recuperation" in reglages.JALONS_FAITS
    m = next(m for m in missions.MISSIONS if m.ident == "reutilisateur")
    assert m.prime > 0
    avant = u.fonds
    for _ in range(3):
        pose(u, "R", ["capsule"], u.par_nom["Terre"], 1.0)
        u.tout_recuperer()
    missions.verifier(u)
    assert "reutilisateur" in u.missions_faites
    assert u.fonds >= avant + m.prime
    print("OK    jalon et mission")


test_tout_recuperer()
test_pas_de_tir_silencieux()
test_bac_a_sable()
test_jalon_mission()
print("test_recuperation : tout est bon")
