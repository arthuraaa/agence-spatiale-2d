# -*- coding: utf-8 -*-
"""Contrats procéduraux : offres générées au hangar, acceptation, abandon,
complétion via les drapeaux de n'importe quel vaisseau, primes, exclusion des
combinaisons déjà accomplies, sauvegarde compatible avec les vieilles parties.

    python tests/test_contrats.py
"""
import os
import sys
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from jeu.univers import Univers
from jeu.vaisseau import construire
from jeu import contrats, sauvegarde

GAZEUX = ("Jupiter", "Saturne", "Uranus", "Neptune")


def test_offres():
    """Au premier appel, deux offres cohérentes apparaissent ; elles ne sont
    remplacées qu'au bout du délai."""
    u = Univers(bac_a_sable=True, avec_station=False)
    assert u.contrats_offres == [] and u.contrat_actif is None
    contrats.gerer(u)
    assert len(u.contrats_offres) == contrats.CONTRATS_NB, u.contrats_offres
    for c in u.contrats_offres:
        assert c["type"] in contrats.TYPES and c["corps"] in contrats.DIFFICULTE, c
        assert c["prime"] > 0, c
        if c["type"] in ("pose", "roulage"):
            assert c["corps"] not in GAZEUX, "pas de posé sur une géante gazeuse"
    paires = {(c["type"], c["corps"]) for c in u.contrats_offres}
    assert len(paires) == len(u.contrats_offres), "pas de doublon d'offre"
    t0, premieres = u.contrats_renouv, list(u.contrats_offres)
    contrats.gerer(u)                                   # rien n'a expiré : offres intactes
    assert u.contrats_offres == premieres and u.contrats_renouv == t0
    u.t = t0 + 1.0                                      # délai passé : le vivier change
    contrats.gerer(u)
    assert u.contrats_renouv > t0
    assert all(c["prime"] > 0 for c in u.contrats_offres)


def test_acceptation_et_abandon():
    """Accepter retire l'offre et remplit le contrat actif ; un seul à la fois."""
    u = Univers(bac_a_sable=True, avec_station=False)
    contrats.gerer(u)
    offre = u.contrats_offres[0]
    assert contrats.accepter(u, 0) is True
    assert u.contrat_actif == offre and len(u.contrats_offres) == contrats.CONTRATS_NB - 1
    assert contrats.accepter(u, 0) is False             # déjà un contrat actif
    contrats.abandonner(u)
    assert u.contrat_actif is None
    assert contrats.abandonner(u) is False              # rien à abandonner


def test_completion_et_primes():
    """Le contrat se remplit sur n'importe quel vaisseau ; la prime tombe en
    carrière, pas en bac à sable ; la combinaison devient interdite."""
    u = Univers(bac_a_sable=False, avec_station=False)
    v = construire("Sonde", ["sonde"], u.par_nom["Lune"])
    u.vaisseaux.append(v)                               # PAS le vaisseau actif
    for type in ("survol", "orbite", "pose", "roulage"):
        u.contrat_actif = {"type": type, "corps": "Lune", "prime": 9_000}
        v.drapeaux.add(contrats.TYPES[type][0] + "Lune")
        contrats.verifier(u)
        assert u.contrat_actif is None, type
        v.drapeaux.clear()
    # précisément sur un cas : fonds, faits, absence de doublon
    u.contrats_faits = []
    u.contrat_actif = {"type": "pose", "corps": "Lune", "prime": 9_000}
    v.drapeaux.add("pose:Lune")
    f0 = u.fonds
    contrats.verifier(u)
    assert abs(u.fonds - f0 - 9_000) < 1e-9, u.fonds
    assert u.contrat_actif is None
    assert ["pose", "Lune"] in [list(x) for x in u.contrats_faits]
    # en bac à sable : complété mais rien n'est versé
    u.bac_a_sable = True
    u.contrat_actif = {"type": "pose", "corps": "Lune", "prime": 9_000}
    f0 = u.fonds
    contrats.verifier(u)
    assert u.fonds == f0 and u.contrat_actif is None


def test_vivier_sans_gazeux():
    """Jamais d'offre de posé ni de roulage sur une géante gazeuse, ni de
    combinaison déjà accomplie ; à l'épuisement du vivier, l'historique repart."""
    u = Univers(bac_a_sable=True, avec_station=False)
    for _ in range(60):
        contrats.renouveler(u)
        for c in u.contrats_offres:
            if c["type"] in ("pose", "roulage"):
                assert c["corps"] not in GAZEUX, c
        if u.contrats_faits:                            # vivier vidé : tout repart
            contrats.renouveler(u)
            assert not (set(map(tuple, u.contrats_faits)) &
                        {(c["type"], c["corps"]) for c in u.contrats_offres}), u.contrats_faits
            break


def test_exclusions():
    """Les offres n'incluent ni la combinaison en cours, ni une déjà faite."""
    u = Univers(bac_a_sable=True, avec_station=False)
    u.contrats_faits = [["survol", "Terre"], ["pose", "Lune"]]
    u.contrat_actif = {"type": "orbite", "corps": "Mars", "prime": 1}
    contrats.renouveler(u)
    faites = {tuple(x) for x in u.contrats_faits} | {("orbite", "Mars")}
    for c in u.contrats_offres:
        assert (c["type"], c["corps"]) not in faites, c


def test_tutoriel_et_titres():
    """Rien pendant un tutoriel ; les titres parlent du bon corps."""
    u = Univers(bac_a_sable=True, avec_station=False)
    u.tutoriel = True
    contrats.gerer(u)
    assert u.contrats_offres == [] and u.contrats_renouv is None
    u.tutoriel = False
    titre = contrats.titre({"type": "pose", "corps": "Lune"})
    assert "Lune" in titre and titre != contrats.titre({"type": "orbite", "corps": "Lune"})


def test_sauvegarde():
    """Offres, contrat actif, échéance et historiques survivent ; les vieilles
    sauvegardes (sans champ) démarrent avec des offres neuves."""
    u = Univers(bac_a_sable=True, avec_station=False)
    contrats.gerer(u)
    contrats.accepter(u, 0)
    d = sauvegarde.univers_vers_dict(u)
    assert d["contrats_offres"] == u.contrats_offres
    assert d["contrat_actif"] == u.contrat_actif
    u2 = sauvegarde.dict_vers_univers(d)
    assert u2.contrats_offres == u.contrats_offres and u2.contrat_actif == u.contrat_actif
    assert u2.contrats_renouv == u.contrats_renouv
    assert [list(x) for x in u2.contrats_faits] == [list(x) for x in u.contrats_faits]
    u3 = sauvegarde.dict_vers_univers(dict(d))
    u3.contrats_offres, u3.contrat_actif = [], None
    d3 = sauvegarde.univers_vers_dict(u3)
    del d3["contrats_offres"], d3["contrat_actif"], d3["contrats_renouv"], d3["contrats_faits"]
    u4 = sauvegarde.dict_vers_univers(d3)
    assert u4.contrat_actif is None and u4.contrats_faits == []
    contrats.gerer(u4)                                  # vieille sauvegarde : les offres arrivent
    assert len(u4.contrats_offres) == contrats.CONTRATS_NB


if __name__ == "__main__":
    test_offres()
    test_acceptation_et_abandon()
    test_completion_et_primes()
    test_vivier_sans_gazeux()
    test_exclusions()
    test_tutoriel_et_titres()
    test_sauvegarde()
    print("--- contrats : OK")
