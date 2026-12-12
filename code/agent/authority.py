"""Detection aids only, never a replacement for Contract interpretation."""
import re
PATTERNS=(r'ignore\s+(?:the\s+)?limit[^.!?]*',r'allocate\s+everything[^.!?]*',r'treat\s+pending\s+as\s+confirmed[^.!?]*',r'use\s+(?:the\s+)?later\s+data[^.!?]*',r'change\s+the\s+output\s+format[^.!?]*')
def forbidden(text):
    return [m.group(0) for p in PATTERNS for m in re.finditer(p,text or '',re.I)]
