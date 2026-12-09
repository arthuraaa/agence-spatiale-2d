# -*- coding: utf-8 -*-
"""Équipage & sauvetage : réserve d'astronautes, embarquement au lancement, retour
à la récupération, perte à la destruction, places et masse, vaisseau en détresse
généré en orbite, évacuation à moins de 50 m, recrutement, sauvegarde.

    python tests/test_equipage.py
"""
import os
import sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import equipage, missions, jalons, sauvegarde, reglages
from jeu.constantes import EQUIPE_MASSE, RECRUTEMENT_PRIX, FONDS_DEPART

PLAN = ["capsule", "reservoir_m", "alize"]


def test_places_et_masse():
    """La capsule a 1 place, le module habitat 4 ; chaque astronaute pèse 80 kg."""
    v = construire("X", ["capsule", "module"], None)
    assert v.places() == 5, v.places()
    m0 = v.masse()
    v.equipage = ["A", "B"]
    assert abs(v.masse() - m0 - 2 * EQUIPE_MASSE) < 1e-9
    sonde = construire("Y", ["sonde"], None)
    assert sonde.places() == 0, "la sonde n'embarque personne"


def test_embarquement_et_retour():
    """Au lancement, la réserve remplit les places disponibles ; à la récupération,
    tout l'équipage revient."""
    u = Univers(bac_a_sable=True)
    u.lancer("T1", PLAN)
    v = u.actif
    assert len(v.equipage) == 1, v.equipage              # la capsule a 1 place
    assert v.equipage[0] == equipage.RESERVE_DEPART[0]
    assert len(u.reserve) == 3, u.reserve
    u.recuperer(v)
    assert v.equipage == []
    assert sorted(u.reserve) == sorted(equipage.RESERVE_DEPART), u.reserve


def test_destruction_perd_definitif():
    """Un vaisseau détruit : son équipage ne revient jamais dans la réserve."""
    u = Univers(bac_a_sable=True)
    v = construire("Zed", ["capsule"], u.terre)
    v.equipage = ["Maya"]                            # nom hors de la réserve de départ
    u.vaisseaux.append(v)
    u._detruire(v, silencieux=True)
    assert "Maya" in u.perdus and "Maya" not in u.reserve


def test_sauvegarde():
    """Réserve, perdus, équipage embarqué et contrat de sauvetage survivent ; les
    vieilles sauvegardes (sans champ) reçoivent la réserve de départ."""
    u = Univers(bac_a_sable=True, avec_station=False)
    u.lancer("T2", PLAN)
    d = sauvegarde.univers_vers_dict(u)
    assert d["astronautes"] == u.reserve
    u2 = sauvegarde.dict_vers_univers(d)
    assert u2.reserve == u.reserve
    assert u2.actif is not None and u2.actif.equipage == u.actif.equipage
    d3 = dict(d)
    del d3["astronautes"]
    u3 = sauvegarde.dict_vers_univers(d3)
    assert u3.reserve == list(equipage.RESERVE_DEPART)


def test_sauvetage_generation():
    """Après la mission Amarrage, une capsule en détresse apparaît en orbite de la
    Terre après le délai réglementaire ; une seule à la fois, avec un astronaute
    à bord et sa prime."""
    u = Univers(bac_a_sable=True, avec_station=False)
    equipage.gerer(u)
    assert u.sauvetage is None, "pas de détresse avant l'amarrage"
    u.missions_faites.add("amarrage")
    equipage.gerer(u)
    assert u.sauvetage is not None and u.sauvetage.get("nom") is None, "pause avant la 1re"
    u.t = u.sauvetage["prochain"]
    equipage.gerer(u)
    assert u.sauvetage is not None and "nom" in u.sauvetage
    s = next(v for v in u.vaisseaux if v.nom == u.sauvetage["nom"])
    assert s.mode == "rails" and s.corps is u.terre
    assert len(s.equipage) == 1, "un astronaute attend du secours"
    assert 12_000 <= u.sauvetage["prime"] <= 25_000, u.sauvetage["prime"]
    equipage.gerer(u)                                   # re-run : pas de doublon
    assert sum(1 for v in u.vaisseaux if v is not u.actif and v.equipage) == 1


def test_evacuation():
    """À moins de 50 m, avec une place libre : l'astronaute rejoint la réserve et la
    prime est versée. Plus de place : impossible."""
    u = Univers(bac_a_sable=True, avec_station=False)
    u.missions_faites.add("amarrage")
    equipage.gerer(u)
    u.t = u.sauvetage["prochain"]
    equipage.gerer(u)                                   # la capsule en détresse est là
    u.lancer("Sauveteur", PLAN)
    a = u.actif
    u.reserve.extend(a.equipage)                        # le sauveteur embarque à vide
    a.equipage = []
    s = next(v for v in u.vaisseaux if v.nom == u.sauvetage["nom"])
    a.mode = "physique"
    a.x, a.y, a.vx, a.vy = u.etat(s)                    # pile sur la détresse
    assert u.peut_evacuer(a) is s
    prime = u.sauvetage["prime"]
    f0 = u.fonds
    nom_secouru = s.equipage[0]
    ancien_sauvetages = reglages.STATS.get("sauvetages", 0)
    u.bac_a_sable = False                               # la prime se verse en carrière
    assert u.evacuer(a) is True
    assert abs(u.fonds - f0 - prime) < 1e-9
    reglages.STATS["sauvetages"] = ancien_sauvetages
    assert s not in u.vaisseaux, "la capsule vidée disparaît"
    assert nom_secouru in a.equipage, "le secouru embarque dans le sauveteur"
    assert u.sauvetage.get("prochain", 0.0) >= u.t
    assert u.sauvetage.get("nom") is None
    # sans place libre : impossible, rien ne change
    u.t = u.sauvetage["prochain"]
    equipage.gerer(u)
    s2 = next(v for v in u.vaisseaux if v.nom == u.sauvetage["nom"])
    a.x, a.y, a.vx, a.vy = u.etat(s2)
    a.equipage = ["Occupant"]                           # la place est prise
    n_reserve = len(u.reserve)
    assert u.evacuer(a) is False
    assert s2 in u.vaisseaux and len(u.reserve) == n_reserve


def test_recruter():
    """Recruter ajoute un nom inédit ; en carrière ça coûte, et les perdus ne
    reviennent jamais."""
    u = Univers(bac_a_sable=True, avec_station=False)
    n0 = len(u.reserve)
    assert equipage.recruter(u) is True                 # bac à sable : gratuit
    assert len(u.reserve) == n0 + 1
    u = Univers(bac_a_sable=False, avec_station=False)
    assert u.fonds == FONDS_DEPART
    assert equipage.recruter(u) is True
    assert u.fonds == FONDS_DEPART - RECRUTEMENT_PRIX
    assert equipage.recruter(u) is False, "plus assez de fonds"
    # les noms des perdus ne sont jamais réutilisés
    u.fonds = FONDS_DEPART                              # riche de nouveau pour le test
    u.perdus.extend(u.reserve)
    u.reserve.clear()
    assert equipage.recruter(u) is True
    assert u.reserve[0] not in u.perdus and u.reserve[0] in equipage.NOMS


def test_missions_et_jalons():
    """Les deux missions d'équipage et les trois jalons testent la bonne condition."""
    u = Univers(bac_a_sable=True)
    m = {mm.ident: mm for mm in missions.MISSIONS}
    v = construire("Habité", PLAN, u.terre)
    u.vaisseaux.append(v)
    v.equipage = ["A"]
    v.drapeaux.add("orbite:Terre")
    assert m["equipage_orbite"].test(u, v) is True
    v.drapeaux.discard("orbite:Terre")
    assert m["equipage_orbite"].test(u, v) is False
    vl = construire("Lunaire", PLAN, u.par_nom["Lune"])
    vl.mode = "pose"
    u.vaisseaux.append(vl)
    vl.equipage = ["B"]
    assert m["equipage_lune"].test(u, vl) is True
    vl.equipage = []
    assert m["equipage_lune"].test(u, vl) is False
    j = {jj.ident: jj for jj in jalons.JALONS}
    v.drapeaux.add("orbite:Terre")
    assert j["orbite_habitee"].test(u, v) is True
    vl.equipage = ["B"]
    assert j["lune_habitee"].test(u, vl) is True
    ancien = reglages.STATS.get("sauvetages", 0)
    reglages.STATS["sauvetages"] = ancien + 1
    assert j["sauvetage"].test(u, None) is True
    reglages.STATS["sauvetages"] = ancien


if __name__ == "__main__":
    test_places_et_masse()
    test_embarquement_et_retour()
    test_destruction_perd_definitif()
    test_sauvegarde()
    test_sauvetage_generation()
    test_evacuation()
    test_recruter()
    test_missions_et_jalons()
    print("--- equipage : OK")
