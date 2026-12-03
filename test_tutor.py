import sys
from types import SimpleNamespace as N
from verify import find_first_breakpoint
from tutor import diagnose, TutorSession

lang = sys.argv[1] if len(sys.argv) > 1 else "English"
Q = "2x + 5 = 15"
steps = [N(number=1, written="2x + 5 = 15", sympy_form="2*x + 5 = 15"),
         N(number=2, written="2x = 15 + 5", sympy_form="2*x = 15 + 5"),
         N(number=3, written="2x = 20", sympy_form="2*x = 20"),
         N(number=4, written="x = 10", sympy_form="x = 10")]

bp = find_first_breakpoint("2*x + 5 = 15", steps)
dx = diagnose(Q, steps, bp)
print("BREAKPOINT: step", bp["step"], "|", dx.misconception_id, "|", dx.summary)

students = {
    "STUDENT A (quick)": ["Oh! The 5 should become minus 5. So 2x = 15 - 5 = 10."],
    "STUDENT B (confused)": ["I don't know",
                             "15 + 5 is 20 so I think it is right?",
                             "ok so we take 5 away from both sides, 2x = 10"],
}
for name, replies in students.items():
    print("\n==========", name, "==========")
    s = TutorSession(Q, steps, bp, dx, lang)
    for r in replies:
        print("\nTUTOR :", s.next_hint())
        print("STUDENT:", r)
        v = s.reply(r)
        print("  [verdict:", v.verdict, "-", v.note + "]")
        if v.verdict == "understood":
            break
    print("\nPROFILE:", s.learner_profile())
    print("PRACTICE:", s.practice_question())