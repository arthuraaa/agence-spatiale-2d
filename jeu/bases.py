# -*- coding: utf-8 -*-
"""Bases permanentes : un vaisseau posé hors de la Terre peut être déclaré comme base
(entrée « Fondre en base » du menu pause, vol.py). La base devient un point d'appui :
affichée « · Base » sur le tableau de bord, elle relaie les sondes si elle porte une
antenne (voir relais.py). Le drapeau suit le vaisseau dans la sauvegarde."""
from .constantes import VERT
from .textes import t


def peut_declarer(u, v):
    """Vrai si ce vaisseau peut devenir une base : posé hors de la Terre, pas déjà base."""
    return (not u.tutoriel and v is not None and not v.detruit and not v.base
            and v.mode == "pose" and v.corps is not None and v.corps.nom != "Terre")


def declarer(u, v):
    """Déclare le vaisseau posé comme base permanente. False si ce n'est pas permis."""
    if not peut_declarer(u, v):
        return False
    v.base = True
    u.dire(t("base_creee", nom=v.nom, corps=t(v.corps.nom)), VERT, 6)
    u.stat("bases")
    u.bruit("succes")
    return True
