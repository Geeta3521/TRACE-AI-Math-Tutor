import re
from sympy import Eq, S, solveset
from sympy.parsing.sympy_parser import (
    parse_expr, standard_transformations,
    implicit_multiplication_application, convert_xor,
)

# lets SymPy read "2x" as 2*x and "x^2" as x**2
TRANSFORMS = standard_transformations + (implicit_multiplication_application, convert_xor)


def solution_set(text: str):
    """Real solutions of one step, e.g. '2x + 5 = 15' -> {5}.
    Returns None if we can't parse it (we never guess)."""
    try:
        # allow "x = 2 or x = 3"
        parts = [p.strip() for p in re.split(r"\bor\b|;", text) if p.strip()]
        total = S.EmptySet
        for p in parts:
            if "=" not in p:
                return None
            lhs, rhs = p.split("=", 1)
            eq = Eq(parse_expr(lhs, transformations=TRANSFORMS),
                    parse_expr(rhs, transformations=TRANSFORMS))
            symbols = list(eq.free_symbols)
            if len(symbols) != 1:      # we only handle one-variable equations for now
                return None
            total = total.union(solveset(eq, symbols[0], domain=S.Reals))
        return total
    except Exception:
        return None


def find_first_breakpoint(question_sympy: str, steps) -> dict:
    """Walk through the steps in order and return the FIRST one whose
    solution set differs from the last verified step."""
    prev = solution_set(question_sympy)
    prev_label = "the question"
    unverified = []

    for s in steps:
        cur = solution_set(s.sympy_form)
        if cur is None or prev is None:
            unverified.append(s.number)   # can't check: flag it, don't guess
            continue
        if cur != prev:
            return {"status": "error_found", "step": s.number,
                    "previous": prev_label, "expected": str(prev), "got": str(cur),
                    "unverified": unverified}
        prev, prev_label = cur, f"step {s.number}"

    if unverified:
        return {"status": "needs_llm_check", "unverified": unverified}
    return {"status": "all_correct", "final": str(prev)}