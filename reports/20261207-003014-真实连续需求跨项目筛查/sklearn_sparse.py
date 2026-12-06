"""Check public sparse-tag promises against real sparse fit on fixed upstream releases."""

import json
import warnings

import numpy as np
import scipy
from scipy.sparse import csr_matrix
import sklearn
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
import sklearn.utils


def fit(estimator, matrix, labels):
    try:
        estimator.fit(matrix, labels)
    except (TypeError, ValueError) as exc:
        return {"accepts": False, "exception": type(exc).__name__, "mentions_sparse": "sparse" in str(exc).lower()}
    return {"accepts": True}


def main():
    estimators = {
        "logistic": LogisticRegression(random_state=0),
        "decision_tree": DecisionTreeClassifier(random_state=0),
        "random_forest": RandomForestClassifier(n_estimators=3, random_state=0),
        "neighbors": KNeighborsClassifier(n_neighbors=2),
        "gaussian_nb": GaussianNB(),
        "scaler_center": StandardScaler(with_mean=True),
        "scaler_no_center": StandardScaler(with_mean=False),
        "pca_arpack": PCA(n_components=1, svd_solver="arpack", random_state=0),
        "pca_full": PCA(n_components=1, svd_solver="full", random_state=0),
    }
    samples = np.array([[0.0, 1.0], [0.0, 2.0], [1.0, 3.0], [3.0, 1.0], [4.0, 1.0], [4.0, 2.0]])
    labels = np.array([0, 0, 0, 1, 1, 1])
    get_tags = getattr(sklearn.utils, "get_tags", None)
    outputs = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        for key, estimator in estimators.items():
            tag = get_tags(estimator).input_tags.sparse if get_tags else None
            outputs.append({"case": key, "tag": tag, "dense": fit(estimator, samples, labels),
                            "csr": fit(estimator, csr_matrix(samples), labels)})
    print(json.dumps({"sklearn": sklearn.__version__, "numpy": np.__version__,
                      "scipy": scipy.__version__, "rows": outputs}, indent=2))


if __name__ == "__main__":
    main()
