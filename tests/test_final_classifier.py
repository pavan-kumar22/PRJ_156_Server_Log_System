
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from classifier.model import TRAINING_DATA, CATEGORIES
from run_classifier_experiment import EXTRA_TRAINING_DATA


# FINAL HOLDOUT DATASET — DO NOT ADD THESE TO TRAINING DATA.
FINAL_TEST_DATA = [
    # Routine Audit
    ("GET /api/v2/registrations returned the requested record", "Routine Audit"),
    ("The registrar downloaded the monthly enrollment summary", "Routine Audit"),
    ("A staff member updated the applicant's contact details", "Routine Audit"),
    ("The portal stored the new course registration entry", "Routine Audit"),
    ("The student's identity document was successfully retrieved", "Routine Audit"),
    ("An administrator viewed the faculty directory", "Routine Audit"),
    ("The system recorded a completed profile update", "Routine Audit"),
    ("The requested academic report was generated successfully", "Routine Audit"),
    ("A submitted application was added to the review queue", "Routine Audit"),
    ("The portal recorded a successful account sign out", "Routine Audit"),

    # Performance Degradation
    ("The web server request backlog is increasing steadily", "Performance Degradation"),
    ("Database reads are taking longer under current workload", "Performance Degradation"),
    ("The application is experiencing reduced transaction throughput", "Performance Degradation"),
    ("API workers are spending excessive time waiting for resources", "Performance Degradation"),
    ("The enrollment service is showing elevated processing duration", "Performance Degradation"),
    ("Disk utilization is contributing to slower response handling", "Performance Degradation"),
    ("The average request completion time has increased sharply", "Performance Degradation"),
    ("The service is struggling to process its incoming workload", "Performance Degradation"),
    ("High resource utilization is delaying portal operations", "Performance Degradation"),
    ("The gateway is returning responses after prolonged processing", "Performance Degradation"),

    # Security Threat
    ("An untrusted session tried to modify a protected applicant record", "Security Threat"),
    ("Several login attempts originated from an unusual source", "Security Threat"),
    ("A request attempted to read confidential faculty information", "Security Threat"),
    ("The access monitor identified an attempt to use stolen credentials", "Security Threat"),
    ("A user tried to invoke an operation outside their assigned role", "Security Threat"),
    ("The portal detected an attempt to tamper with an authorization token", "Security Threat"),
    ("An external address made repeated requests to a restricted API", "Security Threat"),
    ("An account attempted to alter another user's permissions", "Security Threat"),
    ("The system blocked an attempt to retrieve confidential records", "Security Threat"),
    ("Suspicious access behavior was detected in the administrator interface", "Security Threat"),

    # System Failure
    ("The application could not connect to its configured data store", "System Failure"),
    ("A fatal exception prevented the portal from completing startup", "System Failure"),
    ("The file service became unavailable after an unexpected termination", "System Failure"),
    ("The backend failed while initializing its authentication provider", "System Failure"),
    ("The database process stopped unexpectedly during operation", "System Failure"),
    ("A required application module could not be loaded", "System Failure"),
    ("The service crashed while handling an internal operation", "System Failure"),
    ("The storage device returned an unrecoverable read error", "System Failure"),
    ("The portal backend failed to initialize its runtime environment", "System Failure"),
    ("The application entered an error state after a component shutdown", "System Failure"),
]


def main():
    training_data = TRAINING_DATA + EXTRA_TRAINING_DATA

    X_train = [message for message, label in training_data]
    y_train = [label for message, label in training_data]

    X_test = [message for message, label in FINAL_TEST_DATA]
    y_test = [label for message, label in FINAL_TEST_DATA]

    model = Pipeline([
        ("tfidf", TfidfVectorizer(
            lowercase=True,
            strip_accents="unicode",
            ngram_range=(1, 2),
            sublinear_tf=True,
            min_df=1,
        )),
        ("classifier", LinearSVC(
            class_weight="balanced",
            random_state=42,
        )),
    ])

    model.fit(X_train, y_train)
    predictions = model.predict(X_test)

    output_dir = PROJECT_ROOT / "performance_results"
    output_dir.mkdir(exist_ok=True)

    report = classification_report(
        y_test,
        predictions,
        labels=CATEGORIES,
        zero_division=0,
        digits=4,
    )

    matrix = confusion_matrix(y_test, predictions, labels=CATEGORIES)
    accuracy = accuracy_score(y_test, predictions)

    result = [
        "========== FINAL CLASSIFIER EVALUATION ==========",
        f"Training samples: {len(training_data)}",
        f"Final test samples: {len(FINAL_TEST_DATA)}",
        f"Accuracy: {accuracy:.4f}",
        "",
        "CLASSIFICATION REPORT:",
        report,
        "CATEGORY ORDER:",
        str(CATEGORIES),
        "",
        "CONFUSION MATRIX:",
        str(matrix),
        "",
        "========== FINAL EVALUATION COMPLETE ==========",
    ]

    result_text = "\n".join(result)
    print(result_text)

    output_file = output_dir / "final_classifier_evaluation.txt"
    output_file.write_text(result_text, encoding="utf-8")
    print("\nResults saved to:", output_file)


if __name__ == "__main__":
    main()
