
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
)

from classifier.model import TRAINING_DATA, CATEGORIES
from test_independent_classifier import TEST_DATA


# New training examples, separate from the independent test set.
EXTRA_TRAINING_DATA = [
    # Routine Audit
    ("The enrollment receipt was issued to the applicant", "Routine Audit"),
    ("Registrar approved the student's submitted documents", "Routine Audit"),
    ("User account settings were successfully updated", "Routine Audit"),
    ("The academic transcript was retrieved by staff", "Routine Audit"),
    ("A new faculty record was created in the portal", "Routine Audit"),
    ("The application status was viewed by the administrator", "Routine Audit"),
    ("The requested certificate was generated", "Routine Audit"),
    ("Student contact information was saved", "Routine Audit"),
    ("The payment receipt was archived successfully", "Routine Audit"),
    ("An audit entry was recorded for the account update", "Routine Audit"),

    # Performance Degradation
    ("Memory pressure is increasing request processing duration", "Performance Degradation"),
    ("The application queue is growing due to slow consumers", "Performance Degradation"),
    ("Database connection acquisition is taking longer than expected", "Performance Degradation"),
    ("The API throughput has dropped below its normal level", "Performance Degradation"),
    ("Slow disk operations are delaying transaction completion", "Performance Degradation"),
    ("The web server is experiencing elevated request duration", "Performance Degradation"),
    ("Background jobs are falling behind their scheduled execution", "Performance Degradation"),
    ("The payment gateway is taking excessive time to respond", "Performance Degradation"),
    ("Resource contention is reducing application throughput", "Performance Degradation"),
    ("The service is processing fewer requests per second", "Performance Degradation"),

    # Security Threat
    ("A user attempted to access an administrative control panel without permission", "Security Threat"),
    ("The login service detected a password spraying pattern", "Security Threat"),
    ("A client submitted a manipulated session identifier", "Security Threat"),
    ("Restricted student information was requested by an unauthorized account", "Security Threat"),
    ("An unexpected role assignment may indicate privilege abuse", "Security Threat"),
    ("The firewall recorded repeated probing of protected routes", "Security Threat"),
    ("A suspicious request attempted to bypass access validation", "Security Threat"),
    ("An account attempted to retrieve records outside its assigned scope", "Security Threat"),
    ("The system detected an abnormal sequence of authentication failures", "Security Threat"),
    ("An external client attempted to exploit an exposed administrative route", "Security Threat"),

    # System Failure
    ("The database process exited before completing startup", "System Failure"),
    ("The web application could not initialize its service dependencies", "System Failure"),
    ("The storage subsystem returned an unrecoverable I/O error", "System Failure"),
    ("The authentication module encountered a fatal exception", "System Failure"),
    ("A required backend component failed its initialization check", "System Failure"),
    ("The application process stopped after exhausting available memory", "System Failure"),
    ("The database server rejected connections after an unexpected shutdown", "System Failure"),
    ("The document processing worker terminated with an internal error", "System Failure"),
    ("The service failed to load its required runtime module", "System Failure"),
    ("The portal backend entered a failed state after startup", "System Failure"),
]


def main():
    training_data = TRAINING_DATA + EXTRA_TRAINING_DATA

    X_train = [item[0] for item in training_data]
    y_train = [item[1] for item in training_data]

    X_test = [item[0] for item in TEST_DATA]
    y_test = [item[1] for item in TEST_DATA]

    experimental_model = Pipeline([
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

    experimental_model.fit(X_train, y_train)
    predictions = experimental_model.predict(X_test)

    print("\n========== EXPERIMENTAL CLASSIFIER RESULTS ==========")
    print("Original training samples:", len(TRAINING_DATA))
    print("Additional training samples:", len(EXTRA_TRAINING_DATA))
    print("Total training samples:", len(training_data))
    print("Independent test samples:", len(TEST_DATA))

    print("\nACCURACY:")
    print(f"{accuracy_score(y_test, predictions):.4f}")

    print("\nCLASSIFICATION REPORT:")
    print(classification_report(
        y_test,
        predictions,
        labels=CATEGORIES,
        zero_division=0,
        digits=4,
    ))

    print("\nCONFUSION MATRIX:")
    print("Category order:", CATEGORIES)
    print(confusion_matrix(
        y_test,
        predictions,
        labels=CATEGORIES,
    ))

    print("\n========== EXPERIMENT COMPLETE ==========")


if __name__ == "__main__":
    main()
