"""Shortcut choices shared by desktop adapters."""

from dataclasses import dataclass
from string import ascii_uppercase, digits


MODIFIERS = ("Ctrl+Alt", "Ctrl+Shift", "Alt+Shift", "Ctrl+Alt+Shift")
KEYS = tuple(ascii_uppercase + digits) + tuple(f"F{n}" for n in range(1, 12))


@dataclass(frozen=True)
class Shortcut:
    modifier: str
    key: str

    @classmethod
    def parse(cls, value: str | None):
        modifier, _, key = (value or "").rpartition("+")
        return cls(modifier, key) if modifier in MODIFIERS and key in KEYS else None

    def __str__(self):
        return f"{self.modifier}+{self.key}"
