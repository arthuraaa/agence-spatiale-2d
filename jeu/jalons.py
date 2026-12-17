# -*- coding: utf-8 -*-
"""
Jalons : les petites réussites, cochées d'une partie à l'autre (reglages.json).

Pour ajouter un jalon : une ligne dans JALONS avec une fonction test(univers, vaisseau_actif).
Ils complètent les 20 missions de la carrière (aucun ne rapporte d'argent) et sont
vérifiés au même endroit, deux fois par seconde (univers._periodique).
"""
from math import hypot
from .constantes import NOM_STATION, CYAN
from .missions import _drapeau, _pose_sur_terre_avec, _satellites, _drapeau_asteroide
from . import relais as mod_relais
from . import album
from .textes import t
from .vaisseau import Vaisseau
from . import reglages


class Jalon:
    def __init__(self, ident, titre, test):
        self.ident = ident
        self.titre = titre              # clé de jeu/textes.py
        self.test = test


def _proche(u, v):
    """À moins de 50 m d'un vaisseau ciblé (les missions s'arrêtent à 200 m)."""
    if v is None or not isinstance(u.cible, Vaisseau):
        return False
    a, b = u.etat(v), u.etat(u.cible)
    return hypot(a[0] - b[0], a[1] - b[1]) < 50.0


JALONS = [
    Jalon("haut", "jalon_haut_t",
          lambda u, v: v is not None and v.corps.nom == "Terre" and u.altitude(v) > 10_000),
    Jalon("etage", "jalon_etage_t", lambda u, v: reglages.STATS.get("etages", 0) >= 1),
    Jalon("crash", "jalon_crash_t", lambda u, v: reglages.STATS.get("crashs", 0) >= 1),
    Jalon("pose_terre", "jalon_pose_terre_t", _drapeau("pose:Terre")),
    Jalon("evasion", "jalon_evasion_t",
          lambda u, v: v is not None and v.corps.nom != "Terre"),
    Jalon("proche", "jalon_proche_t", _proche),
    Jalon("grande_station", "jalon_station_t",
          lambda u, v: any(s.contient_proprietaire(NOM_STATION) and s.compte("module") >= 5
                           for s in u.vaisseaux)),
    Jalon("colosse", "jalon_colosse_t",
          lambda u, v: any("orbite:Terre" in s.drapeaux and s.masse() > 40_000
                           for s in u.vaisseaux)),
    Jalon("noeud", "jalon_noeud_t", _drapeau("noeud")),
    Jalon("mercure", "jalon_mercure_t", _drapeau("pose:Mercure")),
    Jalon("venus", "jalon_venus_t", _drapeau("pose:Vénus")),
    Jalon("callisto", "jalon_callisto_t", _drapeau("pose:Callisto")),
    Jalon("retour_mars", "jalon_retour_mars_t", _pose_sur_terre_avec("pose:Mars")),
    Jalon("drapeau", "jalon_drapeau_t", lambda u, v: bool(u.drapeaux_sol)),
    Jalon("extraction", "jalon_forage_t",
          lambda u, v: any(d.startswith("extraction:")
                           for s in u.vaisseaux for d in s.drapeaux)),
    Jalon("roulage", "jalon_roulage_t", lambda u, v: reglages.STATS.get("roulage", 0) >= 1),
    Jalon("photo", "jalon_photo_t", lambda u, v: len(album.lister()) >= 1),
    Jalon("io", "jalon_io_t", _drapeau("pose:Io")),
    Jalon("europe", "jalon_europe_t", _drapeau("pose:Europe")),
    Jalon("ganymede", "jalon_ganymede_t", _drapeau("pose:Ganymède")),
    Jalon("pluton", "jalon_pluton_t", _drapeau("pose:Pluton")),
    Jalon("constellation", "jalon_constellation_t",
          lambda u, v: sum(1 for _ in _satellites(u)) >= 3),
    Jalon("trois_mondes", "jalon_trois_mondes_t",
          lambda u, v: v is not None and all("soi:" + n in v.drapeaux
                                             for n in ("Mercure", "Vénus", "Mars"))),
    Jalon("orbite_habitee", "jalon_orbite_habitee_t",
          lambda u, v: any("orbite:Terre" in s.drapeaux and s.equipage for s in u.vaisseaux)),
    Jalon("lune_habitee", "jalon_lune_habitee_t",
          lambda u, v: any(s.mode == "pose" and s.corps.nom == "Lune" and s.equipage
                           for s in u.vaisseaux)),
    Jalon("sauvetage", "jalon_sauvetage_t",
          lambda u, v: reglages.STATS.get("sauvetages", 0) >= 1),
    Jalon("relais", "jalon_relais_t",
          lambda u, v: any(mod_relais.est_relais(s) for s in u.vaisseaux)),
    Jalon("premiere_base", "jalon_base_t",
          lambda u, v: any(s.base and s.corps.nom != "Terre" for s in u.vaisseaux)),
    Jalon("recuperation", "jalon_recuperation_t",
          lambda u, v: reglages.STATS.get("recuperations", 0) >= 1),
    Jalon("premiere_station", "jalon_station_orbitale_t", lambda u, v: bool(u.stations)),
    Jalon("premier_asteroide", "jalon_asteroide_t", _drapeau_asteroide("soi:")),
]


def verifier(u):
    """Valide les jalons dont la condition est remplie (comme missions.verifier)."""
    if u.tutoriel:
        return                                  # ni missions ni jalons pendant un tutoriel
    for j in JALONS:
        if j.ident in reglages.JALONS_FAITS:
            continue
        try:
            obtenu = j.test(u, u.actif)
        except Exception:
            obtenu = False
        if obtenu:
            reglages.jalon_fait(j.ident)
            u.bruit("succes")
            u.dire(t("nouveau_jalon", titre=t(j.titre)), CYAN, 8)
