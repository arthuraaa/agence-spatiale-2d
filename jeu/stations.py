# -*- coding: utf-8 -*-
"""
Stations orbitales.

Un vaisseau en orbite stable porteur d'un port d'amarrage peut être déclaré station
(entrée « Déclarer station » du menu pause, vol.py) : il s'affiche « · Station » et compte
pour la carrière. Le statut suit les pièces (leur propriétaire d'origine) : il survit aux
amarrages et aux séparations.

L'équipage est porté par les pièces habitables (Piece.occupants). Le panneau « Transfert
d'équipage » fait passer un astronaute d'une pièce à l'autre — d'un vaisseau de relève dans
la station à laquelle il est amarré, par exemple. Une relève (un astronaute entre dans la
station et un autre en sort pendant le même amarrage) est comptée pour la carrière.
"""
from .constantes import VERT
from .textes import t

FORMES_PORT = ("port", "port_radial")


def est_station(u, v):
    """True si une pièce de v vient d'un vaisseau déclaré station."""
    return any(p.proprietaire and p.proprietaire in u.stations for p in v._pieces_toutes())


def peut_declarer(u, v):
    """En orbite stable, avec un port d'amarrage, pas encore station, pas de tutoriel."""
    return (not u.tutoriel and v is not None and not v.detruit and v.corps is not None
            and not est_station(u, v)
            and v.mode == "rails" and v.orbite is not None and v.orbite.elliptique
            and v.orbite.ra < v.corps.soi
            and any(p.m.forme in FORMES_PORT for p in v._pieces_toutes()))


def declarer(u, v):
    """Déclare tout ce qui compose v comme station."""
    if not peut_declarer(u, v):
        return False
    u.stations.update(p.proprietaire for p in v._pieces_toutes() if p.proprietaire)
    u.dire(t("station_creee", nom=v.nom), VERT, 6)
    u.bruit("succes")
    return True


def abandonner(u):
    """L'amarrage se défait : une relève à moitié comptée ne compte plus (l'énoncé
    demande les deux sens pendant le MÊME amarrage)."""
    u.releve = None


def transferer(u, v, source, cible, nom=None):
    """Transfert d'équipage entre deux pièces de v (voir Vaisseau.transferer), en suivant la
    relève. Renvoie le nom transféré, ou None."""
    nom = v.transferer(source, cible, nom)
    if nom is not None:
        _suivre_releve(u, source, cible)
    return nom


def _suivre_releve(u, source, cible):
    """Compte une relève : un astronaute entré dans une station ET un autre sorti, pendant
    le même amarrage (u.releve mémorise les deux sens)."""
    src = source.proprietaire if source.proprietaire in u.stations else None
    dst = cible.proprietaire if cible.proprietaire in u.stations else None
    if src == dst:                                # hors station, ou au sein d'une même station
        return
    station = src or dst
    if u.releve is None or u.releve.get("station") != station:
        u.releve = {"station": station, "arrive": False, "parti": False}
    u.releve["arrive" if dst else "parti"] = True
    if u.releve["arrive"] and u.releve["parti"]:
        u.releve = None
        u.stat("releves")
        u.dire(t("Relève d'équipage effectuée"), VERT, 6)
        u.bruit("succes")
