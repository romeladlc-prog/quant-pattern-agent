"""scikit-learn engine: the minimal implementation Qlib has to beat."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from contract import ALPHA, Panel


def _matrix(x: pd.DataFrame) -> np.ndarray:
    """Fixed memory layout: pandas may return either order and BLAS then rounds differently."""
    return np.ascontiguousarray(x.to_numpy())


def fit_predict(panel: Panel, fold) -> pd.Series:
    train = panel.rows(fold.train)
    x, y = panel.features.loc[train], panel.label.loc[train]
    complete = x.notna().all(axis=1) & y.notna()
    model = make_pipeline(StandardScaler(), Ridge(alpha=ALPHA)).fit(_matrix(x[complete]), y[complete].to_numpy())

    x_test = panel.features.loc[panel.rows(fold.test)]
    usable = x_test.notna().all(axis=1).to_numpy()
    prediction = np.full(len(x_test), np.nan)
    prediction[usable] = model.predict(_matrix(x_test[usable]))
    return pd.Series(prediction, index=x_test.index, name="score")


def fit_predict_mean(panel: Panel, fold) -> pd.Series:
    """Reference without features: mean of the mature training labels."""
    mean = panel.label.loc[panel.rows(fold.train)].mean()
    return pd.Series(mean, index=panel.rows(fold.test), name="score")
