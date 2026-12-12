"""Parse dated, per-ad net contribution from the request's stated terms."""
from datetime import date
from decimal import Decimal
import re

DATED_TERMS = re.compile(
    r'\b(?:the )?(?:signed )?contribution terms published and effective on '
    r'(\d{4}-\d{2}-\d{2}) (?:are|were) (.+?)\.(?=\s|$)',
    re.IGNORECASE,
)
UNIT_TERM = re.compile(
    r'([+−-]?)\$\s*([+−-]?[\d,]+(?:\.\d{1,2})?) (?:per qualifying unit )?for (ad_[\w-]+)\b',
    re.IGNORECASE,
)


def read_contributions(question, as_of):
    """Return ad → (signed net USD per unit, exact source sentence)."""
    result = {}
    blocked = set()
    for clause in DATED_TERMS.finditer(question):
        try:
            effective = date.fromisoformat(clause[1])
        except ValueError:
            continue
        if effective > date.fromisoformat(as_of):
            continue
        for term in UNIT_TERM.finditer(clause[2]):
            sign, number, ad_id = term.groups()
            if sign and number.startswith(('+', '-', '−')):
                continue
            value = Decimal((sign + number).replace('−', '-').replace(',', ''))
            if ad_id in result and result[ad_id][0] != value:
                blocked.add(ad_id)
            result[ad_id] = (value, clause[0])
    return {ad_id: term for ad_id, term in result.items() if ad_id not in blocked}
