# -*- coding: utf-8 -*-
"""Rover : conduite au sol (accélération, plafond, friction, marche arrière, relief),
livraison par séparation d'étage posé, triche « Poser un rover », sauvegarde,
mission « Traverse lunaire » et jalon « Première conduite ».

    python tests/test_roulage.py
"""
import os
import sys
from math import hypot
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import missions, reglages, triche
from jeu.sauvegarde import univers_vers_dict, dict_vers_univers
from jeu.constantes import ROULER_VMAX

DT = 1.0 / 30.0


def pose_rover(u, plan, corps_nom, longitude=0.7):
    """Un vaisseau posé sur `corps_nom`, piloté (comme pose_foreur de test_forage)."""
    v = construire("Rovertest", plan, u.par_nom[corps_nom])
    v.mode = "pose"
    v.longitude = longitude
    u.vaisseaux.append(v)
    u.actif = v
    return v


def test_conduite():
    """Le rover posé roule : accélération, plafond de vitesse, friction, marche arrière."""
    u = Univers(bac_a_sable=True)
    v = pose_rover(u, ["rover"], "Lune")
    assert v.roues(), "le rover doit avoir des roues"
    assert v.mode == "pose"
    lon0 = v.longitude
    u.commandes.roulage = 1                       # l'ordre du joueur (vol.py le remet chaque image)
    for _ in range(90):                           # 3 s : le plafond de vitesse est atteint
        u.avancer(DT)
    assert v.vitesse_sol > 1.0, v.vitesse_sol
    assert v.longitude > lon0, "le rover doit avancer vers l'est"
    for _ in range(600):
        u.avancer(DT)
    assert v.vitesse_sol <= ROULER_VMAX + 1e-9, v.vitesse_sol
    u.commandes.roulage = 0                       # on relâche : le frein de roulement l'arrête
    for _ in range(300):
        u.avancer(DT)
    assert abs(v.vitesse_sol) < 0.05, v.vitesse_sol
    u.commandes.roulage = -1                      # marche arrière
    for _ in range(120):
        u.avancer(DT)
    assert v.vitesse_sol < -1.0, v.vitesse_sol


def test_suit_le_relief():
    """Le rover reste au sol : sa position suit toujours le relief, jamais sous la surface."""
    u = Univers(bac_a_sable=True)
    v = pose_rover(u, ["rover"], "Lune")
    bas = v.geometrie().bas
    u.commandes.roulage = 1
    for _ in range(900):                          # environ un kilomètre de conduite
        u.avancer(DT)
        x, y, _, _ = u.etat_pose(v)
        sol = v.corps.R + v.corps.relief(v.longitude) + bas
        assert abs(hypot(x, y) - sol) < 1e-6, "le rover a quitté le sol"


def test_livraison():
    """La fusée livreuse posée découple le rover : il se retrouve posé à côté, pilotable."""
    u = Univers(bac_a_sable=True)
    v = pose_rover(u, ["capsule", "decoupleur", "rover"], "Lune")
    u.separer_etage()
    rover = next(s for s in u.vaisseaux if s.roues())
    assert rover.mode == "pose" and rover is not v, "le rover doit être détaché"
    assert rover.controlable(), "le rover doit avoir un poste de pilotage"
    assert rover.longitude != v.longitude, "le rover doit être posé à côté, pas superposé"
    assert u.controler(rover) and u.actif is rover
    u.commandes.roulage = 1
    for _ in range(60):
        u.avancer(DT)
    assert rover.vitesse_sol > 0.5, rover.vitesse_sol


def test_triche():
    """La triche pose un rover tout fait à côté du vaisseau posé et lui donne la main."""
    u = Univers(bac_a_sable=True)
    pose_rover(u, ["capsule"], "Lune")
    rover = triche.poser_rover(u)
    assert rover is not None and rover.mode == "pose" and rover.roues()
    assert rover is u.actif and rover.longitude > 0.7
    # impossible en vol ou sans vaisseau
    rover.mode = "physique"
    assert triche.poser_rover(u) is None
    u.actif = None
    assert triche.poser_rover(u) is None


def test_sauvegarde():
    """Vitesse de roulage et distances survit à la sauvegarde (et au retour 30 s)."""
    u = Univers(bac_a_sable=True)
    v = pose_rover(u, ["rover"], "Lune")
    u.commandes.roulage = 1
    for _ in range(60):
        u.avancer(DT)
    assert v.vitesse_sol > 0.5 and v.roulages.get("Lune", 0.0) > 1.0
    d = univers_vers_dict(u)
    u2 = dict_vers_univers(d)
    v2 = next(s for s in u2.vaisseaux if s.roues())
    assert abs(v2.vitesse_sol - v.vitesse_sol) < 1e-9, v2.vitesse_sol
    assert abs(v2.roulages["Lune"] - v.roulages["Lune"]) < 1e-6
    # et une vieille sauvegarde sans ces champs se charge sans rousper
    for dv in d["vaisseaux"]:
        dv.pop("roulages", None)
    u3 = dict_vers_univers(d)
    assert next(s for s in u3.vaisseaux if s.roues()).roulages == {}


def test_mission_et_jalon():
    """Un kilomètre au rover sur la Lune : mission « Traverse lunaire » ;
    le jalon dès la première conduite."""
    u = Univers(bac_a_sable=True)
    v = pose_rover(u, ["rover"], "Lune")
    u.commandes.roulage = 1
    for _ in range(600):                          # assez pour la première conduite (jalon)
        u.avancer(DT)
    for _ in range(30):                           # jalons et missions : 2×/s de temps réel
        u.avancer(DT)
    assert "roulage" in reglages.JALONS_FAITS, "le jalon de première conduite"
    for _ in range(8000):                         # 1 km à 6 m/s : moins de 3 min de jeu
        u.avancer(DT)
        if "roulage:Lune" in v.drapeaux:
            break
    assert "roulage:Lune" in v.drapeaux, "le drapeau du kilomètre lunaire"
    for _ in range(30):
        u.avancer(DT)
    assert "traverse" in u.missions_faites
    # mais rouler sur un autre monde n'acquitte pas la mission lunaire
    u2 = Univers(bac_a_sable=True)
    v2 = pose_rover(u2, ["rover"], "Mars")
    u2.commandes.roulage = 1
    for _ in range(8000):
        u2.avancer(DT)
        if "roulage:Mars" in v2.drapeaux:
            break
    assert "roulage:Mars" in v2.drapeaux
    assert "traverse" not in u2.missions_faites


def test_rendu():
    """Le rover se dessine (SDL factice) : châssis, cabine, roues."""
    import pygame
    pygame.init()
    pygame.display.set_mode((120, 80))
    from jeu.rendu import dessiner_pile
    v = construire("Rover", ["rover"], None)
    surf = pygame.Surface((120, 80)).convert()
    dessiner_pile(surf, v, v.geometrie(), (60.0, 40.0), (0.0, -1.0), (30.0, 0.0))
    assert surf.get_at((60, 40))[:3] != (0, 0, 0), "le rover ne se dessine pas"


if __name__ == "__main__":
    test_conduite()
    test_suit_le_relief()
    test_livraison()
    test_triche()
    test_sauvegarde()
    test_mission_et_jalon()
    test_rendu()
    print("--- roulage : OK")
