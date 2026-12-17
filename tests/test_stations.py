# -*- coding: utf-8 -*-
"""Stations orbitales : l'équipage suit sa pièce (amarrage, séparation), déclaration d'une
station, transfert d'équipage entre quartiers, relève, jalon et missions.

    python tests/test_stations.py
"""
import os
import sys
from math import sqrt, cos, sin
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("AGENCE_LANGUE", "fr")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import jalons, missions, reglages, sauvegarde, stations

RELÈVE = ["port", "capsule", "reservoir_s", "moustique"]            # 1 place
STATION = ["port", "module", "panneaux", "module", "port"]          # 8 places


def en_orbite(u, v, angle=0.0):
    """Ajoute v à la partie, sur une orbite circulaire basse de la Terre (mode rails)."""
    u.vaisseaux.append(v)
    r = u.terre.R + 200_000.0
    vit = sqrt(u.terre.mu / r)
    u._mettre_sur_rails(v, (r * cos(angle), r * sin(angle), -vit * sin(angle), vit * cos(angle)))


def amarrer(u, a, b):
    """Amarrre b (station) au port haut de a, comme le ferait le jeu."""
    u.actif = a
    u._amarrer(a, b, "haut", "haut", u.etat(a), u.etat(b))
    return a


def piece(v, cle):
    return next(p for p in v.pieces if p.m.cle == cle)


def morceaux(u):
    """Les vaisseaux faits de pièces « Relève » ou « Astro » (hors Station Alpha du début)."""
    return [v for v in u.vaisseaux if any(p.proprietaire in ("Relève", "Astro") for p in v.pieces)]


def duo(u):
    """Un vaisseau de relève (1 place) amarré à une station (8 places), déclaration faite."""
    a = construire("Relève", RELÈVE, u.terre)
    b = construire("Astro", STATION, u.terre)
    en_orbite(u, a)
    en_orbite(u, b, 0.5)
    stations.declarer(u, b)
    amarrer(u, a, b)
    return a


def test_equipage_survit_a_l_amarrage():
    """L'équipage du vaisseau amarré ne disparaît plus ; au désamarrage chacun repart avec le sien."""
    u = Univers(bac_a_sable=True)
    a = construire("Relève", RELÈVE, u.terre)
    b = construire("Astro", STATION, u.terre)
    en_orbite(u, a)
    en_orbite(u, b, 0.5)
    a.equipage = ["Arthur"]
    b.equipage = ["Zia", "Léon"]
    amarrer(u, a, b)
    assert sorted(a.equipage) == ["Arthur", "Léon", "Zia"], a.equipage
    assert not u.perdus, "personne n'est perdu"
    # trois quartiers : le module vide, le module occupé de la station, la capsule de relève
    q = a.quartiers()
    assert len(q) == 3 and [len(p.occupants) for p in q] == [0, 2, 1], [p.occupants for p in q]
    module, capsule_a = q[1], piece(a, "capsule")
    # un astronaute du vaisseau de relève passe dans la station
    assert a.transferer(capsule_a, module, "Arthur") == "Arthur"
    assert module.occupants == ["Zia", "Léon", "Arthur"]
    # désamarrage : la station garde son monde, la capsule repart avec un astronaute
    assert a.transferer(module, capsule_a, "Léon") == "Léon"
    u.desamarrer()
    morc = morceaux(u)
    assert len(morc) == 2, morc
    station = next(v for v in morc if v.compte("module") == 2)
    capsule = next(v for v in morc if v is not station)
    assert sorted(station.equipage) == ["Arthur", "Zia"], station.equipage
    assert capsule.equipage == ["Léon"], capsule.equipage
    print("OK    équipage et amarrage")


def test_places_respectees():
    """Un transfert refuse une pièce pleine ou un astronaute absent, sans rien bouger."""
    u = Univers(bac_a_sable=True)
    a = duo(u)
    assert a.transferer(piece(a, "module"), piece(a, "capsule"), "Zia") is None, "personne à bord"
    assert a.transferer(piece(a, "module"), piece(a, "capsule")) is None
    module, capsule = a.quartiers()[0], piece(a, "capsule")
    module.occupants, capsule.occupants = ["Zia"], ["Arthur"]     # la capsule (1 place) est pleine
    assert a.transferer(module, capsule, "Zia") is None, "capsule pleine"
    assert a.transferer(module, module, "Zia") is None, "même pièce"
    assert module.occupants == ["Zia"], "refus : rien ne bouge"
    print("OK    places respectées")


def test_declarer():
    """On déclare station un vaisseau en orbite stable porteur d'un port ; les autres cas refusent."""
    u = Univers(bac_a_sable=True)
    b = construire("Astro", STATION, u.terre)
    en_orbite(u, b)
    assert not stations.est_station(u, b)
    assert stations.declarer(u, b)
    assert stations.est_station(u, b) and u.stations == {"Astro"}
    assert any("station" in m[0].lower() for m in u.messages), u.messages
    assert not stations.declarer(u, b), "déjà une station"
    # sans port d'amarrage : pas une station
    s = construire("Sonde", ["sonde", "antenne", "reservoir_s", "moustique"], u.terre)
    en_orbite(u, s, 1.0)
    assert not stations.declarer(u, s)
    # sans orbite stable (posé sur Terre) : refus
    p = construire("Posé", RELÈVE, u.terre)
    assert not stations.declarer(u, p)
    # pendant un tutoriel : refus
    u2 = Univers(bac_a_sable=True)
    u2.tutoriel = "x"
    c = construire("Astro", STATION, u2.terre)
    en_orbite(u2, c)
    assert not stations.declarer(u2, c)
    # après amarrage d'un visiteur, la partie « Astro » reste une station, pas lui
    a = construire("Relève", RELÈVE, u.terre)
    en_orbite(u, a)
    amarrer(u, a, b)
    assert stations.est_station(u, a)
    u.desamarrer()
    visiteur = next(v for v in morceaux(u) if not v.compte("module"))
    assert not stations.est_station(u, visiteur), "le visiteur n'est pas une station"
    print("OK    déclarer station")


def test_releve():
    """Une relève : un astronaute entre dans la station et un autre en sort, pendant l'amarrage."""
    reglages.STATS.pop("releves", None)
    u = Univers(bac_a_sable=True)
    a = duo(u)
    module = a.quartiers()[0]
    module.occupants = ["Zia"]                      # Zia vit dans la station, Arthur arrive à bord
    piece(a, "capsule").occupants = ["Arthur"]

    def passer(source, cible, nom):
        return stations.transferer(u, a, source, cible, nom)

    assert passer(piece(a, "capsule"), module, "Arthur") == "Arthur"
    assert reglages.STATS.get("releves", 0) == 0, "une seule direction : pas encore de relève"
    assert passer(module, piece(a, "capsule"), "Zia") == "Zia"
    assert reglages.STATS.get("releves", 0) == 1
    assert any("Relève" in m[0] for m in u.messages), u.messages
    # une deuxième relève, au même amarrage
    assert passer(piece(a, "capsule"), module, "Zia") == "Zia"
    assert reglages.STATS.get("releves", 0) == 1, "encore une seule direction"
    assert passer(module, piece(a, "capsule"), "Arthur") == "Arthur"
    assert reglages.STATS.get("releves", 0) == 2
    # un transfert refusé ne compte pas
    assert passer(module, piece(a, "capsule"), "Personne") is None
    assert reglages.STATS.get("releves", 0) == 2
    print("OK    relève")


def test_sauvegarde():
    """Qui est où survit à un aller-retour en JSON ; une vieille sauvegarde (liste plate) se répartit."""
    u = Univers(bac_a_sable=True)
    a = duo(u)
    a.quartiers()[0].occupants = ["Zia"]
    piece(a, "capsule").occupants = ["Arthur"]
    u2 = sauvegarde.dict_vers_univers(sauvegarde.univers_vers_dict(u))
    w = next(v for v in morceaux(u2) if v.compte("module") == 2)
    assert piece(w, "capsule").occupants == ["Arthur"], piece(w, "capsule").occupants
    assert [p.occupants for p in w.quartiers()] == [["Zia"], [], ["Arthur"]]
    assert u2.stations == {"Astro"}
    # vieille sauvegarde : liste plate au niveau du vaisseau, rien dans les pièces
    d = sauvegarde.univers_vers_dict(u)
    dv = next(x for x in d["vaisseaux"] if x["nom"] == a.nom)
    for dp in dv["pieces"]:
        dp.pop("occupants", None)
    dv["equipage"] = ["Nadia", "Yuri"]
    v = next(w for w in sauvegarde.dict_vers_univers(d).vaisseaux if w.nom == dv["nom"])
    assert sorted(v.equipage) == ["Nadia", "Yuri"]
    assert [p.occupants for p in v.quartiers()] == [["Nadia", "Yuri"], [], []]
    print("OK    sauvegarde")


def test_jalon_missions():
    """Jalon dès la première station ; missions « Station habitée » et « Relève »."""
    if "premiere_station" in reglages.JALONS_FAITS:
        reglages.JALONS_FAITS.remove("premiere_station")
    reglages.STATS.pop("releves", None)
    u = Univers(bac_a_sable=True)
    b = construire("Astro", STATION, u.terre)
    en_orbite(u, b)
    stations.declarer(u, b)
    jalons.verifier(u)
    assert "premiere_station" in reglages.JALONS_FAITS
    assert not missions._station_habitee(u, None), "il faut le drapeau d'orbite terrestre"
    b.drapeaux.add("orbite:Terre")
    assert missions._station_habitee(u, None)
    m = next(m for m in missions.MISSIONS if m.ident == "station_habitee")
    assert m.prime > 0
    b.drapeaux.clear()
    s = construire("Sonde", ["sonde", "antenne", "reservoir_s", "moustique"], u.terre)
    en_orbite(u, s, 1.0)
    s.drapeaux.add("orbite:Terre")
    u.stations.add("Sonde")                          # pas de module : pas une station habitée
    assert not missions._station_habitee(u, None)
    mr = next(m for m in missions.MISSIONS if m.ident == "releve")
    assert not mr.test(u, None)
    reglages.STATS["releves"] = 1
    assert mr.test(u, None)
    print("OK    jalon et missions")


test_equipage_survit_a_l_amarrage()
test_places_respectees()
test_declarer()
test_releve()
test_sauvegarde()
test_jalon_missions()
print("test_stations : tout est bon")
