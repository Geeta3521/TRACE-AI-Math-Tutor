import csv, os
from pydantic import BaseModel
from google.genai import types
from extract import extract_attempt, client, MODEL
from verify import find_first_breakpoint, solution_set


class Fallback(BaseModel):
    step: int
    reason: str


def llm_fallback(attempt) -> int:
    lines = "\n".join(f"Step {s.number}: {s.written}" for s in attempt.steps)
    r = client.models.generate_content(
        model=MODEL,
        contents=f"""Question: {attempt.question}
{lines}
Find the FIRST step that is mathematically wrong (does not follow from the step
before it). Return its number, or 0 if every step is correct.""",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Fallback, temperature=0))
    return r.parsed.step


rows, hits = [], 0
with open("eval/labels.csv", newline="") as f:
    for r in csv.DictReader(f):
        path = os.path.join("eval", r["file"])
        expected = int(r["expected_wrong_step"])
        method, got = "SymPy", "error"
        try:
            with open(path, "rb") as img:
                a = extract_attempt(img.read())
            bp = find_first_breakpoint(a.question_sympy, a.steps)
            if bp["status"] == "error_found":
                got = bp["step"]
            elif bp["status"] == "all_correct":
                got = 0
            else:
                got, method = llm_fallback(a), "AI fallback"
        except Exception as e:
            print("  error:", e)
            a = None
        ok = (got == expected)
        hits += ok
        rows.append((r["file"], r["mistake_type"], expected, got, method,
                     "PASS" if ok else "FAIL"))
        print(rows[-1])
        if not ok and a is not None:
            print("   question_sympy:", repr(a.question_sympy))
            for s in a.steps:
                print("   ", s.number, repr(s.written), "|", repr(s.sympy_form),
                      "| parsed:", solution_set(s.sympy_form))

lines = ["| File | Mistake type | Expected step | TRACE found | Method | Result |",
         "|---|---|---|---|---|---|"]
lines += [f"| {a} | {b} | {c} | {d} | {e} | {g} |" for a, b, c, d, e, g in rows]
lines.append(f"\n**Accuracy: {hits}/{len(rows)}**")
open("eval/results.md", "w").write("\n".join(lines))
print("\nSaved eval/results.md")