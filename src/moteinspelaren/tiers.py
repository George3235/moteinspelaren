"""Performance tiers (Lätt, Mellan, Stark) and how one is suggested for a computer."""

from enum import StrEnum

GIB = 1024**3


class Tier(StrEnum):
    LATT = "latt"
    MELLAN = "mellan"
    STARK = "stark"

    @property
    def label(self) -> str:
        return {"latt": "Lätt", "mellan": "Mellan", "stark": "Stark"}[self.value]


# A "16 GB" computer reports a little less than 16 GiB, so the RAM limit is 15 GiB.
STARK_MIN_VRAM = 10 * GIB
MELLAN_MIN_VRAM = 6 * GIB
MELLAN_MIN_RAM = 15 * GIB


def suggest_tier(ram_bytes: int, vram_bytes: int) -> Tier:
    if vram_bytes >= STARK_MIN_VRAM:
        return Tier.STARK
    if vram_bytes >= MELLAN_MIN_VRAM or ram_bytes >= MELLAN_MIN_RAM:
        return Tier.MELLAN
    return Tier.LATT
