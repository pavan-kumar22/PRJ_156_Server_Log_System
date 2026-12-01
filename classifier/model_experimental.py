
"""Experimental log classifier. Does not modify the production model."""

from __future__ import annotations
import logging
from typing import Final

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


from classifier.model import CATEGORIES, TRAINING_DATA
from classifier.expanded_training_data import EXTRA_TRAINING_DATA

LOGGER = logging.getLogger(__name__)

EXPERIMENTAL_TRAINING_DATA: Final = (
    TRAINING_DATA + EXTRA_TRAINING_DATA
)


class LogClassifier:
    """Experimental TF-IDF and LinearSVC classifier."""

    def __init__(self) -> None:
        self.pipeline = Pipeline([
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

        self._train()

    def _train(self) -> None:
        messages = [
            message for message, label in EXPERIMENTAL_TRAINING_DATA
        ]
        labels = [
            label for message, label in EXPERIMENTAL_TRAINING_DATA
        ]

        self.pipeline.fit(messages, labels)

        LOGGER.info(
            "Experimental classifier trained with %d samples.",
            len(EXPERIMENTAL_TRAINING_DATA),
        )

    def predict(self, message: str) -> tuple[str, float]:
        prediction = self.pipeline.predict([message])[0]

        decision_scores = self.pipeline.decision_function([message])[0]

        max_score = float(max(decision_scores))
        confidence = 1.0 / (1.0 + pow(2.718281828, -max_score))

        return prediction, round(confidence, 4)
