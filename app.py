import io
import streamlit as st
from PIL import Image, ImageDraw, ImageOps
from pydantic import BaseModel

from extract import extract_attempt
from verify import find_first_breakpoint
from tutor import diagnose, TutorSession
from extract import client, MODEL
from google.genai import types

st.set_page_config(page_title="TRACE", page_icon="🧭", layout="wide")


class Fallback(BaseModel):
    step: int      # 0 means every step is correct
    reason: str


def prepare_image(file) -> Image.Image:
    # fix phone-photo rotation and shrink, so Gemini's boxes match what we draw on
    img = ImageOps.exif_transpose(Image.open(file)).convert("RGB")
    img.thumbnail((1600, 1600))
    return img


def to_jpeg_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def red_pen(img: Image.Image, step) -> Image.Image:
    """Draw a teacher-style red mark around ONE step."""
    out = img.copy()
    d = ImageDraw.Draw(out)
    w, h = out.size
    ymin, xmin, ymax, xmax = step.box_2d
    pad = 0.015 * w
    box = (xmin / 1000 * w - pad, ymin / 1000 * h - pad,
           xmax / 1000 * w + pad, ymax / 1000 * h + pad)
    d.rounded_rectangle(box, radius=18, outline="red", width=max(4, w // 200))
    return out


def llm_fallback(attempt) -> Fallback:
    lines = "\n".join(f"Step {s.number}: {s.written}" for s in attempt.steps)
    r = client.models.generate_content(
        model=MODEL,
        contents=f"""Question: {attempt.question}
{lines}
Find the FIRST step that is mathematically wrong (does not follow from the step
before it). Return its number, or 0 if every step is correct.""",
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=Fallback,
            temperature=0,
        ),
    )
    return r.parsed


def analyze(img: Image.Image, lang: str) -> dict:
    attempt = extract_attempt(to_jpeg_bytes(img))
    bp = find_first_breakpoint(attempt.question_sympy, attempt.steps)
    method = "SymPy (deterministic)"

    if bp["status"] == "needs_llm_check":
        fb = llm_fallback(attempt)
        method = "AI judgement (lower confidence: SymPy could not parse some steps)"
        valid = {s.number for s in attempt.steps}
        if fb.step in valid:
            bp = {"status": "error_found", "step": fb.step,
                  "expected": "n/a", "got": "n/a", "unverified": bp["unverified"]}
        else:
            bp = {"status": "all_correct", "final": "n/a"}

    t = {"img": img, "attempt": attempt, "bp": bp, "method": method,
         "messages": [], "done": False, "can_reveal": False, "practice": None}

    if bp["status"] == "error_found":
        t["dx"] = diagnose(attempt.question, attempt.steps, bp)
        t["session"] = TutorSession(attempt.question, attempt.steps, bp, t["dx"], lang)
        t["messages"].append({"role": "assistant", "text": t["session"].next_hint()})
    return t


# ---------------- UI ----------------
with st.sidebar:
    lang = st.selectbox("Tutor language", ["English", "Hindi", "Kannada"])
    st.caption("Handwriting is read by Gemini. Every step is checked with SymPy, "
               "not by the AI.")

st.title("🧭 TRACE")
st.caption("An AI tutor that teaches you how to think, not what to write.")

file = st.file_uploader("Upload a photo of the question and your attempt",
                        type=["jpg", "jpeg", "png"])
if file and st.button("Check my solution", type="primary"):
    try:
        with st.spinner("Reading your notebook..."):
            st.session_state.t = analyze(prepare_image(file), lang)
    except Exception as e:
        st.error(f"Something went wrong while reading the photo: {e}")

t = st.session_state.get("t")
if t:
    bp = t["bp"]
    if bp["status"] == "all_correct":
        st.image(t["img"], use_container_width=True)
        st.success("Every step of your solution is correct. Well done! 🎉")
    else:
        t["session"].language = lang          # allow switching language mid-way
        wrong = next(s for s in t["attempt"].steps if s.number == bp["step"])
        left, right = st.columns(2)

        with left:
            st.subheader("Where your thinking broke")
            st.image(red_pen(t["img"], wrong), use_container_width=True)
            st.caption(f"Step {wrong.number}: {wrong.written}")

        with right:
            st.subheader("Let's work it out together")
            for m in t["messages"]:
                st.chat_message(m["role"]).markdown(m["text"])

            if t["can_reveal"] and not t["done"]:
                if st.button("I'm stuck, show me the corrected step"):
                    t["messages"].append({"role": "assistant",
                        "text": f"Here is that step corrected: **{t['dx'].correct_step}**. "
                                "Try the next line yourself from here."})
                    t["done"] = True
                    t["practice"] = t["session"].practice_question()
                    st.rerun()

            if t["done"]:
                st.success(t["session"].learner_profile())
                st.markdown("**Try one like it:**")
                st.markdown(t["practice"])

        with st.expander("Teacher view (how TRACE decided)"):
            st.write(f"**Misconception:** {t['dx'].misconception_id}")
            st.write(f"**Summary:** {t['dx'].summary}")
            st.write(f"**Detected by:** {t['method']}")
            st.write(f"**Answer set before the step:** {bp['expected']}  \n"
                     f"**Answer set after the step:** {bp['got']}")
            if bp.get("unverified"):
                st.write(f"**Steps SymPy could not check:** {bp['unverified']}")

        if not t["done"]:
            text = st.chat_input("Type your answer here...")
            if text:
                s = t["session"]
                t["messages"].append({"role": "user", "text": text})
                v = s.reply(text)
                if v.verdict == "understood":
                    t["messages"].append({"role": "assistant",
                        "text": "Yes, that's it! You've fixed your thinking. 🎉"})
                    t["done"] = True
                    t["practice"] = s.practice_question()
                else:
                    if len(s.history) >= 4:
                        t["can_reveal"] = True
                    t["messages"].append({"role": "assistant", "text": s.next_hint()})
                st.rerun()