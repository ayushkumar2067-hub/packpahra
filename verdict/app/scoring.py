"""Compute the probability and exact TreeSHAP contributions in log odds."""

import numpy as np
import xgboost as xgb
from .features import vector, FIELDS

model = xgb.Booster(model_file="/models/xgb.json")


def score(f):
    data = xgb.DMatrix(np.array([vector(f)]), feature_names=FIELDS)
    p = float(model.predict(data)[0])
    effects = model.predict(data, pred_contribs=True)[0][:-1]
    top = sorted(zip(FIELDS, effects), key=lambda pair: abs(pair[1]), reverse=True)[:5]
    return p, [dict(feature=k, shap=float(v)) for k, v in top]
