from collections import Counter, defaultdict
from collections.abc import Sequence
import math
import re
from typing import TypeAlias, TypedDict


EXPENSE_CATEGORIES = (
    "Housing",
    "Utilities",
    "Groceries",
    "Dining",
    "Transportation",
    "Health",
    "Shopping",
    "Entertainment",
    "Education",
    "Travel",
    "Subscriptions",
    "Other",
)

LabeledExpense: TypeAlias = tuple[str, str | None, str]
MIN_PERSONAL_TRAINING_EXAMPLES = 6


class ExpensePrediction(TypedDict):
    category: str
    source: str
    confidence: float | None
    training_samples: int


_CATEGORY_KEYWORDS: tuple[tuple[str, Sequence[str]], ...] = (
    ("Housing", ("rent", "mortgage", "landlord", "property tax")),
    ("Utilities", ("electric", "electricity", "water bill", "gas bill", "internet", "utility")),
    ("Groceries", ("grocery", "groceries", "supermarket", "produce", "market")),
    ("Dining", ("restaurant", "cafe", "coffee", "lunch", "dinner", "takeout", "food delivery")),
    ("Transportation", ("fuel", "petrol", "diesel", "uber", "lyft", "taxi", "bus", "metro", "parking")),
    ("Health", ("doctor", "hospital", "pharmacy", "medicine", "dental", "clinic")),
    ("Shopping", ("clothing", "shoes", "retail", "amazon", "store", "shopping")),
    ("Entertainment", ("movie", "cinema", "concert", "game", "theatre")),
    ("Education", ("course", "tuition", "textbook", "school", "university")),
    ("Travel", ("hotel", "flight", "airfare", "vacation", "airbnb")),
    ("Subscriptions", ("subscription", "netflix", "spotify", "streaming", "membership")),
)


def classify_expense(title: str, notes: str | None = None) -> str:
    text = f"{title} {notes or ''}".casefold()
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return category
    return "Other"


def predict_expense_category(
    title: str,
    notes: str | None,
    labeled_examples: Sequence[LabeledExpense],
) -> ExpensePrediction:
    examples = [
        (example_title, example_notes, category)
        for example_title, example_notes, category in labeled_examples
        if category in EXPENSE_CATEGORIES
    ]
    categories = {category for _, _, category in examples}
    if len(examples) >= MIN_PERSONAL_TRAINING_EXAMPLES and len(categories) >= 2:
        category, confidence = _naive_bayes_prediction(
            title,
            notes,
            examples,
        )
        return {
            "category": category,
            "source": "personalized_model",
            "confidence": round(confidence, 4),
            "training_samples": len(examples),
        }

    return {
        "category": classify_expense(title, notes),
        "source": "keyword_rules",
        "confidence": None,
        "training_samples": len(examples),
    }


def _naive_bayes_prediction(
    title: str,
    notes: str | None,
    examples: Sequence[LabeledExpense],
) -> tuple[str, float]:
    category_counts: Counter[str] = Counter()
    token_counts: dict[str, Counter[str]] = defaultdict(Counter)
    token_totals: Counter[str] = Counter()
    vocabulary: set[str] = set()

    for example_title, example_notes, category in examples:
        tokens = _tokens(f"{example_title} {example_notes or ''}")
        category_counts[category] += 1
        token_counts[category].update(tokens)
        token_totals[category] += len(tokens)
        vocabulary.update(tokens)

    query_tokens = Counter(_tokens(f"{title} {notes or ''}"))
    vocabulary_size = max(len(vocabulary), 1)
    category_names = sorted(category_counts)
    total_examples = len(examples)
    log_scores: dict[str, float] = {}

    for category in category_names:
        score = math.log(category_counts[category] / total_examples)
        denominator = token_totals[category] + vocabulary_size
        for token, count in query_tokens.items():
            if token in vocabulary:
                token_probability = (
                    token_counts[category][token] + 1
                ) / denominator
                score += count * math.log(token_probability)
        log_scores[category] = score

    best_category = max(category_names, key=log_scores.__getitem__)
    highest_score = log_scores[best_category]
    normalized_scores = {
        category: math.exp(score - highest_score)
        for category, score in log_scores.items()
    }
    confidence = normalized_scores[best_category] / sum(normalized_scores.values())
    return best_category, confidence


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]{2,}", text.casefold())