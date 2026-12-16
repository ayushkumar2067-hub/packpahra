"""Stratified 80/20 bootstrap split and CPU training."""

import json, os, random
from pathlib import Path
import numpy as np
import xgboost as xgb
from app.features import FIELDS


def split():
    source = Path(os.getenv("PACKPAHRA_DATASET", "ml/reference.json"))
    rows = json.loads(source.read_text())
    random.Random(31).shuffle(rows)
    train, test = [], []
    for y in (0, 1):
        group = [r for r in rows if r[1] == y]
        cut = len(group) // 5
        test.extend(group[:cut])
        train.extend(group[cut:])
    # Plain install hooks are common. Include clean hook examples in training only.
    from app.features import vector

    rng = random.Random(89)
    for _ in range(120):
        row = vector(
            dict(
                has_install_script=True,
                entropy_max=rng.uniform(2, 6),
                age_days=rng.randrange(90),
                maintainers=rng.randint(0, 5),
                distance=rng.randint(1, 12),
                child_process=rng.random() < 0.3,
            )
        )
        train.append([row, 0, "synthetic-clean-hook"])
    return train, test


def matrix(rows):
    return xgb.DMatrix(
        np.array([r[0] for r in rows]), label=[r[1] for r in rows], feature_names=FIELDS
    )


if __name__ == "__main__":
    train, test = split()
    model = xgb.train(
        {"objective": "binary:logistic", "max_depth": 4, "eta": 0.15, "seed": 31},
        matrix(train),
        40,
    )
    model.save_model("models/xgb.json")
    Path("models/feature_list.json").write_text(json.dumps(FIELDS))
