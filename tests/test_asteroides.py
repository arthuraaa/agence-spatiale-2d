# -*- coding: utf-8 -*-
"""Astéroïdes géocroiseurs : trois petits corps près de l'orbite de la Terre, riche carburant ;
le pilote y va (transfert) et s'y met en orbite (capture d'une arrivée rapide) ; drapeaux,
jalon et missions.

    python tests/test_asteroides.py
"""
import os
import sys
import time
from math import sqrt, hypot
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("AGENCE_LANGUE", "fr")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.constantes import ACCELERATIONS
from jeu.corps import ASTEROIDES, creer_systeme_solaire
from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import bases, jalons, missions, pilote, reglages

DT = 1.0 / 30.0
MAX = len(ACCELERATIONS) - 1
SONDE = ["sonde", "panneaux", "antenne", "reservoir_l", "alize"]


def en_orbite_basse(u, v):
    """Met v sur une orbite circulaire à 200 km de la Terre, piloté."""
    u.vaisseaux.append(v)
    r = u.terre.R + 200_000.0
    vit = sqrt(u.terre.mu / r)
    u._mettre_sur_rails(v, (r, 0.0, 0.0, vit))
    u.actif = v
    return v


def test_les_trois_corps():
    """Trois géocroiseurs tournent autour du Soleil, près de la Terre, sans jamais entrer dans
    sa sphère d'influence ; petits, faiblement pesants, très riches en carburant."""
    corps, par_nom = creer_systeme_solaire()
    soleil, terre = par_nom["Soleil"], par_nom["Terre"]
    assert sorted(ASTEROIDES) == sorted(["Éros", "Bénou", "Itokawa"])
    for nom in ASTEROIDES:
        a = par_nom[nom]
        assert a in corps and a.parent is soleil and a.asteroide
        assert not a.gazeux and a.atm_h == 0.0 and a.forage >= 8.0, nom
        assert 1_000.0 <= a.R <= 5_000.0 and 0.01 <= a.g <= 0.1, nom
        assert 1.10 <= a.a / terre.a <= 1.20 or 0.80 <= a.a / terre.a <= 0.90, nom
        assert abs(a.a - terre.a) > terre.soi, "%s passerait dans la sphère d'influence terrestre" % nom
        assert 30_000.0 <= a.soi <= 150_000.0, (nom, a.soi)
    # les planètes et lunes ne sont pas des astéroïdes
    assert not any(c.asteroide for c in corps if c.nom not in ASTEROIDES)
    print("OK    les trois corps")


def test_transfert_planifie():
    """Depuis une orbite basse terrestre, le pilote trouve la fenêtre vers chaque astéroïde."""
    reglages.AIDES = True
    u = Univers(bac_a_sable=True, avec_station=False)
    v = en_orbite_basse(u, construire("Sonde", SONDE, u.terre))
    for nom in ASTEROIDES:
        cible = u.par_nom[nom]
        u.cibler(cible)
        debut = time.time()
        assert pilote.planifier_transfert(u, v, cible), (nom, [m[0] for m in u.messages[-2:]])
        assert v.noeud is not None and v.noeud.dv() > 0.0
        assert time.time() - debut < 3.0, "planification trop lente vers %s" % nom
        v.noeud = None
    print("OK    transfert planifié")


def voler_vers(u, v, cible):
    """Transfert puis croisière jusqu'à la sphère d'influence de la cible."""
    u.cibler(cible)
    assert pilote.planifier_transfert(u, v, cible), [m[0] for m in u.messages[-2:]]
    u.lancer_pilote(pilote.ExecuterNoeud())
    k = 0
    while u.pilote is not None and k < 60 * 60 * 20:
        u.accel = MAX if v.mode == "rails" else 3
        u.avancer(DT)
        k += 1
    assert u.pilote is None and not v.detruit, [m[0] for m in u.messages[-2:]]
    k = 0
    while v.corps is not cible and not v.detruit and k < 60 * 60 * 60 * 8:
        u.accel = MAX if v.mode == "rails" else 3
        u.avancer(DT)
        k += 1
    assert v.corps is cible and not v.detruit, (v.corps.nom, [m[0] for m in u.messages[-2:]])


def test_capture_du_pilote():
    """Arrivé trop vite pour orbiter, le pilote freine et referme l'orbite autour de l'astéroïde."""
    reglages.AIDES = True
    u = Univers(bac_a_sable=True, avec_station=False)
    v = en_orbite_basse(u, construire("Sonde", SONDE, u.terre))
    eros = u.par_nom["Éros"]
    voler_vers(u, v, eros)
    assert "soi:Éros" in v.drapeaux
    o = v.orbite
    assert o is not None and not (o.elliptique and o.ra < eros.soi), "arrivée encore hyperbolique"
    # l'aide de capture est proposée, et elle referme l'orbite
    libelles = [lib for lib, _ in pilote.actions(u, v)]
    assert any("Freiner" in lib for lib in libelles), libelles
    u.lancer_pilote(pilote.Capture())
    k = 0
    while u.pilote is not None and not v.detruit and k < 60 * 60 * 30:
        u.accel = 3
        u.avancer(DT)
        k += 1
    assert not v.detruit, [m[0] for m in u.messages[-3:]]
    assert u.pilote is None, "la capture ne finit jamais"
    o = v.orbite
    assert o.elliptique and o.ra < eros.soi, o
    assert o.rp > eros.R, "le périapside resterait sous le sol"
    assert "orbite:Éros" in v.drapeaux, sorted(v.drapeaux)
    print("OK    capture : orbite %.0f × %.0f km, Δv restant %.0f m/s, J+%.1f" % (
        (o.rp - eros.R) / 1e3, (o.ra - eros.R) / 1e3, v.delta_v(), u.t / 86400))


def pose(u, nom, cles, corps):
    v = construire(nom, list(cles), corps)
    v.longitude = 0.3
    u.vaisseaux.append(v)
    return v


def test_drapeaux_missions():
    """Posé avec une foreuse : on extrait ; les missions se valident par leurs drapeaux."""
    u = Univers(bac_a_sable=True, avec_station=False)
    eros, benou = u.par_nom["Éros"], u.par_nom["Bénou"]
    v = pose(u, "Mine", ["capsule", "reservoir_m", "foreuse", "panneaux", "panneaux"], eros)
    for p in v.pieces:
        p.carburant = 0.0
    u.actif = v
    for _ in range(300):
        u.avancer(DT)
    assert sum(p.carburant for p in v.pieces) > 0.0 and "extraction:Éros" in v.drapeaux
    v.drapeaux.add("soi:Éros")                  # (on y est arrivé par la sphère d'influence)
    if "premier_asteroide" in reglages.JALONS_FAITS:
        reglages.JALONS_FAITS.remove("premier_asteroide")
    jalons.verifier(u)
    assert "premier_asteroide" in reglages.JALONS_FAITS
    par_ident = {m.ident: m for m in missions.MISSIONS}
    assert par_ident["croiseur"].test(u, v), "posé sur un astéroïde : survol accompli"
    assert par_ident["minage"].test(u, v)
    assert not par_ident["orbite_asteroide"].test(u, v)
    v.drapeaux.add("orbite:Éros")
    assert par_ident["orbite_asteroide"].test(u, v)
    assert not par_ident["pousseur"].test(u, v), "il faut une base déclarée et un moteur"
    p = pose(u, "Pousseur", ["capsule", "reservoir_s", "moustique"], benou)
    assert not par_ident["pousseur"].test(u, v), "pas encore déclarée"
    assert bases.declarer(u, p)
    assert par_ident["pousseur"].test(u, v)
    for ident in ("croiseur", "orbite_asteroide", "minage", "pousseur"):
        assert par_ident[ident].prime > 0
    print("OK    drapeaux et missions")


def test_jalon_au_survol():
    """Le jalon s'obtient au premier survol (entrée dans la sphère d'influence), sans s'y poser ;
    une orbite fermée autour d'un astéroïde vaut le drapeau d'orbite."""
    if "premier_asteroide" in reglages.JALONS_FAITS:
        reglages.JALONS_FAITS.remove("premier_asteroide")
    u = Univers(bac_a_sable=True, avec_station=False)
    itokawa = u.par_nom["Itokawa"]
    s = construire("Sonde", ["sonde"], u.soleil)
    u.vaisseaux.append(s)
    bx, by, bvx, bvy = itokawa.etat_relatif(u.t)      # Itokawa vu du Soleil
    u._mettre_sur_rails(s, (bx + 10_000.0, by, bvx, bvy + 2.0))    # au bord de sa sphère
    u._changer_corps(s, itokawa, (bx + 10_000.0, by, bvx, bvy + 2.0), u.t)
    assert s.corps is itokawa and "soi:Itokawa" in s.drapeaux
    assert s.orbite.elliptique and s.orbite.ra < itokawa.soi
    u._maj_drapeaux()
    assert "orbite:Itokawa" in s.drapeaux, sorted(s.drapeaux)
    jalons.verifier(u)
    assert "premier_asteroide" in reglages.JALONS_FAITS, sorted(s.drapeaux)
    print("OK    jalon au survol")


test_les_trois_corps()
test_transfert_planifie()
test_drapeaux_missions()
test_jalon_au_survol()
test_capture_du_pilote()
print("test_asteroides : tout est bon")
