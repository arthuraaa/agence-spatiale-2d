# -*- coding: utf-8 -*-
"""
Le « punch » des moments forts : ce que l'écran de vol ajoute à un événement de la simulation
(séparation d'étage, largage, amarrage, pose, explosion) pour qu'on le voie ET qu'on le sente.

La simulation ne fait qu'une chose : déclarer l'événement et son palier (Univers.feedback,
qui remplit u.impacts). L'écran de vol l'applique ici, en une fois (Chocs.frapper) :

  palier   traumatisme   arrêt sur image   bouffées   en plus
  petit       0,20           —               6        le son suffit
  moyen       0,35         0,05 s            10        —
  fort        0,90         0,11 s             —        teinte plein écran, coup de zoom

- Secousse de caméra par « traumatisme » : il décroît en temps réel, et l'amplitude de la
  secousse est son carré. Un petit choc décale à peine l'image, un gros la secoue franchement,
  et tout retombe tout seul. La caméra (rendu.Camera) change ce traumatisme en décalage.
- Arrêt sur image : sur un gros choc, la simulation marque une pause de quelques centièmes de
  seconde. Un seul propriétaire (SceneVol.maj) et une seule échéance : deux chocs à quelques
  images d'écart ne se marchent pas dessus, et un petit choc n'y touche pas.
- Bouffées : gaz froid d'une séparation, étincelles d'un amarrage, poussière d'une pose.
  Elles vivent dans le repère TOURNANT de leur corps (longitude relative, rayon) : en
  coordonnées absolues, la planète (la Terre file à 3 km/s autour du Soleil, échelle 1/100)
  les laisserait derrière en trois images.

Tout vit en TEMPS RÉEL et revient TOUJOURS au repos : le temps réel est le `dt` que l'écran de
vol reçoit à chaque image, avant toute accélération du temps de simulation (ainsi un gel dure
toujours quelques images, à 60 images par seconde comme dans un test qui boucle à vide).
Rien d'ici n'est sauvegardé : ce sont des effets, pas des états de la partie (comme la fumée).

Accessibilité (reglages.SECOUSSES, reglages.FLASHS) : secousses fortes, réduites ou aucune ;
éclair blanc de l'explosion ou simple teinte, et jamais plus de trois éclairs par seconde
(WCAG 2.3.1). Tout réduit et le son coupé, un choc doit encore se lire.
"""
import random
from math import atan2, cos, hypot, sin, pi

from . import reglages

PALIERS = {
    #            traumatisme  arrêt (s)  bouffées
    "petit": {"trauma": 0.20, "arret": 0.00, "bouffees": 6},
    "moyen": {"trauma": 0.35, "arret": 0.05, "bouffees": 10},
    "fort":  {"trauma": 0.90, "arret": 0.11, "bouffees": 0},     # l'explosion a déjà ses débris
}
DECHEANCE = 1.4             # traumatisme perdu par seconde (temps réel) : retombe en ~0,7 s
MAX_BOUFFEES = 24           # plafond commun au gaz froid, aux étincelles et à la poussière
TASSEMENT_DUREE = 0.25      # s : le vaisseau se tasse à la pose, puis reprend sa forme
COUP_DUREE, COUP_ZOOM = 0.25, 0.03      # coup de zoom d'une explosion : 3 %, qui s'adoucit
FLASH_DUREE, TEINTE_DUREE = 0.05, 0.30  # éclair blanc (2 ou 3 images) ou teinte orange
BLANC_FLASH, ORANGE_TEINTE = (255, 250, 240), (255, 120, 40)
PORTEE = 5000.0             # m : plus loin du vaisseau piloté, un choc ne se voit pas
FACTEURS = {"fortes": 1.0, "reduites": 0.4, "aucune": 0.0}     # réglage « Secousses de caméra »
GAZ = (228, 230, 236)       # gaz froid d'une séparation
ETINCELLE = (255, 230, 150)  # contact d'amarrage
POUSSIERE = (170, 160, 146)  # poussière par défaut (sol de couleur inconnue)


def poussiere_de(couleur):
    """Couleur de la poussière que soulève une pose : celle du sol, éclaircie."""
    return tuple(int(k + (255 - k) * 0.3) for k in couleur[:3])


def au_sol(corps, centre, instant, x, y, vx=0.0, vy=0.0):
    """(longitude relative, rayon, vitesse tangentielle, vitesse radiale) d'un point et d'une
    vitesse absolus, vus dans le repère tournant du corps (celui du sol et de l'air). Une
    particule rangée ainsi suit le terrain ; `vx, vy` sont relatifs au sol, pas au Soleil."""
    dx, dy = x - centre[0], y - centre[1]
    rot = corps.angle_rotation(instant)
    c, s = cos(rot), sin(rot)
    lx, ly = dx * c + dy * s, -dx * s + dy * c          # on retire la rotation du corps
    r = hypot(lx, ly) or 1.0
    ux, uy = lx / r, ly / r                             # radial sortant, dans ce repère
    return atan2(ly, lx), r, -vx * uy + vy * ux, vx * ux + vy * uy


class Chocs:
    """L'unique propriétaire des effets d'impact d'un écran de vol."""

    def __init__(self):
        self.maintenant = 0.0             # temps réel cumulé par maj(dt), indépendant de u.t
        self.trauma = 0.0                 # 0 à 1 ; l'amplitude de la secousse est son carré
        self.arret_jusquau = 0.0          # échéance de l'arrêt sur image (temps réel) ; 0 = aucun
        self.teinte = 0.0                 # temps restant de la teinte plein écran (s)
        self.teinte_blanche = False       # éclair blanc (bref) ou teinte orange (plus longue)
        self.coup = 0.0                   # temps restant du coup de zoom (s)
        self.bouffees = []                # [(corps, lon, r, vit. tangentielle, vit. radiale,
                                         #   age, duree, taille, couleur)], repère tournant du corps
        self.flexions = {}                # id du vaisseau -> (échéance, amplitude du tassement)
        self.flashs = []                  # instants (temps réel) des éclairs blancs de la dernière seconde

    # ------------------------------------------------------------- les événements
    def frapper(self, palier, genre="", corps=None, lon=0.0, r=0.0, force=1.0, couleur=None,
                tassement=0.0, vaisseau=None):
        """Applique le paquet d'un palier (voir PALIERS). `corps`, `lon`, `r` : lieu du choc
        dans le repère tournant du corps ; `force` (0,5 à 1) atténue un choc un peu éloigné ;
        `couleur` teinte la poussière ; `vaisseau` (id) reçoit le tassement."""
        p = PALIERS[palier]
        facteur = FACTEURS[reglages.SECOUSSES]
        self.trauma = min(1.0, self.trauma + p["trauma"] * force * facteur)
        if p["arret"] > 0.0 and facteur > 0.0:
            self.arret_jusquau = max(self.arret_jusquau, self.maintenant + p["arret"])
        if palier == "fort":
            blanc = reglages.FLASHS and self._nb_flashs() < 3
            self.teinte = FLASH_DUREE if blanc else TEINTE_DUREE
            self.teinte_blanche = blanc
            if blanc:
                self.flashs.append(self.maintenant)
            self.coup = COUP_DUREE
        if vaisseau is not None and tassement > 0.0:
            self.flexions[vaisseau] = (self.maintenant + TASSEMENT_DUREE, tassement)
        for _ in range(int(round(p["bouffees"] * (0.5 + 0.5 * force)))):
            self._bouffee(genre, corps, lon, r, couleur)
        del self.bouffees[:-MAX_BOUFFEES]       # borné, quoi qu'il arrive

    def plancher(self, valeur):
        """Maintient le traumatisme au moins à `valeur` tant que la cause dure (rentrée, moteur)."""
        self.trauma = max(self.trauma, valeur * FACTEURS[reglages.SECOUSSES])

    def poussiere_moteur(self, corps, lon, r, couleur):
        """Une bouffée de poussière sous le jet, au pas de tir (appelé ~12 fois par seconde
        tant que le moteur pousse près du sol). Du décor, pas un choc : insensible au
        réglage « Secousses de caméra »."""
        self._bouffee("moteur", corps, lon, r, couleur)

    def _nb_flashs(self):
        limite = self.maintenant - 1.0
        self.flashs = [t for t in self.flashs if t > limite]
        return len(self.flashs)

    def _bouffee(self, genre, corps, lon, r, couleur):
        """Une bouffée : gaz froid, étincelle d'amarrage ou poussière du sol. `a` est l'angle
        de la vitesse par rapport à la verticale du lieu, dans le repère tournant du corps."""
        a = random.uniform(0.0, 2.0 * pi)
        if genre == "amarrage":
            v, duree, taille, coul = random.uniform(30.0, 45.0), 0.22, 0.35, ETINCELLE
        elif genre == "pose":                   # chassée sur les côtés et vers le haut
            v, duree, taille, coul = random.uniform(6.0, 16.0), 1.0, random.uniform(1.4, 2.4), \
                couleur or POUSSIERE
            a = random.choice((-1.0, 1.0)) * random.uniform(0.6, 1.4)
        elif genre == "parachute":
            v, duree, taille, coul = random.uniform(4.0, 9.0), 0.3, 0.6, GAZ
        elif genre == "moteur":                 # jet au pas de tir : soufflé sur les côtés
            v, duree, taille, coul = random.uniform(12.0, 30.0), 0.9, random.uniform(1.2, 2.2), \
                couleur or POUSSIERE
            a = random.choice((-1.0, 1.0)) * random.uniform(0.9, 1.5)
        elif genre == "largage":                # les boosters : un gros nuage
            v, duree, taille, coul = random.uniform(14.0, 28.0), 0.6, 2.0, GAZ
        else:                                   # séparation, désamarrage : gaz froid
            v, duree, taille, coul = random.uniform(10.0, 22.0), 0.5, 1.4, GAZ
        self.bouffees.append((corps, lon, r, v * sin(a), v * cos(a), 0.0, duree, taille, coul))

    # ------------------------------------------------------------- chaque image
    def maj(self, dt):
        """Avance l'horloge réelle d'une image, fait décroître le traumatisme et vieillir les
        effets. `dt` est le temps réel de l'image, même quand la simulation est figée."""
        self.maintenant += dt
        self.trauma = max(0.0, self.trauma - DECHEANCE * dt)
        if self.arret_jusquau and self.maintenant >= self.arret_jusquau:
            self.arret_jusquau = 0.0
        self.teinte = max(0.0, self.teinte - dt)
        self.coup = max(0.0, self.coup - dt)
        if self.bouffees:
            vives = []
            for corps, lon, r, vt, vr, age, duree, taille, coul in self.bouffees:
                age += dt
                if age < duree:
                    frein = 1.0 - 2.0 * min(dt, 0.1)
                    vives.append((corps, lon + vt * dt / max(r, 1.0), r + vr * dt, vt * frein, vr * frein,
                                  age, duree, taille, coul))
            self.bouffees = vives
        if self.flexions:
            now = self.maintenant
            for cle in [k for k, (echeance, _) in self.flexions.items() if echeance <= now]:
                del self.flexions[cle]

    def en_arret(self):
        """Vrai pendant un arrêt sur image : la simulation attend, le reste continue."""
        return self.maintenant < self.arret_jusquau

    def au_repos(self):
        """Vrai quand plus aucun effet n'est en cours (la vue est exactement à sa place)."""
        return (self.trauma <= 0.0 and self.arret_jusquau == 0.0 and self.teinte <= 0.0
                and self.coup <= 0.0 and not self.bouffees and not self.flexions)

    def echelle(self):
        """Coup de zoom : 1,03 au moment de l'explosion, revenu à 1,00 en s'adoucissant."""
        if self.coup <= 0.0:
            return 1.0
        k = self.coup / COUP_DUREE
        return 1.0 + COUP_ZOOM * FACTEURS[reglages.SECOUSSES] * k * k

    def flexion(self, v):
        """(facteur le long de l'axe, facteur en largeur) du dessin d'un vaisseau qui se tasse."""
        e = self.flexions.get(v.id)
        if e is None:
            return (1.0, 1.0)
        k = max(0.0, (e[0] - self.maintenant) / TASSEMENT_DUREE)
        return (1.0 - e[1] * k, 1.0 + 0.5 * e[1] * k)

    def voile(self):
        """((r, g, b), alpha) de la teinte plein écran, ou None."""
        if self.teinte <= 0.0:
            return None
        if self.teinte_blanche:
            return BLANC_FLASH, int(200 * self.teinte / FLASH_DUREE)
        return ORANGE_TEINTE, int(80 * self.teinte / TEINTE_DUREE)
