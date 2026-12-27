"""Robust scaling and imputation fitted on the training window only (issue #16).

Adapted from TalyxTerminal, Copyright 2026 the TalyxTerminal authors, licensed
under the Apache License 2.0 (licenses/TalyxTerminal-Apache-2.0.txt). Source:
modules/quant/native/signal_engine/generators.py, class WindowPreprocessor,
commit d24906dfe47a4798a931ce7824e06b8b2844c7d5.

Changes made in Quant: a feature with no finite training value raises instead
of becoming a constant zero; shapes are validated; the fitted state can be
exported for a fold manifest.
"""
from __future__ import annotations

import numpy as np

MAD_SCALE = 1.4826


class WindowPreprocessor:
    def __init__(self, clip: float = 10.0) -> None:
        self.clip = clip
        self.medians_: np.ndarray | None = None
        self.scales_: np.ndarray | None = None
        self.fitted_samples_ = 0

    def fit(self, x_train: np.ndarray) -> "WindowPreprocessor":
        x = np.asarray(x_train, dtype=float)
        if x.ndim != 2 or not len(x):
            raise ValueError("x_train must be a non-empty 2-D array")
        medians, scales = np.zeros(x.shape[1]), np.ones(x.shape[1])
        for f in range(x.shape[1]):
            valid = x[np.isfinite(x[:, f]), f]
            if not len(valid):
                raise ValueError(f"feature {f} has no finite training value")
            medians[f] = np.median(valid)
            mad = np.median(np.abs(valid - medians[f]))*MAD_SCALE
            spread = mad if mad > 1e-12 else valid.std(ddof=0)
            scales[f] = spread if spread > 1e-12 else 1.0
        self.medians_, self.scales_, self.fitted_samples_ = medians, scales, len(x)
        return self

    def transform(self, x: np.ndarray) -> np.ndarray:
        if self.medians_ is None or self.scales_ is None:
            raise RuntimeError("fit on the training window before transform")
        values = np.asarray(x, dtype=float)
        if values.ndim != 2 or values.shape[1] != len(self.medians_):
            raise ValueError("x must be 2-D with the fitted features")
        filled = np.where(np.isfinite(values), values, self.medians_)
        return np.clip((filled - self.medians_)/self.scales_, -self.clip, self.clip)

    def state(self) -> dict:
        if self.medians_ is None or self.scales_ is None:
            raise RuntimeError("not fitted")
        return {"medians": self.medians_.tolist(), "scales": self.scales_.tolist(),
                "fitted_samples": self.fitted_samples_, "clip": self.clip}
