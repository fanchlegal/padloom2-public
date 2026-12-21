class NotFoundError(Exception):
    def __init__(self, entity: str, entity_id: int | str) -> None:
        self.entity = entity
        self.entity_id = entity_id
        super().__init__(f"{entity} {entity_id} introuvable")


class BlockLibraryError(Exception):
    """Bloc bibliothèque invalide (code Python cassé, métadonnées manquantes,
    kind en collision) — cf. blocks/library.py et .dev/DECISIONS.md DEC-15."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class InvalidSequenceError(Exception):
    """Levée par le pack `sequences` (timeline incohérente). Déclarée ici tant que le noyau
    n'a pas de mécanisme pour qu'un pack déclare ses propres exceptions HTTP — cf. DEC-81."""


class InvalidEntityError(Exception):
    """`data` d'une entité refusé par le validateur de son pack. Le noyau ne sait pas ce qui est
    incohérent — il transporte le message du pack jusqu'à l'utilisateur (422)."""


class InvalidArchiveError(Exception):
    """Archive de projet illisible ou incohérente (cf. services/project_import.py)."""
