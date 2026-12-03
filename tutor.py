import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai import errors
from pydantic import BaseModel, Field
import time

# --------------------------------------------------
# 1. GEMINI CONFIGURATION
# --------------------------------------------------

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY not found in .env file")

client = genai.Client(api_key=API_KEY)

MODEL = "gemini-2.5-flash"


# --------------------------------------------------
# 2. MISCONCEPTION DATABASE
# --------------------------------------------------

MISCONCEPTIONS = {
    "transposition_sign":
        "Moves a term across '=' without changing its sign",

    "one_side_only":
        "Does an operation on only one side of the equation",

    "distribution":
        "Multiplies only the first term when removing brackets",

    "square_of_sum":
        "Thinks (a+b)^2 = a^2 + b^2",

    "factor_signs":
        "Chooses wrong signs when factorising",

    "partial_division":
        "Divides only one term when dividing both sides",

    "formula_misuse":
        "Uses a mathematical formula incorrectly",

    "arithmetic_slip":
        "Uses the correct method but makes a calculation error",

    "other":
        "None of the above"
}


# --------------------------------------------------
# 3. HINT LEVELS
# --------------------------------------------------

LEVELS = {
    1: """
    Give a tiny nudge.
    Point towards the incorrect line.
    Ask ONE guiding question.
    Do not explain the answer.
    """,

    2: """
    Give a more specific hint.
    Explain the mathematical concept involved.
    Do not correct the student's equation.
    """,

    3: """
    Break the concept into a smaller problem.
    Use an everyday example with different numbers.
    Ask the student to apply the idea.
    """,

    4: """
    Fully solve ONE similar example using different numbers.
    Explain each operation.
    Then ask the student to correct their own original step.
    Never reveal the original answer.
    """
}


# --------------------------------------------------
# 4. PYDANTIC RESPONSE SCHEMAS
# --------------------------------------------------

class Diagnosis(BaseModel):
    misconception_id: str
    summary: str
    correct_step: str


class Verdict(BaseModel):
    verdict: str
    note: str


# --------------------------------------------------
# 5. GEMINI REQUEST WITH RETRY
# --------------------------------------------------

def ask_gemini(prompt, schema=None, temperature=0):

    config = {
        "temperature": temperature
    }

    if schema:
        config.update({
            "response_mime_type": "application/json",
            "response_schema": schema
        })

    for attempt in range(3):

        try:

            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(**config)
            )

            if schema:

                if response.parsed is None:
                    raise ValueError(
                        "Gemini returned an empty structured response"
                    )

                return response.parsed

            if not response.text:
                raise ValueError("Gemini returned an empty response")

            return response.text.strip()

        except errors.ServerError:

            if attempt == 2:
                raise

            wait = 5 * (attempt + 1)

            print(f"Gemini busy. Retrying in {wait} seconds...")

            time.sleep(wait)


# --------------------------------------------------
# 6. LANGUAGE SETTINGS
# --------------------------------------------------

LANG_RULE = {

    "English":
        "Reply in simple English suitable for Class 10 students.",

    "Hindi":
        """
        Reply in simple, natural spoken Hindi using Devanagari.
        Use everyday examples.
        Keep mathematical symbols and numbers unchanged.
        """,

    "Kannada":
        """
        Reply in simple, natural spoken Kannada using Kannada script.
        Use everyday examples.
        Keep mathematical symbols and numbers unchanged.
        """
}


# --------------------------------------------------
# 7. MISCONCEPTION DIAGNOSIS
# --------------------------------------------------

def diagnose(question, steps, bp):

    lines = "\n".join(
        f"Step {s.number}: {s.written}"
        for s in steps
    )

    options = "\n".join(
        f"{key}: {value}"
        for key, value in MISCONCEPTIONS.items()
    )

    prompt = f"""
You are a Class 10 mathematics error diagnosis system.

QUESTION:
{question}

STUDENT'S WORK:
{lines}

The mathematical verification engine identified
Step {bp['step']} as the first incorrect step.

Choose the single best misconception ID.

AVAILABLE MISCONCEPTIONS:
{options}

Return:

1. misconception_id:
   Select one ID from the supplied list.

2. summary:
   Write ONE sentence in plain, clear English.
   Explain exactly what the student did wrong and why.

3. correct_step:
   Give the mathematically correct version of
   Step {bp['step']}.

IMPORTANT:
- Never modify the original student work.
- Diagnose the first incorrect step only.
- Do not invent mathematical mistakes.
- Keep explanations appropriate for Class 10.
"""

    result = ask_gemini(
        prompt,
        schema=Diagnosis,
        temperature=0
    )

    if result.misconception_id not in MISCONCEPTIONS:
        result.misconception_id = "other"

    return result


# --------------------------------------------------
# 8. ADAPTIVE TUTOR SESSION
# --------------------------------------------------

class TutorSession:

    def __init__(
        self,
        question,
        steps,
        bp,
        diagnosis,
        language="English"
    ):

        if language not in LANG_RULE:
            raise ValueError("Unsupported language")

        self.q = question
        self.steps = steps
        self.bp = bp
        self.dx = diagnosis

        self.language = language

        self.level = 0
        self.same_mistake = 0

        self.history = []

        self._last_hint = None

    # ------------------------------------------------
    # 9. GENERATE NEXT HINT
    # ------------------------------------------------

    def next_hint(self):

        if self.level >= 4:
            return (
                "You've reached the final hint. "
                "Try correcting the step using what you've learned."
            )

        self.level += 1

        wrong = next(
            s.written
            for s in self.steps
            if s.number == self.bp["step"]
        )

        past = "\n".join(
            f"Tutor: {hint}\n"
            f"Student: {reply}\n"
            f"Verdict: {verdict}"
            for hint, reply, verdict in self.history
        )

        if not past:
            past = "No previous conversation."

        extra = ""

        if self.same_mistake:

            extra = """
The student repeated the same mistake.
Use a completely different teaching approach.
Do not repeat previous explanations.
"""

        prompt = f"""
You are a patient and encouraging Class 10 mathematics teacher.

QUESTION:
{self.q}

INCORRECT STEP:
{wrong}

MISCONCEPTION:
{self.dx.summary}

HIDDEN CORRECT STEP:
{self.dx.correct_step}

NEVER reveal the hidden correct step or final answer.

PREVIOUS CONVERSATION:
{past}

HINT LEVEL {self.level}:
{LEVELS[self.level]}

{extra}

LANGUAGE:
{LANG_RULE[self.language]}

Rules:
- Keep your response under 60 words.
- Be encouraging.
- Focus on the identified misconception.
- End with exactly one question.
"""

        hint = ask_gemini(
            prompt,
            temperature=0.3
        )

        self._last_hint = hint

        return hint

    # ------------------------------------------------
    # 10. EVALUATE STUDENT RESPONSE
    # ------------------------------------------------

    def reply(self, student_text):

        if not self._last_hint:
            raise RuntimeError(
                "Call next_hint() before reply()."
            )

        if not student_text.strip():
            raise ValueError("Student response cannot be empty")

        prompt = f"""
You are evaluating a Class 10 student's understanding.

MISCONCEPTION:
{self.dx.summary}

HIDDEN CORRECT STEP:
{self.dx.correct_step}

TUTOR'S LAST HINT:
{self._last_hint}

STUDENT RESPONSE:
{student_text}

Choose exactly one verdict:

understood:
Student demonstrates the correct mathematical idea.

partly:
Student understands some of the concept but is incomplete.

same_mistake:
Student repeats the original misconception.

confused:
Student does not understand or gives an unrelated response.

IMPORTANT:
- Evaluate mathematical understanding, not just keywords.
- Do not mark an incorrect mathematical statement as understood.
- A correct answer without explanation may be partly understood
  if conceptual understanding is unclear.
- Accept equivalent mathematically correct expressions.
- Give a short, supportive note.

"""

        result = ask_gemini(
            prompt,
            schema=Verdict,
            temperature=0
        )

        allowed = {
            "understood",
            "partly",
            "same_mistake",
            "confused"
        }

        if result.verdict not in allowed:
            result.verdict = "confused"

        self.history.append((
            self._last_hint,
            student_text,
            result.verdict
        ))

        if result.verdict == "same_mistake":
            self.same_mistake += 1

        return result

    # ------------------------------------------------
    # 11. STUDENT LEARNING PROFILE
    # ------------------------------------------------

    def learner_profile(self):

        hints = len(self.history)

        if not hints:
            return "Learning session not started."

        if (
            hints == 1
            and self.history[0][2] == "understood"
        ):
            return "Quick learner: understood after one hint."

        if self.same_mistake:

            return (
                f"Needs support: repeated the mistake "
                f"{self.same_mistake} times and needed "
                f"{hints} hints."
            )

        return (
            f"Steady learner: needed {hints} hints."
        )

    # ------------------------------------------------
    # 12. GENERATE PRACTICE QUESTION
    # ------------------------------------------------

    def practice_question(self):

        prompt = f"""
You are creating a mathematics practice question
for a Class 10 student.

IDENTIFIED MISCONCEPTION:
{self.dx.summary}

ORIGINAL QUESTION:
{self.q}

Create ONE new practice question that tests
exactly the same mathematical concept.

Rules:

1. Use different numbers.
2. Do not provide the answer.
3. Do not show the solution.
4. Keep the difficulty appropriate for Class 10.
5. Use simple language.
6. Encourage independent problem solving.

LANGUAGE:
{LANG_RULE[self.language]}
"""

        return ask_gemini(
            prompt,
            temperature=0.3
        )