import sys
from pathlib import Path

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

from classifier.model import LogClassifier, CATEGORIES
# Independent messages: do not add these to TRAINING_DATA.
TEST_DATA = [
    # Routine Audit
    ("Portal generated a student enrollment receipt", "Routine Audit"),
    ("Administrator reviewed the submitted application", "Routine Audit"),
    ("User permissions updated successfully", "Routine Audit"),
    ("Academic records exported without errors", "Routine Audit"),
    ("Identity verification completed for applicant", "Routine Audit"),
    ("The payment confirmation was recorded", "Routine Audit"),
    ("Audit report generated for the current session", "Routine Audit"),
    ("Student document preview loaded successfully", "Routine Audit"),
    ("Account profile changes saved", "Routine Audit"),
    ("The certificate request was registered", "Routine Audit"),

    # Performance Degradation
    ("Database connection pool is nearing exhaustion", "Performance Degradation"),
    ("Requests are accumulating in the processing queue", "Performance Degradation"),
    ("The portal is responding beyond its normal time", "Performance Degradation"),
    ("CPU saturation is slowing API operations", "Performance Degradation"),
    ("Payment transactions are experiencing processing delays", "Performance Degradation"),
    ("The database query execution duration has increased", "Performance Degradation"),
    ("Concurrent requests are causing service slowdown", "Performance Degradation"),
    ("The response time of the enrollment endpoint has deteriorated", "Performance Degradation"),
    ("Worker threads are taking longer to finish tasks", "Performance Degradation"),
    ("Gateway requests are exceeding the configured timeout", "Performance Degradation"),

    # Security Threat
    ("An administrator account attempted access from an unknown location", "Security Threat"),
    ("Repeated credential guessing was observed on the portal", "Security Threat"),
    ("A request attempted to access another student's records", "Security Threat"),
    ("The system detected a forged authentication credential", "Security Threat"),
    ("Unusual privilege escalation activity was recorded", "Security Threat"),
    ("A protected endpoint received an unauthorized request", "Security Threat"),
    ("Multiple suspicious session creation attempts were detected", "Security Threat"),
    ("An unexpected modification attempt targeted restricted records", "Security Threat"),
    ("The access control system blocked an untrusted request", "Security Threat"),
    ("An unknown client attempted to enumerate user accounts", "Security Threat"),

    # System Failure
    ("The database driver could not establish a connection", "System Failure"),
    ("The application terminated during initialization", "System Failure"),
    ("Persistent storage became inaccessible to the portal", "System Failure"),
    ("The authentication component stopped responding", "System Failure"),
    ("A backend worker exited unexpectedly", "System Failure"),
    ("The document repository failed to mount", "System Failure"),
    ("The service process terminated after an internal exception", "System Failure"),
    ("The application failed while loading its configuration", "System Failure"),
    ("The database engine stopped accepting connections", "System Failure"),
    ("The portal encountered an unrecoverable runtime error", "System Failure"),
]


def main():
    model = LogClassifier()

    messages = [item[0] for item in TEST_DATA]
    actual = [item[1] for item in TEST_DATA]

    predictions = [
        model.predict(message)[0]
        for message in messages
    ]

    print("\n========== INDEPENDENT CLASSIFIER EVALUATION ==========")
    print("Total independent test samples:", len(TEST_DATA))
    print("Training samples:", 83)
    print("Test samples:", len(TEST_DATA))

    print("\nACCURACY:")
    print(f"{accuracy_score(actual, predictions):.4f}")

    print("\nCLASSIFICATION REPORT:")
    print(
        classification_report(
            actual,
            predictions,
            labels=CATEGORIES,
            zero_division=0,
            digits=4,
        )
    )

    print("\nCONFUSION MATRIX:")
    print("Category order:", CATEGORIES)
    print(confusion_matrix(actual, predictions, labels=CATEGORIES))

    print("\nINDIVIDUAL PREDICTIONS:")
    for message, expected, predicted in zip(
        messages, actual, predictions
    ):
        result = "CORRECT" if expected == predicted else "INCORRECT"
        print(f"\n[{result}]")
        print("Message:", message)
        print("Expected:", expected)
        print("Predicted:", predicted)

    print("\n========== EVALUATION COMPLETE ==========")


if __name__ == "__main__":
    main()
