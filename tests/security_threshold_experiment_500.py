import ast
import json
from pathlib import Path

import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import precision_score, recall_score, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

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

    outer_cv = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=45,
    )

    predictions = np.empty(len(labels), dtype=object)
    confidences = np.zeros(len(labels), dtype=float)
    assigned = np.zeros(len(labels), dtype=bool)

    print("SECURITY ALERT THRESHOLD EXPERIMENT")
    print("Training samples:", len(data))
    print("Method: Five-fold out-of-fold Platt calibration")
    print("Target category:", TARGET)

    for fold, (train_idx, valid_idx) in enumerate(
        outer_cv.split(messages, labels), start=1
    ):
        inner_cv = StratifiedKFold(
            n_splits=5,
            shuffle=True,
            random_state=43,
        )

        calibrated = CalibratedClassifierCV(
            estimator=build_base_model(),
            method="sigmoid",
            cv=inner_cv,
        )

        calibrated.fit(messages[train_idx], labels[train_idx])

        probabilities = calibrated.predict_proba(messages[valid_idx])
        class_order = np.array(calibrated.classes_)

        fold_predictions = class_order[np.argmax(probabilities, axis=1)]
        fold_confidences = np.max(probabilities, axis=1)

        predictions[valid_idx] = fold_predictions
        confidences[valid_idx] = fold_confidences
        assigned[valid_idx] = True

        print(f"Fold {fold}/5 completed")

    if not assigned.all():
        raise RuntimeError("Some samples did not receive an OOF prediction")

    actual_security = labels == TARGET
    predicted_security = predictions == TARGET

    print("\nPredicted Security Threat events:", int(predicted_security.sum()))
    print("Actual Security Threat events:", int(actual_security.sum()))

    results = []

    print("\nTHRESHOLD COMPARISON")
    print(
        f"{'Threshold':<12}{'Alerts':<10}{'TP':<8}{'FP':<8}"
        f"{'FN':<8}{'Precision':<12}{'Recall':<10}{'F1':<10}"
    )

    for threshold in THRESHOLDS:
        alerts = predicted_security & (confidences >= threshold)

        tp = int(np.sum(alerts & actual_security))
        fp = int(np.sum(alerts & ~actual_security))
        fn = int(np.sum(~alerts & actual_security))

        precision = precision_score(
            actual_security, alerts, zero_division=0
        )
        recall = recall_score(
            actual_security, alerts, zero_division=0
        )
        f1 = f1_score(
            actual_security, alerts, zero_division=0
        )

        row = {
            "threshold": threshold,
            "alerts": int(alerts.sum()),
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
        }
        results.append(row)

        print(
            f"{threshold:<12.2f}{row['alerts']:<10}{tp:<8}{fp:<8}"
            f"{fn:<8}{precision:<12.4f}{recall:<10.4f}{f1:<10.4f}"
        )

    output = {
        "dataset_size": len(data),
        "method": "5-fold out-of-fold Platt calibration",
        "random_state": 45,
        "target_category": TARGET,
        "thresholds": results,
        "important_limitation": (
            "This evaluates classification-based Security Threat alerts "
            "only. It does not simulate CRITICAL severity bypasses, "
            "HTTP 5xx alerts, ERROR alerts, or other notification rules."
        ),
    }

    output_dir = ROOT / "performance_results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "security_threshold_results_500.json"
    output_path.write_text(json.dumps(output, indent=4), encoding="utf-8")

    print("\nResults saved to:", output_path)
    print("Threshold experiment completed.")


if __name__ == "__main__":
    main()
