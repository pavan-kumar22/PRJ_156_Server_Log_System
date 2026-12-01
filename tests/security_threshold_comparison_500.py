import ast
import json
from pathlib import Path

import numpy as np
from scipy.special import expit
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import precision_score, recall_score, f1_score
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parent.parent

CATEGORIES = [
    "Routine Audit",
    "Performance Degradation",
    "Security Threat",
    "System Failure",
]

TARGET = "Security Threat"
THRESHOLDS = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75]


def extract_dataset(relative_path, variable):
    path = ROOT / relative_path
    tree = ast.parse(path.read_text(encoding="utf-8"))

    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(
                isinstance(target, ast.Name) and target.id == variable
                for target in node.targets
            ):
                return ast.literal_eval(node.value)

        if isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == variable:
                return ast.literal_eval(node.value)

    raise ValueError(f"{variable} not found in {relative_path}")


def build_base_model():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.pipeline import Pipeline
    from sklearn.svm import LinearSVC

    return Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                lowercase=True,
                strip_accents="unicode",
                ngram_range=(1, 2),
                sublinear_tf=True,
                min_df=1,
            ),
        ),
        (
            "classifier",
            LinearSVC(
                class_weight="balanced",
                random_state=42,
            ),
        ),
    ])


def calculate_threshold_results(labels, predictions, confidences):
    actual_security = labels == TARGET
    predicted_security = predictions == TARGET

    results = []

    for threshold in THRESHOLDS:
        alerts = predicted_security & (confidences >= threshold)

        tp = int(np.sum(alerts & actual_security))
        fp = int(np.sum(alerts & ~actual_security))
        fn = int(np.sum(~alerts & actual_security))

        results.append({
            "threshold": threshold,
            "alerts": int(alerts.sum()),
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": float(
                precision_score(actual_security, alerts, zero_division=0)
            ),
            "recall": float(
                recall_score(actual_security, alerts, zero_division=0)
            ),
            "f1": float(
                f1_score(actual_security, alerts, zero_division=0)
            ),
        })

    return results


def main():
    data = (
        extract_dataset("classifier/model.py", "TRAINING_DATA")
        + extract_dataset(
            "classifier/expanded_training_data.py",
            "EXTRA_TRAINING_DATA",
        )
    )

    if len(data) != 500:
        raise ValueError(f"Expected 500 samples, found {len(data)}")

    messages = np.array([message for message, label in data])
    labels = np.array([label for message, label in data])

    if set(labels) != set(CATEGORIES):
        raise ValueError("Unexpected category labels")

    legacy_predictions = np.empty(len(labels), dtype=object)
    legacy_confidences = np.zeros(len(labels), dtype=float)

    platt_predictions = np.empty(len(labels), dtype=object)
    platt_confidences = np.zeros(len(labels), dtype=float)

    assigned = np.zeros(len(labels), dtype=bool)

    outer_cv = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=45,
    )

    print("LEGACY VS PLATT SECURITY THRESHOLD COMPARISON")
    print("Dataset size:", len(data))
    print("Outer validation: 5-fold stratified OOF")
    print("Target:", TARGET)

    for fold, (train_idx, valid_idx) in enumerate(
        outer_cv.split(messages, labels), start=1
    ):
        X_train = messages[train_idx]
        y_train = labels[train_idx]
        X_valid = messages[valid_idx]

        # Legacy model: same confidence calculation as production.
        legacy_model = build_base_model()
        legacy_model.fit(X_train, y_train)

        legacy_scores = legacy_model.decision_function(X_valid)
        legacy_class_order = np.array(legacy_model.classes_)

        legacy_fold_predictions = legacy_class_order[
            np.argmax(legacy_scores, axis=1)
        ]
        legacy_fold_confidences = expit(
            np.max(legacy_scores, axis=1)
        )

        legacy_predictions[valid_idx] = legacy_fold_predictions
        legacy_confidences[valid_idx] = legacy_fold_confidences

        # Platt calibration: same outer training/validation split.
        # ensemble=False refits the base estimator on the full outer
        # training fold after fitting the sigmoid calibrator.
        inner_cv = StratifiedKFold(
            n_splits=5,
            shuffle=True,
            random_state=43,
        )

        calibrated_model = CalibratedClassifierCV(
            estimator=build_base_model(),
            method="sigmoid",
            cv=inner_cv,
            ensemble=False,
        )

        calibrated_model.fit(X_train, y_train)

        probabilities = calibrated_model.predict_proba(X_valid)
        platt_class_order = np.array(calibrated_model.classes_)

        platt_fold_predictions = platt_class_order[
            np.argmax(probabilities, axis=1)
        ]
        platt_fold_confidences = np.max(probabilities, axis=1)

        platt_predictions[valid_idx] = platt_fold_predictions
        platt_confidences[valid_idx] = platt_fold_confidences

        assigned[valid_idx] = True

        print(f"Fold {fold}/5 completed")

    if not assigned.all():
        raise RuntimeError("Some samples did not receive OOF predictions")

    legacy_results = calculate_threshold_results(
        labels,
        legacy_predictions,
        legacy_confidences,
    )

    platt_results = calculate_threshold_results(
        labels,
        platt_predictions,
        platt_confidences,
    )

    print("\nLEGACY CONFIDENCE RESULTS")
    print(
        f"{'Threshold':<12}{'Alerts':<10}{'TP':<8}{'FP':<8}"
        f"{'FN':<8}{'Precision':<12}{'Recall':<10}{'F1':<10}"
    )

    for row in legacy_results:
        print(
            f"{row['threshold']:<12.2f}{row['alerts']:<10}"
            f"{row['true_positive']:<8}{row['false_positive']:<8}"
            f"{row['false_negative']:<8}"
            f"{row['precision']:<12.4f}"
            f"{row['recall']:<10.4f}"
            f"{row['f1']:<10.4f}"
        )

    print("\nPLATT CALIBRATED RESULTS")
    print(
        f"{'Threshold':<12}{'Alerts':<10}{'TP':<8}{'FP':<8}"
        f"{'FN':<8}{'Precision':<12}{'Recall':<10}{'F1':<10}"
    )

    for row in platt_results:
        print(
            f"{row['threshold']:<12.2f}{row['alerts']:<10}"
            f"{row['true_positive']:<8}{row['false_positive']:<8}"
            f"{row['false_negative']:<8}"
            f"{row['precision']:<12.4f}"
            f"{row['recall']:<10.4f}"
            f"{row['f1']:<10.4f}"
        )

    output = {
        "dataset_size": len(data),
        "outer_validation": "5-fold stratified out-of-fold",
        "outer_random_state": 45,
        "inner_calibration_random_state": 43,
        "target_category": TARGET,
        "thresholds": THRESHOLDS,
        "legacy": {
            "method": "sigmoid of maximum LinearSVC decision score",
            "results": legacy_results,
        },
        "platt": {
            "method": "CalibratedClassifierCV sigmoid, ensemble=False",
            "results": platt_results,
        },
        "important_limitations": [
            "The dataset is a manually expanded 500-sample dataset.",
            "The candidate 40-sample holdout is not used in this experiment.",
            "Results are out-of-fold estimates, not an external independent evaluation.",
            "Only classification-based Security Threat alerts are evaluated.",
            "CRITICAL bypasses, HTTP 5xx, ERROR alerts, and other notification rules are not simulated.",
            "This experiment does not change production code or notification settings."
        ],
    }

    output_dir = ROOT / "performance_results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = (
        output_dir / "security_threshold_comparison_500.json"
    )
    output_path.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    print("\nResults saved to:", output_path)
    print("Comparison completed.")


if __name__ == "__main__":
    main()
