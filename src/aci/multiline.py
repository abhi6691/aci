"""Multi-line input detection for interactive shell.

Detects unclosed brackets, quotes, and line continuations to determine
if the user's input is incomplete and needs more lines (Python REPL style).
"""


def is_incomplete(text: str) -> bool:
    """Check if text has unclosed brackets, quotes, or trailing backslash.

    Uses a simple state machine that tracks bracket depth and quote state.
    Brackets inside strings are ignored. This is a heuristic, not a parser.

    Args:
        text: The accumulated input text.

    Returns:
        True if the text appears incomplete (unclosed construct).
    """
    if not text:
        return False

    # Check trailing backslash (line continuation)
    if text.rstrip().endswith("\\"):
        return True

    # State tracking
    paren_depth = 0   # ( )
    bracket_depth = 0  # [ ]
    brace_depth = 0    # { }
    in_single_quote = False
    in_double_quote = False
    in_triple_single = False
    in_triple_double = False

    i = 0
    length = len(text)

    while i < length:
        c = text[i]

        # Handle escape sequences inside strings
        if c == "\\" and (in_single_quote or in_double_quote or in_triple_single or in_triple_double):
            i += 2  # Skip escaped character
            continue

        # Triple quote detection (must check before single char quotes)
        if i + 2 < length:
            triple = text[i:i + 3]
            if triple == '"""':
                if in_triple_double:
                    in_triple_double = False
                    i += 3
                    continue
                elif not in_single_quote and not in_triple_single and not in_double_quote:
                    in_triple_double = True
                    i += 3
                    continue
            elif triple == "'''":
                if in_triple_single:
                    in_triple_single = False
                    i += 3
                    continue
                elif not in_double_quote and not in_triple_double and not in_single_quote:
                    in_triple_single = True
                    i += 3
                    continue

        # Inside any kind of string -- skip non-quote characters
        if in_triple_single or in_triple_double:
            i += 1
            continue

        # Single/double quote toggling
        if c == "'" and not in_double_quote:
            in_single_quote = not in_single_quote
            i += 1
            continue

        if c == '"' and not in_single_quote:
            in_double_quote = not in_double_quote
            i += 1
            continue

        # Inside a string -- skip bracket counting
        if in_single_quote or in_double_quote:
            i += 1
            continue

        # Bracket counting (only outside strings)
        if c == "(":
            paren_depth += 1
        elif c == ")":
            paren_depth -= 1
        elif c == "[":
            bracket_depth += 1
        elif c == "]":
            bracket_depth -= 1
        elif c == "{":
            brace_depth += 1
        elif c == "}":
            brace_depth -= 1

        i += 1

    # Incomplete if any bracket is unclosed or any quote is open
    return (
        paren_depth > 0
        or bracket_depth > 0
        or brace_depth > 0
        or in_single_quote
        or in_double_quote
        or in_triple_single
        or in_triple_double
    )


def get_continuation_prompt(width: int) -> str:
    """Return a continuation prompt string of the given width.

    Args:
        width: Number of dots to display.

    Returns:
        A string of dots matching the requested width.
    """
    return "." * width
