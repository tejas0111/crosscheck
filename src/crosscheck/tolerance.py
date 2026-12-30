"""Numeric agreement policy shared by the protocol, agents and receipt verification.

A value agrees when the absolute difference is within the absolute tolerance
*or* within the relative tolerance measured against the larger magnitude:

    |a - b| <= max(abs_tolerance, relative_bps / 10_000 * max(|a|, |b|)) + slack

Both mechanisms are floors, so relative tolerance helps large/percentage metrics
without making small or zero values looser. Basis points (1 bp = 0.0001 = 0.01%)
keep the configuration and sealed provenance unambiguous.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

DEFAULT_ABS_TOLERANCE = 0.01  # currency: one cent
DEFAULT_REL_TOLERANCE_BPS = 0.0
FLOAT_SLACK = 1e-9
_BPS = 10_000.0


def _validate(name: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a non-negative finite number")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a non-negative finite number")
    return number


@dataclass(frozen=True)
class TolerancePolicy:
    abs_tolerance: float = DEFAULT_ABS_TOLERANCE
    rel_tolerance_bps: float = DEFAULT_REL_TOLERANCE_BPS

    def __post_init__(self) -> None:
        object.__setattr__(self, "abs_tolerance", _validate("abs_tolerance", self.abs_tolerance))
        object.__setattr__(
            self, "rel_tolerance_bps", _validate("rel_tolerance_bps", self.rel_tolerance_bps)
        )

    @property
    def relative_fraction(self) -> float:
        return self.rel_tolerance_bps / _BPS

    def threshold(self, a: float, b: float) -> float:
        """Allowed absolute difference for a and b (excluding the float slack)."""
        return max(self.abs_tolerance, self.relative_fraction * max(abs(a), abs(b)))

    def within(self, a: float, b: float) -> bool:
        if not (math.isfinite(a) and math.isfinite(b)):
            return False
        return abs(a - b) <= self.threshold(a, b) + FLOAT_SLACK

    def within_zero(self, value: float) -> bool:
        """Whether a value is zero for zero-population guards (absolute floor only)."""
        if not math.isfinite(value):
            return False
        return abs(value) <= self.abs_tolerance + FLOAT_SLACK

    def to_dict(self) -> dict[str, float]:
        return {
            "abs_tolerance": self.abs_tolerance,
            "rel_tolerance_bps": self.rel_tolerance_bps,
        }

    @classmethod
    def from_dict(cls, raw: Any) -> TolerancePolicy:
        if raw is None or raw == {}:
            return cls()
        if not isinstance(raw, dict):
            raise ValueError("tolerance must be an object with abs_tolerance and rel_tolerance_bps")
        unknown = set(raw) - {"abs_tolerance", "rel_tolerance_bps"}
        if unknown:
            raise ValueError(f"unknown tolerance field(s): {', '.join(sorted(unknown))}")
        if "abs_tolerance" not in raw or "rel_tolerance_bps" not in raw:
            raise ValueError("tolerance requires abs_tolerance and rel_tolerance_bps")
        return cls(
            abs_tolerance=_validate("abs_tolerance", raw["abs_tolerance"]),
            rel_tolerance_bps=_validate("rel_tolerance_bps", raw["rel_tolerance_bps"]),
        )

    def describe(self) -> str:
        rule = f"{self.abs_tolerance!r} absolute"
        if self.rel_tolerance_bps:
            percent = self.rel_tolerance_bps / 100.0
            rule += (
                f" or {self.rel_tolerance_bps!r} bps relative ({percent!r}%)"
            )
        return rule


DEFAULT_TOLERANCE = TolerancePolicy()
