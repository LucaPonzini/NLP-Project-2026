"""Rulesets (experimental conditions).

R0: original cards, original rules.
RA: invented cards with neutral names, original rules.
RB: original cards, counterfactual rule: only masters can capture.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .cards import INVENTED_CARDS, ORIGINAL_CARDS, Offset


@dataclass(frozen=True)
class Ruleset:
    name: str
    cards: dict[str, tuple[Offset, ...]] = field(compare=False)
    students_can_capture: bool = True
    description: str = ""

    def deal(self, rng: random.Random) -> list[str]:
        """Pick 5 distinct cards: [south1, south2, north1, north2, side]."""
        return rng.sample(sorted(self.cards), 5)


R0 = Ruleset("R0", ORIGINAL_CARDS, True, "original cards, original rules")
RA = Ruleset("RA", INVENTED_CARDS, True, "invented cards, original rules")
RB = Ruleset(
    "RB",
    ORIGINAL_CARDS,
    False,
    "original cards, only masters can capture (counterfactual)",
)

RULESETS: dict[str, Ruleset] = {r.name: r for r in (R0, RA, RB)}
