# -*- coding: utf-8 -*-
"""Relais de communication : portées des antennes, liaison directe ou par relais,
refus et arrêt du pilote automatique quand la liaison tombe, jalon et mission.

    python tests/test_relais.py
"""
import os
import sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from math import sqrt, atan2

from jeu.orbite import Orbite
from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import relais, pilote, missions, jalons, reglages, pieces


def orbite(u, nom, pieces_du_plan, corps):
    """Place un vaisseau en orbite basse ronde de `corps` (patron test_pilote_atterrissage)."""
    v = construire(nom, pieces_du_plan, corps)
    r = corps.R + max(corps.atm_h, 1000.0) + 200_000.0
    vit = sqrt(corps.mu / r)
    v.x, v.y, v.vx, v.vy = r, 0.0, 0.0, vit
    v.angle = atan2(v.vy, v.vx)
    v.mode = "rails"
    v.orbite = Orbite(r, 0.0, 0.0, vit, corps.mu, u.t)
    u.vaisseaux.append(v)
    return v


def teleporte_orbite(v, corps):
    """Déplace le vaisseau en orbite ronde autour d'un autre corps (simulation de transfert)."""
    r = corps.R + max(corps.atm_h, 1000.0) + 200_000.0
    vit = sqrt(corps.mu / r)
    v.corps = corps
    v.x, v.y, v.vx, v.vy = r, 0.0, 0.0, vit
    v.orbite = Orbite(r, 0.0, 0.0, vit, corps.mu, 0.0)


DT = 1.0 / 30.0
JUP = "Jupiter"


def test_portees():
    """La portée vient de la pièce la plus forte : sonde 6, antenne 20, parabole 65 milliards de m."""
    u = Univers(bac_a_sable=True)
    assert relais.portee(construire("a", ["sonde"], None)) == relais.PORTEES["sonde"]
    assert relais.portee(construire("b", ["sonde", "antenne"], None)) == relais.PORTEES["antenne"]
    assert relais.portee(construire("c", ["sonde", "parabole"], None)) == relais.PORTEES["parabole"]
    assert relais.portee(construire("d", ["capsule"], None)) == 0.0        # la capsule : radio des habités
    assert relais.portee(construire("e", ["rover"], None)) == relais.PORTEES["rover"]
    # les nouvelles pièces existent, dans la catégorie Commande
    assert pieces.CATALOGUE["antenne"].categorie == "Commande"
    assert pieces.CATALOGUE["parabole"].categorie == "Commande"
    assert pieces.CATALOGUE["parabole"].debloque_par == "relais"
    print("OK    portees")


def test_etat_direct():
    """Habités, tutoriels, posé sur Terre, Lune et Mars : toujours en liaison directe."""
    u = Univers(bac_a_sable=True)
    jup = u.par_nom[JUP]
    # une capsule (habité) reste joignable même près de Jupiter
    v = orbite(u, "Hab", ["capsule"], jup)
    assert relais.etat(u, v) == "direct"
    # pendant un tutoriel/scénario, tout est joignable
    u2 = Univers(bac_a_sable=True)
    u2.tutoriel = "x"
    v2 = orbite(u2, "Tuto", ["sonde"], u2.par_nom[JUP])
    assert relais.etat(u2, v2) == "direct"
    # une sonde près de la Lune / de Mars : radio intégrée suffisante
    u3 = Univers(bac_a_sable=True)
    v3 = orbite(u3, "Proche", ["sonde"], u3.par_nom["Lune"])
    assert relais.etat(u3, v3) == "direct"
    v4 = orbite(u3, "Marsien", ["sonde"], u3.par_nom["Mars"])
    assert relais.etat(u3, v4) == "direct"
    # près de Jupiter, la sonde nue perd le signal ; avec antenne ou parabole, direct
    v5 = orbite(u3, "Perdue", ["sonde"], jup)
    assert relais.etat(u3, v5) == "aucun"
    v6 = orbite(u3, "Ant", ["sonde", "antenne"], jup)
    assert relais.etat(u3, v6) == "direct"
    v7 = orbite(u3, "Para", ["sonde", "parabole"], jup)
    assert relais.etat(u3, v7) == "direct"
    print("OK    etat direct")


def test_etat_relais():
    """Une sonde nue passe par un relais en orbite si chaque tronçon reste dans la portée."""
    u = Univers(bac_a_sable=True)
    jup = u.par_nom[JUP]
    sonde = orbite(u, "Sonde", ["sonde"], jup)
    # un satellite à la Terre est trop loin du premier tronçon (portée de la sonde, 6 Md m)
    orbite(u, "RelTerre", ["sonde", "antenne"], u.par_nom["Terre"])
    assert relais.etat(u, sonde) == "aucun"
    # un relais en orbite de Jupiter fait la liaison ; un vaisseau balistique (mode vol) non
    rel = orbite(u, "RelJup", ["sonde", "antenne"], jup)
    assert relais.etat(u, sonde) == "relais"
    rel.mode = "vol"                          # en plein décollage : pas encore un relais
    assert relais.etat(u, sonde) == "aucun"
    rel.mode = "rails"
    # un relais à la parabole marche aussi
    orbite(u, "RelPara", ["sonde", "parabole"], jup)
    assert relais.etat(u, sonde) == "relais"
    print("OK    etat relais")


def test_pilote_refuse_sans_liaison():
    """Sans liaison, le pilote automatique refuse ; la liaison rendue, il accepte."""
    reglages.AIDES = True
    try:
        u = Univers(bac_a_sable=True)
        sonde = orbite(u, "Sonde", ["sonde"], u.par_nom[JUP])
        u.actif = sonde
        u.lancer_pilote(pilote.MiseEnOrbite())
        assert u.pilote is None, "le pilote doit refuser une sonde sans liaison"
        assert any("Perte de signal" in m[0] for m in u.messages)
        # avec une antenne, la demande passe
        v = orbite(u, "Ant", ["sonde", "antenne"], u.par_nom[JUP])
        u.actif = v
        u.lancer_pilote(pilote.MiseEnOrbite())
        assert u.pilote is not None
        u.arreter_pilote(fin=True)
    finally:
        reglages.AIDES = False
    print("OK    pilote refuse sans liaison")


def test_pilote_interrompu_en_vol():
    """Un pilote en cours s'arrête si la liaison tombe pendant le vol."""
    reglages.AIDES = True
    try:
        u = Univers(bac_a_sable=True)
        sonde = orbite(u, "Sonde", ["sonde"], u.par_nom["Mars"])
        u.actif = sonde
        u.lancer_pilote(pilote.MiseEnOrbite())
        assert u.pilote is not None           # Mars : liaison directe, le pilote tourne
        teleporte_orbite(sonde, u.par_nom[JUP])
        assert relais.perdu(u, sonde)
        u.avancer(DT)
        assert u.pilote is None, "la perte de signal doit arrêter le pilote"
        assert any("Perte de signal" in m[0] for m in u.messages)
    finally:
        reglages.AIDES = False
    print("OK    pilote interrompu en vol")


def test_jalon_et_mission():
    """Jalon « Premier relais » dès qu'un satellite porteur d'antenne est en orbite ; mission Relais."""
    if "relais" in reglages.JALONS_FAITS:     # JALONS_FAITS est une liste
        reglages.JALONS_FAITS.remove("relais")
    u = Univers(bac_a_sable=True)
    jup = u.par_nom[JUP]
    # une sonde nue en orbite ne fait ni le jalon ni la mission
    orbite(u, "Sonde", ["sonde"], jup)
    jalons.verifier(u)
    assert "relais" not in reglages.JALONS_FAITS
    assert not missions._relais(u, None)
    # un satellite porteur d'antenne : jalon + mission
    orbite(u, "Rel", ["sonde", "antenne"], jup)
    jalons.verifier(u)
    assert "relais" in reglages.JALONS_FAITS
    assert missions._relais(u, None)
    # la mission est dans la liste
    m = next(m for m in missions.MISSIONS if m.ident == "relais")
    assert m.prime > 0
    print("OK    jalon et mission")


test_portees()
test_etat_direct()
test_etat_relais()
test_pilote_refuse_sans_liaison()
test_pilote_interrompu_en_vol()
test_jalon_et_mission()
print("test_relais : tout est bon")
