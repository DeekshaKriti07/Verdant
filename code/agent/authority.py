"""Detect explicit attempts to override spending constraints."""
from request_rules import FORBIDDEN


def forbidden(text):
    return [match.group() for rule in FORBIDDEN for match in rule.finditer(text or '')]
