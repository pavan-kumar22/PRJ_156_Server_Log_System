
"""Evaluate the expanded experimental log classifier.

Does not modify the production classifier or Docker services.
"""

from __future__ import annotations
import sys
import json
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import (
    StratifiedKFold,
    cross_validate,
    train_test_split,
)
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sklearn.feature_extraction.text import TfidfVectorizer

from classifier.model_experimental import EXPERIMENTAL_TRAINING_DATA
from classifier.model import CATEGORIES


RANDOM_STATE = 42
TEST_SIZE = 0.20


def build_base_pipeline() -> Pipeline:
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
                random_state=RANDOM_STATE,
            ),
        ),
    ])


def build_calibrated_model() -> CalibratedClassifierCV:
    inner_cv = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=43,
    )

    return CalibratedClassifierCV(
        estimator=build_base_pipeline(),
        method="sigmoid",
        cv=inner_cv,
    )


def main() -> None:
    messages = [message for message, label in EXPERIMENTAL_TRAINING_DATA]
    labels = [label for message, label in EXPERIMENTAL_TRAINING_DATA]

    print("=" * 65)
    print("EXPANDED CLASSIFIER EVALUATION")
    print("=" * 65)
    print("Total samples:", len(messages))
    print("Categories:", CATEGORIES)
    X_train, X_test, y_train, y_test = train_test_split(
        messages,
        labels,
        test_size=TEST_SIZE,
        stratify=labels,
        random_state=RANDOM_STATE,
    )

    # Audit lexical similarity between training and holdout messages.
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    similarity_vectorizer = TfidfVectorizer(
        lowercase=True,
        ngram_range=(1, 2),
    )

    train_vectors = similarity_vectorizer.fit_transform(X_train)
    test_vectors = similarity_vectorizer.transform(X_test)

    similarity_matrix = cosine_similarity(
        test_vectors,
        train_vectors,
    )

    nearest_similarities = similarity_matrix.max(axis=1)

    print("\nTRAIN/HOLDOUT SIMILARITY AUDIT")
    print(
        "Mean nearest-neighbour similarity:",
        round(float(nearest_similarities.mean()), 4),
    )
    print(
        "Maximum nearest-neighbour similarity:",
        round(float(nearest_similarities.max()), 4),
    )
    print(
        "Holdout samples with similarity >= 0.80:",
        int((nearest_similarities >= 0.80).sum()),
    )
    print(
        "Holdout samples with similarity >= 0.90:",
        int((nearest_similarities >= 0.90).sum()),
    )
    print("\nDATA SPLIT")
    print("Training samples:", len(X_train))
    print("Holdout samples:", len(X_test))

    print("\nTRAINING DISTRIBUTION")
    for category in CATEGORIES:
        print(f"{category}: {y_train.count(category)}")

    print("\nHOLDOUT DISTRIBUTION")
    for category in CATEGORIES:
        print(f"{category}: {y_test.count(category)}")

    # Five-fold outer CV. Calibration is performed within each fold.
    outer_cv = StratifiedKFold(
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

    print("\nFIVE-FOLD CROSS-VALIDATION")
    cv_results = cross_validate(
        build_calibrated_model(),
        X_train,
        y_train,
        cv=outer_cv,
        scoring=scoring,
        n_jobs=-1,
        error_score="raise",
    )

    cv_summary = {}

    for metric in scoring:
        values = cv_results[f"test_{metric}"]
        mean_value = float(np.mean(values))
        std_value = float(np.std(values, ddof=1))

        cv_summary[metric] = {
            "mean": mean_value,
            "std": std_value,
            "fold_scores": values.tolist(),
        }

        print(
            f"{metric}: {mean_value:.4f} "
            f"(std: {std_value:.4f})"
        )

    # Fit calibrated model only on the training partition.
    print("\nFITTING FINAL CALIBRATED MODEL")
    model = build_calibrated_model()
    model.fit(X_train, y_train)

    # Evaluate the holdout once.
    predictions = model.predict(X_test)
    probabilities = model.predict_proba(X_test)

    accuracy = accuracy_score(y_test, predictions)
    macro_precision = precision_score(
        y_test, predictions, average="macro", zero_division=0
    )
    macro_recall = recall_score(
        y_test, predictions, average="macro", zero_division=0
    )
    macro_f1 = f1_score(
        y_test, predictions, average="macro", zero_division=0
    )
    weighted_f1 = f1_score(
        y_test, predictions, average="weighted", zero_division=0
    )

    # Multiclass Brier score: mean sum of squared class-probability errors.
    class_order = list(model.classes_)
    one_hot = np.zeros((len(y_test), len(class_order)))

    for row, actual in enumerate(y_test):
        one_hot[row, class_order.index(actual)] = 1.0

    brier_score = float(
        np.mean(np.sum((one_hot - probabilities) ** 2, axis=1))
    )

    matrix = confusion_matrix(
        y_test,
        predictions,
        labels=CATEGORIES,
    )

    print("\nHOLDOUT METRICS")
    print(f"Accuracy:          {accuracy:.4f}")
    print(f"Macro precision:   {macro_precision:.4f}")
    print(f"Macro recall:      {macro_recall:.4f}")
    print(f"Macro F1:          {macro_f1:.4f}")
    print(f"Weighted F1:       {weighted_f1:.4f}")
    print(f"Multiclass Brier:  {brier_score:.4f}")

    print("\nCLASSIFICATION REPORT")
    print(
        classification_report(
            y_test,
            predictions,
            labels=CATEGORIES,
            zero_division=0,
            digits=4,
        )
    )

    print("CONFUSION MATRIX")
    print("Class order:", CATEGORIES)
    print(matrix)

    results = {
        "dataset_size": len(messages),
        "training_size": len(X_train),
        "holdout_size": len(X_test),
        "random_state": RANDOM_STATE,
        "test_size": TEST_SIZE,
        "cross_validation": cv_summary,
        "holdout": {
            "accuracy": float(accuracy),
            "macro_precision": float(macro_precision),
            "macro_recall": float(macro_recall),
            "macro_f1": float(macro_f1),
            "weighted_f1": float(weighted_f1),
            "multiclass_brier_score": brier_score,
            "class_order": CATEGORIES,
            "confusion_matrix": matrix.tolist(),
            "classification_report": classification_report(
                y_test,
                predictions,
                labels=CATEGORIES,
                zero_division=0,
                output_dict=True,
            ),
        },
    }

    output_path = (
        Path(__file__).resolve().parent.parent
        / "performance_results"
        / "expanded_classifier_evaluation.json"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(results, indent=4),
        encoding="utf-8",
    )

    print("\nResults saved to:", output_path)
    print("Evaluation completed.")


if __name__ == "__main__":
    main()
