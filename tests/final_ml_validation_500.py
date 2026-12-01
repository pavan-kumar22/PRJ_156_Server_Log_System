import ast
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
)

ROOT = Path(__file__).resolve().parent.parent
CATEGORIES = [
    "Routine Audit",
    "Performance Degradation",
    "Security Threat",
    "System Failure",
]

EXPECTED_HOLDOUT_FILE_HASH = (
    "2816C6DD92B21B86A30FA9FA1A1D2B795F224E1AB48FA87E083D594518707AE5"
)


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


def build_model():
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
    training_data = (
        extract_dataset("classifier/model.py", "TRAINING_DATA")
        + extract_dataset(
            "classifier/expanded_training_data.py",
            "EXTRA_TRAINING_DATA",
        )
    )

    holdout_path = ROOT / "tests" / "test_final_classifier.py"
    current_hash = hashlib.sha256(holdout_path.read_bytes()).hexdigest().upper()

    if current_hash != EXPECTED_HOLDOUT_FILE_HASH:
        raise RuntimeError(
            "Holdout file hash mismatch. Evaluation stopped. "
            "Do not modify the locked holdout file."
        )

    test_data = extract_dataset(
        "tests/test_final_classifier.py",
        "FINAL_TEST_DATA",
    )

    X_train = [message for message, label in training_data]
    y_train = [label for message, label in training_data]
    X_test = [message for message, label in test_data]
    y_test = [label for message, label in test_data]

    if set(y_train) != set(CATEGORIES) or set(y_test) != set(CATEGORIES):
        raise ValueError("Unexpected or missing category labels.")

    train_counts = Counter(y_train)
    test_counts = Counter(y_test)

    if len(training_data) != 500 or len(test_data) != 40:
        raise ValueError("Unexpected dataset size. Expected 500 training and 40 test.")

    if any(train_counts[c] != 125 for c in CATEGORIES):
        raise ValueError("Training dataset is not balanced at 100 per category.")

    if any(test_counts[c] != 10 for c in CATEGORIES):
        raise ValueError("Holdout is not balanced at 10 per category.")

    print("=" * 65)
    print("FINAL CLASSIFIER VALIDATION")
    print("=" * 65)
    print("Training examples:", len(training_data))
    print("Candidate holdout examples:", len(test_data))
    print("Holdout SHA-256:", current_hash)
    print("\nTraining distribution:")
    for category in CATEGORIES:
        print(f"{category}: {train_counts[category]}")

    print("\nHoldout distribution:")
    for category in CATEGORIES:
        print(f"{category}: {test_counts[category]}")

    # Five-fold stratified CV on the training dataset only.
    cv = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=44,
    )

    scoring = {
        "accuracy": "accuracy",
        "precision_macro": "precision_macro",
        "recall_macro": "recall_macro",
        "f1_macro": "f1_macro",
        "f1_weighted": "f1_weighted",
    }

    print("\nFIVE-FOLD STRATIFIED CROSS-VALIDATION")
    cv_results = cross_validate(
        build_model(),
        X_train,
        y_train,
        cv=cv,
        scoring=scoring,
        n_jobs=-1,
        error_score="raise",
    )

    cv_summary = {}
    for metric in scoring:
        values = cv_results[f"test_{metric}"]
        mean = float(np.mean(values))
        std = float(np.std(values, ddof=1))

        cv_summary[metric] = {
            "mean": mean,
            "std": std,
            "fold_scores": values.tolist(),
        }

        print(f"{metric}: {mean:.4f} (std: {std:.4f})")

    # Fit once on all 400 training examples.
    print("\nFITTING FINAL MODEL ON 500 TRAINING EXAMPLES")
    model = build_model()
    model.fit(X_train, y_train)

    # Evaluate the candidate holdout.
    print("\nEVALUATING 40-EXAMPLE CANDIDATE HOLDOUT")
    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)
    macro_precision = precision_score(
        y_test, predictions, labels=CATEGORIES,
        average="macro", zero_division=0
    )
    macro_recall = recall_score(
        y_test, predictions, labels=CATEGORIES,
        average="macro", zero_division=0
    )
    macro_f1 = f1_score(
        y_test, predictions, labels=CATEGORIES,
        average="macro", zero_division=0
    )
    weighted_f1 = f1_score(
        y_test, predictions, labels=CATEGORIES,
        average="weighted", zero_division=0
    )

    report = classification_report(
        y_test,
        predictions,
        labels=CATEGORIES,
        output_dict=True,
        zero_division=0,
    )

    matrix = confusion_matrix(
        y_test,
        predictions,
        labels=CATEGORIES,
    )

    print(f"Accuracy:        {accuracy:.4f}")
    print(f"Macro precision: {macro_precision:.4f}")
    print(f"Macro recall:    {macro_recall:.4f}")
    print(f"Macro F1:        {macro_f1:.4f}")
    print(f"Weighted F1:     {weighted_f1:.4f}")

    print("\nPER-CATEGORY CLASSIFICATION REPORT")
    print(classification_report(
        y_test,
        predictions,
        labels=CATEGORIES,
        zero_division=0,
        digits=4,
    ))

    print("CONFUSION MATRIX")
    print("Category order:", CATEGORIES)
    print(matrix)

    results = {
        "evaluation": "candidate_final_holdout",
        "training_dataset_size": len(training_data),
        "holdout_dataset_size": len(test_data),
        "training_distribution": dict(train_counts),
        "holdout_distribution": dict(test_counts),
        "holdout_file_sha256": current_hash,
        "model": "TF-IDF (1,2) + LinearSVC",
        "cross_validation": {
            "method": "5-fold StratifiedKFold",
            "training_data_only": True,
            "random_state": 44,
            "metrics": cv_summary,
        },
        "holdout": {
            "prior_use_status": "unconfirmed",
            "accuracy": float(accuracy),
            "macro_precision": float(macro_precision),
            "macro_recall": float(macro_recall),
            "macro_f1": float(macro_f1),
            "weighted_f1": float(weighted_f1),
            "class_order": CATEGORIES,
            "confusion_matrix": matrix.tolist(),
            "classification_report": report,
        },
    }

    output_dir = ROOT / "performance_results"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "final_ml_validation_500.json"

    output_path.write_text(
        json.dumps(results, indent=4),
        encoding="utf-8",
    )

    print("\nResults saved to:", output_path)
    print("Validation completed.")


if __name__ == "__main__":
    main()
