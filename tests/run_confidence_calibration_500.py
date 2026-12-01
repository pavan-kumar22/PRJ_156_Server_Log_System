import ast
import json
from pathlib import Path

import numpy as np

from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, log_loss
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

RANDOM_STATE = 45
N_SPLITS = 5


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


def calculate_ece(confidences, correct, bins=10):
    boundaries = np.linspace(0.0, 1.0, bins + 1)
    ece = 0.0
    details = []

    for i in range(bins):
        lower = boundaries[i]
        upper = boundaries[i + 1]

        if i == bins - 1:
            mask = (confidences >= lower) & (confidences <= upper)
        else:
            mask = (confidences >= lower) & (confidences < upper)

        count = int(mask.sum())

        if count == 0:
            continue

        mean_confidence = float(confidences[mask].mean())
        observed_accuracy = float(correct[mask].mean())

        ece += (count / len(confidences)) * abs(
            mean_confidence - observed_accuracy
        )

        details.append({
            "interval": f"{lower:.1f}-{upper:.1f}",
            "count": count,
            "mean_confidence": mean_confidence,
            "observed_accuracy": observed_accuracy,
        })

    return float(ece), details


def calculate_metrics(name, predictions, confidences, actual):
    correct = (predictions == actual).astype(float)

    brier = float(np.mean((confidences - correct) ** 2))
    ece, reliability = calculate_ece(confidences, correct)

    return {
        "method": name,
        "accuracy": float(accuracy_score(actual, predictions)),
        "mean_confidence": float(np.mean(confidences)),
        "confidence_brier_score": brier,
        "expected_calibration_error": ece,
        "reliability_bins": reliability,
    }


def main():
    data = (
        extract_dataset("classifier/model.py", "TRAINING_DATA")
        + extract_dataset(
            "classifier/expanded_training_data.py",
            "EXTRA_TRAINING_DATA",
        )
    )

    messages = np.array([message for message, label in data])
    labels = np.array([label for message, label in data])

    if len(messages) != 500:
        raise ValueError(f"Expected 400 examples, found {len(messages)}")

    print("=" * 65)
    print("CONFIDENCE CALIBRATION EXPERIMENT")
    print("=" * 65)
    print("Dataset size:", len(messages))
    print("Method: Five-fold out-of-fold evaluation")
    print("Calibration: Platt scaling / sigmoid")
    print("Candidate holdout: Not used")

    cv = StratifiedKFold(
        n_splits=N_SPLITS,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    baseline_predictions = []
    baseline_confidences = []

    calibrated_predictions = []
    calibrated_confidences = []
    calibrated_probability_rows = []
    actual_labels = []

    for fold, (train_idx, valid_idx) in enumerate(
        cv.split(messages, labels), start=1
    ):
        X_train = messages[train_idx]
        y_train = labels[train_idx]

        X_valid = messages[valid_idx]
        y_valid = labels[valid_idx]

        # Baseline LinearSVC.
        baseline = build_base_model()
        baseline.fit(X_train, y_train)

        raw_scores = baseline.decision_function(X_valid)
        raw_predictions = baseline.predict(X_valid)

        # Existing confidence formula: sigmoid(max decision score).
        max_scores = np.max(raw_scores, axis=1)
        raw_confidence = 1.0 / (1.0 + np.exp(-max_scores))

        baseline_predictions.extend(raw_predictions.tolist())
        baseline_confidences.extend(raw_confidence.tolist())

        # Platt-calibrated classifier, trained only on this fold's
        # training partition using internal stratified CV.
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

        calibrated.fit(X_train, y_train)

        probabilities = calibrated.predict_proba(X_valid)
        class_order = list(calibrated.classes_)

        calibrated_pred = calibrated.classes_[
            np.argmax(probabilities, axis=1)
        ]

        calibrated_conf = np.max(probabilities, axis=1)

        calibrated_predictions.extend(calibrated_pred.tolist())
        calibrated_confidences.extend(calibrated_conf.tolist())
        calibrated_probability_rows.extend(probabilities.tolist())
        actual_labels.extend(y_valid.tolist())

        print(
            f"Fold {fold}/{N_SPLITS} completed: "
            f"training={len(train_idx)}, validation={len(valid_idx)}"
        )

    baseline_predictions = np.array(baseline_predictions)
    baseline_confidences = np.array(baseline_confidences)
    calibrated_predictions = np.array(calibrated_predictions)
    calibrated_confidences = np.array(calibrated_confidences)
    actual_labels = np.array(actual_labels)
    calibrated_probability_rows = np.array(calibrated_probability_rows)


    baseline_result = calculate_metrics(
        "Existing sigmoid-transformed LinearSVC score",
        baseline_predictions,
        baseline_confidences,
        actual_labels,
    )

    calibrated_result = calculate_metrics(
        "Platt-scaled LinearSVC",
        calibrated_predictions,
        calibrated_confidences,
        actual_labels,
    )

        # Evaluate Security Threat alert decisions at the configured threshold.
    SECURITY_ALERT_THRESHOLD = 0.60

    security_mask = calibrated_predictions == "Security Threat"

    security_alert_count = int(
        np.sum(
            security_mask
            & (calibrated_confidences >= SECURITY_ALERT_THRESHOLD)
        )
    )

    security_suppressed_count = int(
        np.sum(
            security_mask
            & (calibrated_confidences < SECURITY_ALERT_THRESHOLD)
        )
    )

    security_prediction_count = int(np.sum(security_mask))

    print("\nSECURITY ALERT THRESHOLD RESULTS")
    print("Threshold:", SECURITY_ALERT_THRESHOLD)
    print("Security Threat predictions:", security_prediction_count)
    print("Alerts meeting threshold:", security_alert_count)
    print("Alerts below threshold:", security_suppressed_count)

    multiclass_log_loss = float(
        log_loss(
            actual_labels,
            calibrated_probability_rows,
            labels=class_order,
        )
    )

    

    print("\nBASELINE RESULTS")
    print("Accuracy:", round(baseline_result["accuracy"], 4))
    print("Mean confidence:", round(baseline_result["mean_confidence"], 4))
    print("Confidence Brier:", round(baseline_result["confidence_brier_score"], 4))
    print("ECE:", round(baseline_result["expected_calibration_error"], 4))

    print("\nCALIBRATED RESULTS")
    print("Accuracy:", round(calibrated_result["accuracy"], 4))
    print("Mean confidence:", round(calibrated_result["mean_confidence"], 4))
    print("Confidence Brier:", round(calibrated_result["confidence_brier_score"], 4))
    print("ECE:", round(calibrated_result["expected_calibration_error"], 4))
    print("Multiclass log loss:", round(multiclass_log_loss, 4))

    

    results = {
        "dataset_size": len(messages),
        "method": "5-fold out-of-fold confidence calibration",
        "random_state": RANDOM_STATE,
        "candidate_holdout_used": False,
        "baseline": baseline_result,
        "calibrated": calibrated_result,
        "calibrated_multiclass_log_loss": multiclass_log_loss,
        "interpretation": (
            "Confidence Brier and ECE evaluate top-prediction correctness "
            "against reported confidence. Multiclass log loss evaluates "
            "the calibrated probability distribution."
        ),
    }

    output_dir = ROOT / "performance_results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "confidence_calibration_results_500.json"
    output_path.write_text(
        json.dumps(results, indent=4),
        encoding="utf-8",
    )

    print("\nResults saved to:", output_path)
    print("Calibration experiment completed.")


if __name__ == "__main__":
    main()
