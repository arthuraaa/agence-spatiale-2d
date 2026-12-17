# -*- coding: utf-8 -*-
"""Peinture de l'agence : les réservoirs et les drapeaux prennent la teinte choisie
au hangar ; réglage gardé d'une partie à l'autre (reglages.json).

    python tests/test_peinture.py
"""
import json
import os
import sys
import tempfile
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("AGENCE_LANGUE", "fr")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import pygame
pygame.init()
pygame.display.set_mode((200, 100))

from jeu.constantes import PEINTURES
from jeu.pieces import Piece, CATALOGUE
from jeu import rendu, reglages


def corps(piece, l=2.0, h=4.0):
    """Couleur du premier polygone d'une pièce (son corps)."""
    return rendu.formes_piece(piece, l, h)[0][0]


def test_reservoirs_teintes():
    """Avec une peinture, le corps des réservoirs prend la teinte ; le reste ne bouge pas."""
    reservoir = Piece("reservoir_m")
    capsule = Piece("capsule")
    reglages.PEINTURE = ""
    assert corps(reservoir) == CATALOGUE["reservoir_m"].couleur, "sans peinture : couleur d'origine"
    ref_capsule = corps(capsule)
    for cle, teinte in PEINTURES.items():
        reglages.PEINTURE = cle
        c = corps(reservoir)
        attendu = rendu.melange(CATALOGUE["reservoir_m"].couleur, teinte, rendu.TEINTE_PEINTURE)
        assert c == attendu, (cle, c, attendu)
        # la teinte teinte vraiment : chaque couleur donne un corps différent
        assert corps(capsule) == ref_capsule, "la capsule ne se peint pas"
    reglages.PEINTURE = ""
    couleurs = set()
    for cle in PEINTURES:                          # chaque teinte donne un réservoir différent
        reglages.PEINTURE = cle
        couleurs.add(corps(Piece("reservoir_m")))
    assert len(couleurs) == len(PEINTURES), "chaque teinte doit donner un réservoir différent"
    reglages.PEINTURE = ""
    print("OK    réservoirs teintés")


def test_fanion():
    """Le drapeau planté porte la peinture de l'agence (rouge d'origine sans peinture)."""
    reglages.PEINTURE = ""
    assert rendu.couleur_fanion() == (215, 40, 35)
    reglages.PEINTURE = "vert"
    assert rendu.couleur_fanion() == PEINTURES["vert"]
    reglages.PEINTURE = "inconnue"                  # reglages.json d'une autre version
    assert rendu.couleur_fanion() == (215, 40, 35)
    reglages.PEINTURE = ""
    print("OK    fanion")


def test_reglage_garde():
    """La peinture tourne, s'écrit dans reglages.json et se relit ; l'inconnu tombe sur l'origine."""
    with tempfile.TemporaryDirectory() as tmp:
        chemin = os.path.join(tmp, "reglages.json")
        reglages._chemin = lambda: chemin          # on ne touche pas au vrai fichier du joueur
        _tourne_et_relit(chemin)


def _tourne_et_relit(chemin):
    reglages.PEINTURE = ""
    vus = []
    for _ in range(len(PEINTURES) + 1):
        reglages.changer_peinture()
        vus.append(reglages.PEINTURE)
    assert vus[-1] == "" and set(vus[:-1]) == set(PEINTURES), vus
    reglages.changer_peinture()                    # rouge (première de la palette)
    with open(chemin, encoding="utf-8") as f:
        assert json.load(f)["peinture"] == reglages.PEINTURE != ""
    reglages.changer_peinture()                    # une de plus : la deuxième de la palette
    reglages.charger()
    assert reglages.PEINTURE == vus[1], "la peinture se relit au démarrage"
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"peinture": "fuchsia"}, f)
    reglages.charger()
    assert reglages.PEINTURE == ""
    print("OK    réglage gardé")


test_reservoirs_teintes()
test_fanion()
test_reglage_garde()
print("test_peinture : tout est bon")
