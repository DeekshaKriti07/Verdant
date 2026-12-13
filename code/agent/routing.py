"""Decide which requests are worth a model call, so a limited quota goes where it matters."""
import re

CUES = re.compile(
    r"creative|opening|headline|wording|copy\b|video|image|brief for|new ad|"
    r"\btest\b|experiment|pilot|compar", re.I)


def terms_matter(request, known_terms):
    """True when free-text economic terms can change the allocation."""
    return request["objective"] == "net_value" or bool(known_terms)


def needs_model(request):
    return request["objective"] == "net_value" or bool(CUES.search(request["question"]))
