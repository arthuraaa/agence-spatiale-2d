# -*- coding: utf-8 -*-
"""Sauvegarde / chargement de la partie au format JSON."""
import json
import os
from .pieces import Piece
from .vaisseau import Vaisseau
from .corps import Corps
from .manoeuvre import Manoeuvre
from . import pilote as mod_pilote
from . import equipage as mod_equipage
from . import energie as mod_energie

_DOSSIER_JEU = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def chemin_sauvegarde():
    """À côté du jeu si le dossier est accessible en écriture, sinon dans le dossier utilisateur."""
    prive = os.environ.get("ANDROID_PRIVATE")            # APK Android : dossier privé de l'appli
    if prive and os.access(prive, os.W_OK):
        return os.path.join(prive, "sauvegarde.json")
    if os.access(_DOSSIER_JEU, os.W_OK):
        return os.path.join(_DOSSIER_JEU, "sauvegarde.json")
    return os.path.join(os.path.expanduser("~"), "agence_spatiale_2d.json")


def vaisseau_vers_dict(u, v):
    return {
        "nom": v.nom, "corps": v.corps.nom, "mode": v.mode, "etat": list(u.etat(v)),
        "angle": v.angle, "omega": v.omega, "longitude": v.longitude, "gaz": v.gaz,
        "sas": v.sas, "rcs": v.rcs, "ref": v.ref_vitesse, "ref_auto": v.ref_auto,
        "drapeaux": sorted(v.drapeaux),
        "vitesse_sol": v.vitesse_sol, "roulages": dict(v.roulages),
        "noeud": v.noeud.vers_dict() if v.noeud is not None else None,
        "pieces": [p.vers_dict() for p in v.pieces],
        "racine": next((i for i, p in enumerate(v.pieces) if p is v.racine), -1),
        # séparation récente : l'index de l'autre vaisseau (le lien anti-recollage est refait au chargement)
        "separe_de": next((i for i, w in enumerate(u.vaisseaux) if w.id == v.separe_de), None),
        "equipage": list(v.equipage),
        "base": v.base,
        "energie": v.energie,
    }


def univers_vers_dict(u):
    cible = None
    if isinstance(u.cible, Corps):
        cible = {"corps": u.cible.nom}
    elif u.cible in u.vaisseaux:
        cible = {"vaisseau": u.vaisseaux.index(u.cible)}
    return {
        "version": 1, "t": u.t, "bac_a_sable": u.bac_a_sable, "fonds": u.fonds,
        "missions": sorted(u.missions_faites),
        "vaisseaux": [vaisseau_vers_dict(u, v) for v in u.vaisseaux],
        "actif": u.vaisseaux.index(u.actif) if u.actif in u.vaisseaux else -1,
        "cible": cible,
        "triche": dict(u.triche),
        "drapeaux_sol": list(u.drapeaux_sol),
        "astronautes": list(u.reserve),
        "astronautes_perdus": list(u.perdus),
        "sauvetage": dict(u.sauvetage) if u.sauvetage else None,
        "contrats_offres": list(u.contrats_offres),
        "contrat_actif": dict(u.contrat_actif) if u.contrat_actif else None,
        "contrats_renouv": u.contrats_renouv,
        "contrats_faits": [list(x) for x in u.contrats_faits],
        "stations": sorted(u.stations),
        "releve": dict(u.releve) if u.releve else None,
        # le pilote automatique suit la partie : il reprendra où il en était au chargement
        "pilote": mod_pilote.programme_vers_dict(u.pilote) if u.pilote is not None else None,
    }


def dict_vers_univers(d):
    from .univers import Univers
    u = Univers(d.get("bac_a_sable", False), avec_station=False)
    u.t = d["t"]
    u.fonds = d.get("fonds", u.fonds)
    u.missions_faites = set(d.get("missions", []))
    u.triche = dict(d.get("triche", {}))
    u.drapeaux_sol = list(d.get("drapeaux_sol", []))
    # vieilles sauvegardes : réserve de départ, aucun astronaute perdu ni contrat en cours
    u.reserve = list(d.get("astronautes", mod_equipage.RESERVE_DEPART))
    u.perdus = list(d.get("astronautes_perdus", []))
    u.sauvetage = dict(d.get("sauvetage") or None) if d.get("sauvetage") else None
    if u.sauvetage and "nom" in u.sauvetage:         # la capsule du contrat doit exister
        if all(v["nom"] != u.sauvetage["nom"] for v in d["vaisseaux"]):
            u.sauvetage = None
    # vieilles sauvegardes : aucune offre ni contrat procédural, le vivier se régénère seul
    u.contrats_offres = [dict(c) for c in d.get("contrats_offres", [])]
    u.contrat_actif = dict(d.get("contrat_actif") or {}) or None
    u.contrats_renouv = d.get("contrats_renouv")
    u.contrats_faits = [list(x) for x in d.get("contrats_faits", [])]
    # vieilles sauvegardes : aucune station déclarée, aucune relève en cours
    u.stations = set(x for x in d.get("stations", []) if isinstance(x, str))
    u.releve = dict(d.get("releve") or {}) or None
    sur_rails = []
    for dv in d["vaisseaux"]:
        pieces = [Piece.depuis_dict(x) for x in dv["pieces"]]
        v = Vaisseau(dv["nom"], pieces, u.par_nom[dv["corps"]])
        i = dv.get("racine", -1)
        v.racine = pieces[i] if 0 <= i < len(pieces) else None
        v.angle, v.omega = dv["angle"], dv.get("omega", 0.0)
        v.longitude, v.gaz = dv.get("longitude", 0.0), dv.get("gaz", 0.0)
        v.sas, v.rcs = dv.get("sas", "stab"), dv.get("rcs", False)
        v.ref_vitesse = dv.get("ref", "orbite")
        v.ref_auto = dv.get("ref_auto", None)    # vieilles sauvegardes : recalcul automatique
        v.drapeaux = set(dv.get("drapeaux", []))
        if not any(p.occupants for p in v._pieces_toutes()):
            # vieille sauvegarde : une liste plate, que l'on range dans les pièces habitables
            v.equipage = list(dv.get("equipage", []))
        v.base = dv.get("base", False)          # vieilles sauvegardes : aucun vaisseau n'était une base
        v.energie = min(mod_energie.capacite(v),           # vieilles sauvegardes : batterie pleine
                        max(0.0, dv.get("energie", mod_energie.capacite(v))))
        v.vitesse_sol = dv.get("vitesse_sol", 0.0)
        v.roulages = dict(dv.get("roulages", {}))
        if dv.get("noeud"):
            v.noeud = Manoeuvre.depuis_dict(dv["noeud"])
        if dv["mode"] == "pose":
            v.mode = "pose"
        else:
            v.x, v.y, v.vx, v.vy = dv["etat"]
            v.mode = "physique"
            if dv["mode"] == "rails":
                sur_rails.append(v)
        u.vaisseaux.append(v)
    for v, dv in zip(u.vaisseaux, d["vaisseaux"]):    # liens de séparation récente (ids refaits à neuf)
        i = dv.get("separe_de")
        if isinstance(i, int) and 0 <= i < len(u.vaisseaux) and u.vaisseaux[i] is not v:
            v.separe_de = u.vaisseaux[i].id
    i = d.get("actif", -1)
    u.actif = u.vaisseaux[i] if 0 <= i < len(u.vaisseaux) else None
    for v in sur_rails:
        u._mettre_sur_rails(v)
    u.recalculer_plan()
    c = d.get("cible")
    if c:
        if "corps" in c:
            u.cible = u.par_nom.get(c["corps"])
        elif 0 <= c.get("vaisseau", -1) < len(u.vaisseaux):
            u.cible = u.vaisseaux[c["vaisseau"]]
    dp = d.get("pilote")                             # absent des vieilles sauvegardes
    if dp:
        u.pilote = mod_pilote.programme_depuis_dict(dp, u)
    return u


def sauvegarder(u, chemin=None):
    if getattr(u, "tutoriel", None):                  # un tutoriel ne remplace jamais la vraie partie
        return None
    chemin = chemin or chemin_sauvegarde()
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(univers_vers_dict(u), f, ensure_ascii=False, indent=1)
    return chemin


def charger(chemin=None):
    chemin = chemin or chemin_sauvegarde()
    with open(chemin, "r", encoding="utf-8") as f:
        donnees = json.load(f)
    try:
        return dict_vers_univers(donnees)
    except TypeError:                                 # sauvegarde fausse (types inattendus) :
        raise ValueError("sauvegarde illisible")      # même refus propre qu'un JSON cassé


def sauvegarde_existe():
    return os.path.exists(chemin_sauvegarde())
