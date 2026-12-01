import ast
import json
import time
from pathlib import Path

import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import MultinomialNB
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report,
)

ROOT = Path(__file__).resolve().parent.parent

CATEGORIES = [
    "Routine Audit",
    "Performance Degradation",
    "Security Threat",
    "System Failure",
]

RANDOM_STATE = 45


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


def build_pipeline(model):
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
        ("classifier", model),
    ])


def build_models():
    return {
        "LinearSVC": build_pipeline(
            LinearSVC(
                class_weight="balanced",
                random_state=42,
            )
        ),
        "LogisticRegression": build_pipeline(
            LogisticRegression(
                max_iter=2000,
                class_weight="balanced",
                random_state=42,
            )
        ),
        "MultinomialNB": build_pipeline(
            MultinomialNB()
        ),
    }


def evaluate_model(name, model, messages, labels, folds):
    oof_predictions = np.empty(len(labels), dtype=object)
    assigned = np.zeros(len(labels), dtype=bool)
    fold_accuracies = []
    training_seconds = 0.0
    prediction_seconds = 0.0

    for fold, (train_idx, valid_idx) in enumerate(
        folds.split(messages, labels), start=1
    ):
        train_start = time.perf_counter()
        model.fit(messages[train_idx], labels[train_idx])
        training_seconds += time.perf_counter() - train_start

        prediction_start = time.perf_counter()
        predictions = model.predict(messages[valid_idx])
        prediction_seconds += time.perf_counter() - prediction_start

        oof_predictions[valid_idx] = predictions
        assigned[valid_idx] = True

        fold_accuracy = accuracy_score(labels[valid_idx], predictions)
        fold_accuracies.append(float(fold_accuracy))

        print(
            f"{name}: fold {fold}/5 completed "
            f"(accuracy={fold_accuracy:.4f})"
        )

    if not assigned.all():
        raise RuntimeError(f"{name}: missing out-of-fold predictions")

    report = classification_report(
        labels,
        oof_predictions,
        labels=CATEGORIES,
        output_dict=True,
        zero_division=0,
    )

    result = {
        "accuracy": float(accuracy_score(labels, oof_predictions)),
        "macro_precision": float(
            precision_score(
                labels, oof_predictions,
                labels=CATEGORIES, average="macro", zero_division=0
            )
        ),
        "macro_recall": float(
            recall_score(
                labels, oof_predictions,
                labels=CATEGORIES, average="macro", zero_division=0
            )
        ),
        "macro_f1": float(
            f1_score(
                labels, oof_predictions,
                labels=CATEGORIES, average="macro", zero_division=0
            )
        ),
        "weighted_precision": float(
            precision_score(
                labels, oof_predictions,
                labels=CATEGORIES, average="weighted", zero_division=0
            )
        ),
        "weighted_recall": float(
            recall_score(
                labels, oof_predictions,
                labels=CATEGORIES, average="weighted", zero_division=0
            )
        ),
        "weighted_f1": float(
            f1_score(
                labels, oof_predictions,
                labels=CATEGORIES, average="weighted", zero_division=0
            )
        ),
        "fold_accuracies": fold_accuracies,
        "fold_accuracy_mean": float(np.mean(fold_accuracies)),
        "fold_accuracy_std": float(np.std(fold_accuracies)),
        "total_training_time_seconds": round(training_seconds, 6),
        "total_prediction_time_seconds": round(prediction_seconds, 6),
        "mean_training_time_per_fold_seconds": round(training_seconds / 5, 6),
        "mean_prediction_time_per_fold_seconds": round(prediction_seconds / 5, 6),
        "confusion_matrix": confusion_matrix(
            labels, oof_predictions, labels=CATEGORIES
        ).tolist(),
        "per_class_metrics": {
            category: {
                "precision": float(report[category]["precision"]),
                "recall": float(report[category]["recall"]),
                "f1": float(report[category]["f1-score"]),
                "support": int(report[category]["support"]),
            }
            for category in CATEGORIES
        },
    }

    print(f"\n{name} RESULTS")
    print(f"Accuracy:          {result['accuracy']:.4f}")
    print(f"Macro F1:          {result['macro_f1']:.4f}")
    print(f"Weighted F1:       {result['weighted_f1']:.4f}")
    print(f"Training time:     {training_seconds:.6f} seconds")
    print(f"Prediction time:   {prediction_seconds:.6f} seconds")
    print(
        f"5-fold accuracy:   "
        f"{result['fold_accuracy_mean']:.4f} "
        f"+/- {result['fold_accuracy_std']:.4f}"
    )
    print("Confusion matrix:")
    print(np.array(result["confusion_matrix"]))

    return result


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

    counts = {
        category: int(np.sum(labels == category))
        for category in CATEGORIES
    }

    if set(labels) != set(CATEGORIES):
        raise ValueError("Unexpected category labels")

    if any(count != 125 for count in counts.values()):
        raise ValueError(f"Expected 125 samples per category: {counts}")

    folds = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    print("BASELINE MODEL COMPARISON")
    print("Dataset size:", len(data))
    print("Class distribution:", counts)
    print("Validation: 5-fold stratified out-of-fold")
    print("Random state:", RANDOM_STATE)

    results = {}

    for name, model in build_models().items():
        results[name] = evaluate_model(
            name, model, messages, labels, folds
        )

    output = {
        "dataset_size": len(data),
        "class_distribution": counts,
        "validation": "5-fold stratified out-of-fold",
        "random_state": RANDOM_STATE,
        "feature_extraction": {
            "method": "TF-IDF",
            "ngram_range": [1, 2],
            "lowercase": True,
            "strip_accents": "unicode",
            "sublinear_tf": True,
        },
        "models": results,
        "limitations": [
            "The 500 samples are manually expanded training data.",
            "No external independently sourced test dataset was used.",
            "These results are cross-validation estimates, not production performance.",
        ],
    }

    output_dir = ROOT / "performance_results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "baseline_model_comparison_500.json"
    output_path.write_text(
        json.dumps(output, indent=4),
        encoding="utf-8",
    )

    print("\nResults saved to:", output_path)
    print("BASELINE COMPARISON COMPLETED")


if __name__ == "__main__":
    main()
