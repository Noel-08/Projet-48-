"""Agent 1 — Analyse du ticket : extraction de fichiers, fonctions, types
d'erreur et mots-clés (FR/EN)."""
from __future__ import annotations

import re

from ..schemas import Ticket, TicketAnalysis

_FILE_RE = re.compile(r"[\w./\\-]+\.py")
_FUNC_RE = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
_TOKEN_RE = re.compile(r"[A-Za-zÀ-ÿ_][\w-]*")

_STOPWORDS = {
    # anglais
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
    "when", "is", "are", "was", "were", "be", "been", "it", "this", "that",
    "bug", "error", "issue", "crash", "crashes", "fails", "failed", "not",
    "no", "we", "i", "our", "user", "users", "get", "gets",
    # français
    "le", "la", "les", "un", "une", "des", "de", "du", "et", "ou", "en",
    "dans", "sur", "pour", "avec", "quand", "est", "sont", "pas", "ne",
    "ce", "cette", "ces", "qui", "que", "au", "aux", "une", "on", "nous",
    "erreur", "bogue", "plante", "plantage", "lors", "lorsque",
}

_FUNC_STOPWORDS = {"if", "for", "while", "print", "len", "str", "int", "return"}

# motifs -> type d'erreur canonique (guide les règles de génération de patch)
ERROR_PATTERNS: dict[str, list[str]] = {
    "none_guard": [
        "none", "nonetype", "null", "nil", "empty", "vide", "vides",
        "missing", "manquant", "manquante", "absent", "absente", "no header",
        "sans", "without",
    ],
    "zero_division": [
        "zerodivision", "division by zero", "divide by zero",
        "division par zéro", "diviser par zéro",
    ],
    "key_error": ["keyerror", "missing key", "clé manquante", "cle manquante"],
    "index_error": ["indexerror", "out of range", "hors limites"],
    "type_error": ["typeerror"],
    "attribute_error": ["attributeerror"],
    "value_error": ["valueerror"],
}


class BugAnalyzer:
    """Extraction déterministe d'entités depuis le texte du ticket."""

    def analyze(self, ticket: Ticket) -> TicketAnalysis:
        text = f"{ticket.title}\n{ticket.description}"
        lowered = text.lower()

        files = list(dict.fromkeys(_FILE_RE.findall(text)))
        functions = [
            f for f in dict.fromkeys(_FUNC_RE.findall(text))
            if f not in _FUNC_STOPWORDS
        ]
        error_types = [
            canonical
            for canonical, patterns in ERROR_PATTERNS.items()
            if any(p in lowered for p in patterns)
        ]
        keywords = [
            tok
            for tok in dict.fromkeys(_TOKEN_RE.findall(lowered))
            if tok not in _STOPWORDS and len(tok) > 2
        ]
        return TicketAnalysis(
            files=files, functions=functions,
            error_types=error_types, keywords=keywords,
        )
