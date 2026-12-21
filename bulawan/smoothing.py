"""One-Euro filter for jitter-free hand-to-cursor mapping.

Reference: Casiez et al., "1€ Filter: A Simple Speed-based Low-pass Filter
for Noisy Input in Interactive Systems" (CHI 2012).
"""

from __future__ import annotations

import math


class LowPass:
    def __init__(self) -> None:
        self.x_prev: float | None = None

    def filter(self, x: float, alpha: float) -> float:
        if self.x_prev is None:
            self.x_prev = x
        else:
            self.x_prev = alpha * x + (1.0 - alpha) * self.x_prev
        return self.x_prev


class OneEuroFilter:
    """Filter a noisy 1-D signal while staying responsive to fast motion."""

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.007, d_cutoff: float = 1.0) -> None:
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x = LowPass()
        self._dx = LowPass()
        self._t_prev: float | None = None

    def __call__(self, x: float, t: float) -> float:
        """Filter value ``x`` at timestamp ``t`` (seconds)."""
        if self._t_prev is None:
            self._t_prev = t
            self._x.filter(x, 1.0)
            self._dx.filter(0.0, 1.0)
            return x
        dt = max(t - self._t_prev, 1e-6)
        self._t_prev = t

        dx = (x - self._x.x_prev) / dt if self._x.x_prev is not None else 0.0
        edx = self._dx.filter(dx, _alpha(self.d_cutoff, dt))
        cutoff = self.min_cutoff + self.beta * abs(edx)
        return self._x.filter(x, _alpha(cutoff, dt))


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)
