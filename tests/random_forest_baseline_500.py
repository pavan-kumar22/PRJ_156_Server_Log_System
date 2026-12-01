from pathlib import Path
import runpy

source = Path(__file__).with_name("baseline_model_comparison_500.py")
namespace = runpy.run_path(str(source), run_name="baseline_module")

import numpy as np
from sklearn.ensemble import RandomForestClassifier

build_pipeline = namespace["build_pipeline"]
extract_dataset = namespace["extract_dataset"]
evaluate_model = namespace["evaluate_model"]
CATEGORIES = namespace["CATEGORIES"]
RANDOM_STATE = namespace["RANDOM_STATE"]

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

    from sklearn.model_selection import StratifiedKFold

    folds = StratifiedKFold(
        n_splits=5,
        shuffle=True,
        random_state=RANDOM_STATE,
    )

    model = build_pipeline(
        RandomForestClassifier(
            n_estimators=300,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )
    )

    print("RANDOM FOREST BASELINE")
    print("Dataset size:", len(data))
    print("Validation: 5-fold stratified out-of-fold")

    result = evaluate_model(
        "RandomForest",
        model,
        messages,
        labels,
        folds,
    )

    output = {
        "dataset_size": len(data),
        "validation": "5-fold stratified out-of-fold",
        "random_state": RANDOM_STATE,
        "model": "RandomForestClassifier",
        "parameters": {
            "n_estimators": 300,
            "class_weight": "balanced",
            "random_state": 42,
            "n_jobs": -1,
        },
        "results": result,
        "limitations": [
            "The dataset is manually expanded training data.",
            "No external independently sourced test dataset was used.",
            "Results are cross-validation estimates, not production performance.",
        ],
    }

    output_dir = namespace["ROOT"] / "performance_results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "random_forest_baseline_500.json"
    import json
    output_path.write_text(json.dumps(output, indent=4), encoding="utf-8")

    print("\nResults saved to:", output_path)
    print("RANDOM FOREST BASELINE COMPLETED")


if __name__ == "__main__":
    main()
