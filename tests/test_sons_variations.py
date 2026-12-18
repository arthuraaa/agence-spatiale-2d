# -*- coding: utf-8 -*-
"""Variations sonores : prises jamais deux fois pareilles, écho air/vide des
impacts, moteur étouffé au vide, gain master et retrait de la musique.

    python tests/test_sons_variations.py
"""
import os
import sys

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RACINE)
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import io
import wave
from array import array
import pygame
pygame.init()

from jeu import sons, musique, sauvegarde


def echantillons(nom, prise=0):
    with wave.open(io.BytesIO(sons.fabriquer_wav(nom, prise))) as w:
        return array("h", w.readframes(w.getnframes()))


def test_prises():
    """Trois prises par son : hauteur et volume différentes, jamais identiques."""
    for nom in ("explosion", "bip", "clic"):
        prises = [echantillons(nom, p) for p in range(3)]
        assert len(prises[0]) != len(prises[2]), "%s : la hauteur doit varier" % nom
        assert prises[0] != prises[1] != prises[2], "%s : les prises doivent différer" % nom
        crete = max(abs(v) for v in prises[2])
        assert 3000 < crete <= 32767, (nom, crete)
    # les boucles, elles, gardent leur longueur (le raccord harmonique interdit la transposition)
    assert len(echantillons("moteur", 0)) == len(echantillons("moteur", 1))


def test_echo():
    """Séparation, amarrage et pose : une version sèche (vide) et une avec écho (air)."""
    for nom in ("separation", "amarrage", "pose"):
        assert nom + "_air" in sons.RECETTES, nom
        sec = echantillons(nom)
        avec = echantillons(nom + "_air")
        assert len(avec) > len(sec) * 1.1, "%s : l'écho doit allonger le son" % nom
    sons.environ_air(True)
    assert sons.AIR is True
    sons.environ_air(False)


def test_moteur_vide():
    """La boucle moteur_vide existe et est plus sourde (moins d'aigus) que le moteur."""
    assert "moteur_vide" in sons.BOUCLES and "moteur_vide" in sons.RECETTES

    def aigus(nom):
        x = echantillons(nom)
        return sum(abs(x[i + 1] - x[i]) for i in range(len(x) - 1)) / (len(x) - 1)

    assert aigus("moteur_vide") < aigus("moteur"), "le moteur du vide doit être plus sourd"


def test_rover_foreuse():
    """Les boucles du rover et de la foreuse existent et sonnent."""
    for nom in ("rover", "foreuse"):
        assert nom in sons.BOUCLES and nom in sons.RECETTES, nom
        x = echantillons(nom)
        assert max(abs(v) for v in x) > 3000, "%s : la boucle doit être audible" % nom


def test_master_et_retrait():
    """Gain master < 1 ; l'explosion fait retirer la musique, ça retombe ensuite."""
    assert 0.5 < sons.MASTER < 1.0
    sons.RETRAIT = 0.0
    sons.jouer("explosion")                       # sans mixeur : le retrait est posé quand même
    assert sons.RETRAIT == 1.0, "l'explosion doit faire retirer la musique"
    for _ in range(90):
        sons.maj_retrait(1.0 / 60.0)
    assert sons.RETRAIT < 0.5, "le retrait doit retomber"
    sons.RETRAIT = 0.0


def test_impact_en_vol():
    """Dans l'air, sons.AIR passe à True ; à 20 km (vide sonore), à False."""
    import main as jeu_main
    from math import cos, sin, pi
    from jeu import reglages
    reglages.SON = "tout"
    app = jeu_main.Application(tactile=False)
    app.nouvelle_partie(True)
    app.scene.lancer()
    sc, u, v = app.scene, app.univers, app.univers.actif
    sc.maj(1 / 60)
    assert sons.AIR is True, "posé au pas de tir : dans l'air"
    v.mode = "physique"
    v.x = (u.terre.R + 20000.0) * cos(pi / 2)     # l'état interne doit suivre la montée
    v.y = (u.terre.R + 20000.0) * sin(pi / 2)
    sc.maj(1 / 60)
    assert sons.AIR is False, "à 20 km : plus d'air, plus d'écho"
    app.aller_menu()


if __name__ == "__main__":
    test_prises()
    test_echo()
    test_moteur_vide()
    test_rover_foreuse()
    test_master_et_retrait()
    print("--- variations sonores : OK")
