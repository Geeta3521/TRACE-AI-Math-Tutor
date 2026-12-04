# TRACE: Think, Recognize, Analyse, Correct, Evolve

An AI maths tutor for Class 10 students. TRACE doesn't print the answer. It shows the student the exact line where their own thinking broke, then guides them to fix it themselves, in English, Hindi or Kannada.

## The problem I wanted to solve

Most AI maths tools ignore what the student wrote and print a perfect solution. The student copies it and forgets it. A good teacher does something different: they point at one line in the notebook and ask a question. TRACE tries to do that.

## What TRACE does

1. The student uploads a photo of a question and their handwritten attempt, and picks a language.
2. Gemini reads the handwriting into numbered steps. It is told to copy exactly what is written and never to correct mistakes.
3. SymPy checks every step. A valid algebra step never changes the solution set of an equation, so the first step that changes it is the first error.
4. TRACE draws a red mark around that line on the student's own photo.
5. A tutor starts a conversation using progressive hints. It judges each reply from the student and adapts.
6. When the student fixes the step, TRACE shows a short learner profile and a practice question that tests the same misconception.

## Setup

1. Clone this repository and open the folder.
2. Create and activate a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\activate        (Windows)
   source venv/bin/activate     (Mac/Linux)
   ```
3. Install the requirements:
   ```
   pip install -r requirements.txt
   ```
4. Get a free API key from https://aistudio.google.com. Copy `.env.example` to a new file called `.env` and put your key in it:
   ```
   GEMINI_API_KEY=your_key_here
   ```
   The `.env` file is ignored by git, so no key is committed.
5. Run the app:
   ```
   streamlit run app.py
   ```
6. Open http://localhost:8501, upload a photo of a handwritten solution, and click "Check my solution".

## Project structure

| File | Purpose |
|---|---|
| `extract.py` | Sends the photo to Gemini and returns each step with its position in the image |
| `verify.py` | Checks each step with SymPy and finds the first step that breaks |
| `tutor.py` | Misconception label, hint ladder, reply judging, practice question, language |
| `app.py` | Streamlit interface that joins everything and draws the red mark |
| `run_eval.py` | Runs the evaluation on the images in `eval/` and writes `eval/results.md` |

## My approach

**SymPy decides what is wrong wherever it can, not the AI.** Language models can sound sure and still be wrong about maths. So Gemini only reads the handwriting. The decision on correctness is made by SymPy wherever it can parse the steps, and it gives the same answer every time. When SymPy can't parse a step, it refuses to guess, and TRACE falls back to AI judgement and labels that result as lower confidence.

**Only the first error matters.** Later steps often depend on an earlier mistake, so TRACE marks only the first step where the solution set changes, like a teacher's pen mark.

**Hints get stronger only when the student fails.** The tutor starts with a small nudge, then names the idea, then gives a smaller problem with simple everyday numbers, then a worked example with different numbers. If the student repeats the same mistake, it is told to use a completely different explanation. This is how a quick student and a confused student get different paths. The corrected step is shown only if the student is still stuck after four hints and presses the "I'm stuck" button.

**The correct step stays hidden.** The tutor model is given the correct step so its hints are accurate, but it is told never to reveal it or the final answer.

**Misconceptions come from a fixed list.** Gemini must pick a label such as `transposition_sign` or `factor_signs`, so the labels are consistent and can be counted.

**Language.** The tutor replies in English, Hindi or Kannada in simple spoken language, using everyday examples rather than translating word for word.

## Evaluation

I tested TRACE on 10 solutions: 3 fully correct and 7 with one deliberate mistake of different types (sign on moving a term, bracket not distributed, wrong factorising signs, dividing only one term, arithmetic slip). The images were generated with a handwriting-style font and added tilt, shadow and noise, so they are easier than real phone photos. The images and the expected answers are in the `eval/` folder (`labels.csv`). Running `python run_eval.py` reruns the test and writes the per-image results and the overall accuracy to `eval/results.md`.

**Result: 10/10 correct.** SymPy decided 5 of the 10 on its own. For the other 5, SymPy could not parse at least one step, so TRACE used its AI-judgement fallback (and labels this as lower confidence in the app). So the deterministic checker alone covered half of this test set, and the fallback covered the rest. I have not yet investigated exactly which step formats SymPy fails to parse, and improving that coverage is my next step.

The full per-image table is in `eval/results.md`.

The evaluation only measures one thing: whether TRACE finds the correct first wrong step (or correctly reports that every step is right). It does not measure the quality of the hints.

## Limitations

- Handles one-variable equations (linear and quadratic) only. It does not check geometry, graphs or word problems.
- Handwriting recognition can misread a symbol, which can cause a wrong flag.
- If a step can't be parsed by SymPy, TRACE uses AI judgement and labels it as lower confidence.
- In my evaluation, SymPy could verify only 5 of 10 solutions by itself. The rest relied on the AI fallback, which can be wrong.
- The judgement of the student's replies is made by an AI and can occasionally be wrong.
- The evaluation set is small (10 samples) and computer-generated, not real student handwriting, so it shows the approach works but is not proof of accuracy on real photos, which is likely lower.
- Hindi and Kannada replies have not yet been reviewed by a native speaker, so some wording may sound unnatural.

## Credits

- [Streamlit](https://streamlit.io), [SymPy](https://www.sympy.org), [Pillow](https://python-pillow.org), [pydantic](https://docs.pydantic.dev), [python-dotenv](https://github.com/theskumar/python-dotenv), and the [google-genai](https://github.com/googleapis/python-genai) SDK.
- Handwriting reading and tutoring text use Google Gemini (`gemini-2.5-flash`).
- I used an AI assistant to debug the code. I can explain every part of it.
