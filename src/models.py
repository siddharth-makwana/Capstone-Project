"""Model factory for the model-family experiments (H10, H11). 'rf' is exactly the model used in H1-H9.
Hyperparameters are fixed in experiments/H10_model_families/protocol.md and are not tuned."""
import numpy as np
from sklearn.ensemble import RandomForestClassifier

FAMILIES = ("rf", "lgbm", "xgb")


def make_model(family, seed, n_jobs, n_trees=100, leaf=20, y=None):
    """y: training labels (used only for scale_pos_weight of the GBDTs, the analogue of class_weight='balanced')."""
    if family == "rf":
        return RandomForestClassifier(n_estimators=n_trees, min_samples_leaf=leaf, max_features="sqrt",
                                      class_weight="balanced", n_jobs=n_jobs, random_state=seed)
    spw = 1.0
    if y is not None:
        y = np.asarray(y)
        spw = float((y == 0).sum() / max((y == 1).sum(), 1))
    if family == "lgbm":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_estimators=200, learning_rate=0.1, num_leaves=31, min_child_samples=20,
                              colsample_bytree=0.5, scale_pos_weight=spw, random_state=seed,
                              n_jobs=n_jobs, verbose=-1)
    if family == "xgb":
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=200, learning_rate=0.1, max_depth=6, colsample_bytree=0.5,
                             tree_method="hist", scale_pos_weight=spw, random_state=seed,
                             n_jobs=n_jobs, verbosity=0)
    raise ValueError(family)
