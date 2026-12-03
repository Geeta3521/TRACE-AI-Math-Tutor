import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel
import time
from google.genai import errors

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-2.5-flash"


class Step(BaseModel):
    number: int
    written: str       # exactly what the student wrote
    sympy_form: str    # same step in SymPy format, e.g. "2*x + 5 = 15" ("" if not maths)
    box_2d: list[int]  # [ymin, xmin, ymax, xmax], scaled 0-1000


class Attempt(BaseModel):
    question: str
    question_sympy: str
    steps: list[Step]


PROMPT = """You are reading a photo of a Class 10 maths question and a student's
handwritten attempt.

1. Find the question and transcribe it.
2. Transcribe EVERY line of the student's working, in order, one step per line.
3. Transcribe exactly what is written. Do NOT fix mistakes, do NOT solve anything.
   If the student wrote a wrong step, keep it wrong.
4. For each step also give 'sympy_form': plain text a Python maths library can
   parse. Use * for multiplication, ** for powers, and a single = for equations.
   No LaTeX. If a line is words rather than maths, use "".
5. For each step give box_2d: the bounding box of that line in the image as
   [ymin, xmin, ymax, xmax], with values from 0 to 1000.
"""


def extract_attempt(image_bytes: bytes, mime: str = "image/jpeg") -> Attempt:

    for attempt in range(3):
        try:
            resp = client.models.generate_content(
                model=MODEL,
                contents=[
                    types.Part.from_bytes(
                        data=image_bytes,
                        mime_type=mime
                    ),
                    PROMPT
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=Attempt,
                    temperature=0,
                ),
            )

            if resp.parsed is None:
                raise ValueError("Gemini returned no structured response")

            return resp.parsed

        except errors.ServerError:
            if attempt == 2:
                raise

            wait = 5 * (attempt + 1)
            print(f"Gemini busy. Retrying in {wait} seconds...")
            time.sleep(wait)

    raise RuntimeError("Gemini request failed")