"""Kontrollierter Build-Abbruch (NFR-005)."""


class BuildError(Exception):
    """Fehler, der den Build-Schritt mit klarer Meldung beendet."""
