# -*- coding: utf-8 -*-
"""
Équipage et sauvetage.

La partie garde une réserve d'astronautes : ils embarquent au lancement (dans les
places des capsules et modules habitat), reviennent à la récupération, et sont
perdus définitivement si leur vaisseau est détruit. Au hangar, on peut recruter.

Quand la mission Amarrage est faite, une capsule étrangère en détresse apparaît
de temps en temps en orbite de la Terre : s'approcher à moins de 50 m avec une
place libre et évacuer l'astronaute rapporte une prime (voir Univers.evacuer).
"""
import random
from math import cos, sin, sqrt
from .constantes import (RECRUTEMENT_PRIX, SAUVETAGE_DELAI,
                         SAUVETAGE_PRIME_MIN, SAUVETAGE_PRIME_MAX,
                         VERT, JAUNE)
from .textes import t
from .vaisseau import construire

# Prénoms disponibles (la partie ne réutilise jamais le nom d'un astronaute perdu)
NOMS = ["Arthur", "Zia", "Léon", "Ondine", "Nadia", "Yuri", "Val", "Kim", "Maël",
        "Sofia", "Pierre", "Aya", "Hugo", "Lena", "Tarek", "Rose", "Ivan", "Maya",
        "Nils", "Zoé", "Basil", "Clio", "Emil", "Farah", "Gauthier", "Helia"]

# Astronautes étrangers embarqués dans les capsules en détresse (hors réserve)
VOISINS = ["Dimitri", "Buzz", "Anouk", "Reda", "Jun"]

RESERVE_DEPART = NOMS[:4]        # la partie commence avec ces quatre astronautes


def embarquer(u, v):
    """Au lancement : la réserve remplit les places libres du vaisseau."""
    n = min(max(0, v.places() - len(v.equipage)), len(u.reserve))
    if n:
        qui = u.reserve[:n]
        del u.reserve[:n]
        v.equipage = v.equipage + qui
        if n == 1:
            u.dire(t("{nom} a embarqué", nom=qui[0]), VERT, 5)
        else:
            u.dire(t("{n} astronautes ont embarqué", n=n), VERT, 5)


def rendre(u, v):
    """À la récupération : tout l'équipage revient dans la réserve."""
    if v.equipage:
        u.reserve.extend(v.equipage)
        v.equipage = []


def recruter(u):
    """Ajoute un astronaute à la réserve (20 000 F en carrière, gratuit en bac à sable)."""
    if not u.bac_a_sable:
        if u.fonds < RECRUTEMENT_PRIX:
            return False
        u.fonds -= RECRUTEMENT_PRIX
    prises = set(u.reserve) | set(u.perdus)
    for v in u.vaisseaux:
        prises.update(v.equipage)
    nom = next((n for n in NOMS if n not in prises), None)
    if nom is None:                              # tous les noms sont déjà pris
        if not u.bac_a_sable:
            u.fonds += RECRUTEMENT_PRIX
        return False
    u.reserve.append(nom)
    return True


def gerer(u):
    """Périodiquement : crée une capsule en détresse quand il n'y en a plus.
    Les sauvetages n'arrivent qu'après la mission Amarrage (rendez-vous maîtrisé),
    et à intervalles réguliers (SAUVETAGE_DELAI entre deux)."""
    if "amarrage" not in u.missions_faites or u.tutoriel:
        return
    if u.sauvetage is None:                      # première capsule : même délai que les autres
        u.sauvetage = {"prochain": u.t + SAUVETAGE_DELAI}
    elif "prochain" in u.sauvetage and u.t >= u.sauvetage["prochain"]:
        _creer_detresse(u)


def _creer_detresse(u):
    """Fabrique la capsule en détresse (orbite circulaire de la Terre) et le contrat."""
    nom_vaisseau = u.nom_unique(t("S.O.S."))
    v = construire(nom_vaisseau, ["capsule", "reservoir_m"], u.terre)
    for p in v.pieces:                           # réservoirs vides : plus rien ne marche
        p.carburant = 0.0
        p.mono = 0.0
    v.equipage = [random.choice(VOISINS)]
    alt = random.uniform(150_000.0, 350_000.0)   # orbite basse de la Terre
    ang = random.uniform(0.0, 6.283185307179586)
    vit = sqrt(u.terre.mu / (u.terre.R + alt))
    u.vaisseaux.append(v)
    u._mettre_sur_rails(v, ((u.terre.R + alt) * cos(ang), (u.terre.R + alt) * sin(ang),
                            -vit * sin(ang), vit * cos(ang)))
    prime = min(SAUVETAGE_PRIME_MAX, SAUVETAGE_PRIME_MIN + int(alt / 1000) * 40)
    u.sauvetage = {"nom": nom_vaisseau, "prime": prime}
    u.dire(t("{nom} en détresse : évacuez l'astronaute (+{prime})",
             nom=nom_vaisseau, prime=format_prime(prime)), JAUNE, 8)


def format_prime(prime):
    """« 12 800 » : les espaces comme séparateur de milliers (comme missions.verifier)."""
    return format(int(prime), ",").replace(",", " ")
