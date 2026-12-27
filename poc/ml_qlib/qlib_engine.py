"""Qlib engine: StaticDataLoader -> DataHandlerLP -> DatasetH -> LinearModel.

Runs only in the isolated environment of requirements-qlib.txt. No qlib.init()
is needed for this path, so no market data provider is configured.
"""
from __future__ import annotations

import pandas as pd
from qlib.contrib.model.linear import LinearModel
from qlib.data.dataset import DatasetH
from qlib.data.dataset.handler import DataHandlerLP
from qlib.data.dataset.loader import StaticDataLoader
from qlib.data.dataset.processor import DropnaProcessor, ZScoreNorm

from contract import ALPHA, Panel


class TrainRowsZScoreNorm(ZScoreNorm):
    """ZScoreNorm fitted on explicit rows.

    Upstream fits on a [start, end] window, which also takes rows whose label
    was purged or incomplete. Quant folds are row sets, not windows.
    """

    def __init__(self, rows: pd.MultiIndex):
        super().__init__(fit_start_time=None, fit_end_time=None, fields_group="feature")
        self.rows = rows

    def fit(self, df: pd.DataFrame = None):
        super().fit(df.loc[self.rows])


def _loader(panel: Panel) -> StaticDataLoader:
    return StaticDataLoader({"feature": panel.features, "label": panel.label.to_frame()})


def _run(panel: Panel, normalizer: ZScoreNorm, segments: dict) -> pd.Series:
    handler = DataHandlerLP(
        data_loader=_loader(panel),
        infer_processors=[normalizer],
        learn_processors=[DropnaProcessor()],
    )
    dataset = DatasetH(handler, segments)
    model = LinearModel(estimator="ridge", alpha=ALPHA, fit_intercept=True).fit(dataset)
    return model.predict(dataset, "test").rename("score")


def fit_predict(panel: Panel, fold) -> pd.Series:
    """Quant folds expressed as explicit row sets (needs the adapter above)."""
    train = panel.rows(fold.train)
    # LinearModel fetches learn data, where incomplete rows no longer exist.
    complete = panel.features.loc[train].notna().all(axis=1) & panel.label.loc[train].notna()
    train = train[complete.to_numpy()]
    return _run(panel, TrainRowsZScoreNorm(train), {"train": train, "test": panel.rows(fold.test)})


def fit_predict_windows(panel: Panel, fold) -> pd.Series:
    """Qlib as documented: segments are [start, end] windows, no Quant adapter."""
    window = {k: (panel.sessions[min(v)], panel.sessions[max(v)]) for k, v in (("train", fold.train), ("test", fold.test))}
    return _run(panel, ZScoreNorm(*window["train"], fields_group="feature"), window)
