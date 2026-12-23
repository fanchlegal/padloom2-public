"""Les projecteurs que les vues d'exemple se partagent.

L'Art-Net vise cet ordinateur même : une installation neuve n'envoie rien sur le réseau, et le
simulateur lumière reçoit quand même les niveaux.
"""

from dataclasses import dataclass

from .projet import Projet

_COULEUR = {"dimmer": 0, "red": 1, "green": 2, "blue": 3}

Patch = tuple[int, int, dict[str, int]]  # identifiant du projecteur, canal de base, ses rôles


@dataclass
class Materiel:
    projet: Projet
    artnet: int
    projecteurs: dict[str, Patch]
    # À part : elle a pan et tilt, qu'aucune mémoire ne doit bouger sans le dire.
    lyre: Patch
    # Les six projecteurs à LED du concert, de jardin à cour.
    pars: dict[str, Patch]

    def _patch(self, name: str) -> Patch:
        return self.lyre if name == "Lyre" else (self.projecteurs | self.pars)[name]

    def id(self, name: str) -> int:
        return self._patch(name)[0]

    def canal(self, name: str) -> int:
        return self._patch(name)[1]

    def par(self, numero: int) -> int:
        return self.id(f"Par {numero}")

    def memoire_partielle(self, name: str, reglages: dict[str, dict[str, int]]) -> int:
        """Une mémoire qui ne touche que les rôles cités : le reste de la lumière ne bouge pas."""
        entries = []
        for projecteur, roles in reglages.items():
            _, base, offsets = self._patch(projecteur)
            for role, value in roles.items():
                entries.append({"device_id": self.artnet, "channel": base + offsets[role], "value": value})
        return self.projet.entity("scene", name, entries=entries)

    def memoire(self, name: str, **niveaux: int | tuple[int, int, int, int]) -> int:
        """Une mémoire complète : tout projecteur non cité y est éteint. Un niveau, ou
        (intensité, rouge, vert, bleu). Les noms s'écrivent avec `_` pour l'espace."""
        entries = []
        for projecteur, (_, base, roles) in (self.projecteurs | self.pars).items():
            value = niveaux.pop(projecteur.lower().replace(" ", "_"), 0)
            values = value if isinstance(value, tuple) else (value,)
            for role, offset in roles.items():
                level = values[offset] if offset < len(values) else 0
                entries.append({"device_id": self.artnet, "channel": base + offset, "value": level})
        entries.append({"device_id": self.artnet, "channel": self.lyre[1], "value": 0})
        if niveaux:
            raise ValueError(f"Projecteurs inconnus : {sorted(niveaux)}")
        return self.projet.entity("scene", name, entries=entries)


def build(projet: Projet) -> Materiel:
    artnet = projet.device("Lumière (exemple)", "dmx_artnet", host="127.0.0.1", universe=0)

    def projecteur(name: str, base: int, roles: dict[str, int], category: str) -> Patch:
        data = {"device_id": artnet, "base_channel": base, "roles": roles, "category": category}
        return projet.entity("fixture", name, **data), base, roles

    projecteurs = {}
    for name, base, roles, category in [
        ("Face jardin", 1, {"dimmer": 0}, "Face"),
        ("Face cour", 2, {"dimmer": 0}, "Face"),
        ("Douche", 3, {"dimmer": 0}, "Douche"),
        ("Contre jardin", 11, _COULEUR, "Contre"),
        ("Contre cour", 21, _COULEUR, "Contre"),
    ]:
        projecteurs[name] = projecteur(name, base, roles, category)
    lyre = projecteur("Lyre", 41, {**_COULEUR, "pan": 4, "tilt": 5}, "Lyre")
    pars = {f"Par {n}": projecteur(f"Par {n}", 41 + 10 * n, _COULEUR, "Par LED") for n in range(1, 7)}
    return Materiel(projet, artnet, projecteurs, lyre, pars)
