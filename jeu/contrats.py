# -*- coding: utf-8 -*-
"""
Contrats procéduraux : des missions d'appoint générées aléatoirement, en plus
des missions fixes de la carrière. Le hangar propose deux offres ; le joueur
en accepte une (une seule à la fois), et le contrat se remplit dès qu'un
vaisseau — n'importe lequel — gagne le drapeau visé (soi:, orbite:, pose:,
roulage:), exactement comme pour les jalons. Les géantes gazeuses ne donnent
jamais d'offre de posé ni de roulage : pas de surface.
"""
import random
from .constantes import CONTRATS_BASE, CONTRATS_NB, CONTRATS_DELAI, VERT
from .textes import t

# type → (préfixe du drapeau, multiplicateur de prime, clé du titre)
TYPES = {
    "survol":  ("soi:",     1.0, "Survoler {corps}"),
    "orbite":  ("orbite:",  2.5, "Orbite de {corps}"),
    "pose":    ("pose:",    4.0, "Posé sur {corps}"),
    "roulage": ("roulage:", 4.0, "Rouler sur {corps}"),
}

# difficulté du corps (multiplicateur de prime) : plus loin = plus cher
DIFFICULTE = {"Terre": 1, "Lune": 3, "Mars": 5, "Mercure": 7, "Europe": 7, "Ganymède": 8,
              "Titan": 8, "Io": 9, "Callisto": 9, "Pluton": 10, "Jupiter": 10,
              "Saturne": 11, "Uranus": 12, "Neptune": 13}


def titre(c):
    """« Posé sur la Lune » : titre traduit de l'offre ou du contrat actif."""
    return t(TYPES[c["type"]][2], corps=t(c["corps"]))


def _drapeau(c):
    return TYPES[c["type"]][0] + c["corps"]


def _prime(type, corps):
    mult = TYPES[type][1]
    if corps == "Terre" and type in ("pose", "roulage"):
        mult = 1.5                       # se poser sur Terre est trivial : prime d'appoint, pas un défi
    return int(round(CONTRATS_BASE * DIFFICULTE[corps] * mult / 500.0)) * 500


def _vivier(u):
    """Toutes les combinaisons (type, corps) possibles et non déjà prises."""
    prises = ({tuple(x) for x in u.contrats_faits}
              | {(c["type"], c["corps"]) for c in u.contrats_offres})
    if u.contrat_actif:
        prises.add((u.contrat_actif["type"], u.contrat_actif["corps"]))
    possibilities = []
    for type in TYPES:
        for corps in DIFFICULTE:
            if corps not in u.par_nom:
                continue
            if type in ("pose", "roulage") and u.par_nom[corps].gazeux:
                continue
            if (type, corps) not in prises \
                    and not any(TYPES[type][0] + corps in v.drapeaux for v in u.vaisseaux):
                # déjà réalisé par un vaisseau en vol : pas une offre (elle serait remplie d'emblée)
                possibilities.append((type, corps))
    if not possibilities:                            # tout a été fait : l'historique repart à zéro
        u.contrats_faits = []
        return _vivier(u)
    return possibilities


def renouveler(u):
    """Deux nouvelles offres prises au hasard dans le vivier."""
    u.contrats_offres = [{"type": type, "corps": corps, "prime": _prime(type, corps)}
                         for type, corps in random.sample(_vivier(u), CONTRATS_NB)]


def gerer(u):
    """Périodique : première génération dès l'arrivée au hangar, puis vivier
    frais quand les offres partent ou tous les CONTRATS_DELAI de jeu."""
    if u.tutoriel:
        return
    if u.contrats_renouv is None:                    # tout début de partie (ou vieille sauvegarde)
        u.contrats_renouv = u.t + CONTRATS_DELAI
        renouveler(u)
    elif not u.contrats_offres or u.t >= u.contrats_renouv:
        u.contrats_renouv = max(u.contrats_renouv, u.t) + CONTRATS_DELAI
        renouveler(u)


def accepter(u, k):
    """Prend l'offre k comme contrat actif (une seule mission d'appoint à la fois)."""
    if u.contrat_actif is not None or k >= len(u.contrats_offres):
        return False
    u.contrat_actif = u.contrats_offres.pop(k)
    return True


def abandonner(u):
    """Rend le contrat actif (l'offre est perdue, le vivier se renouvellera)."""
    if u.contrat_actif is None:
        return False
    u.contrat_actif = None
    return True


def verifier(u):
    """Un vaisseau quelconque porte le drapeau visé : contrat rempli et prime versée."""
    c = u.contrat_actif
    if c is None:
        return
    if any(_drapeau(c) in v.drapeaux for v in u.vaisseaux):
        u.contrat_actif = None
        u.contrats_faits.append([c["type"], c["corps"]])
        u.stat("contrats")
        if not u.bac_a_sable:
            u.fonds += c["prime"]
            u.dire(t("Contrat rempli : {titre}  (+{prime})", titre=titre(c),
                    prime=format(int(c["prime"]), ",").replace(",", " ")), VERT, 8)
        else:
            u.dire(t("Contrat rempli : {titre}", titre=titre(c)), VERT, 8)
        u.bruit("succes")
