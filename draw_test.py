import sys
from pathlib import Path
from PIL import Image, ImageDraw
from extract import extract_attempt

if len(sys.argv) < 2:
    print("Usage: python draw_test.py image.jpeg")
    sys.exit(1)

path = Path(sys.argv[1])

if not path.exists():
    print("Image not found:", path)
    sys.exit(1)

with Image.open(path) as source:
    mime = Image.MIME.get(source.format)

    if mime not in ("image/jpeg", "image/png", "image/webp"):
        print("Unsupported image format")
        sys.exit(1)

    img = source.convert("RGB")

with open(path, "rb") as f:
    attempt = extract_attempt(f.read(), mime)

print("\nQUESTION:", attempt.question)
print("\nEXTRACTED STEPS:")

for s in attempt.steps:
    print(
        s.number,
        "|", s.written,
        "|", s.sympy_form,
        "|", s.box_2d
    )

w, h = img.size
d = ImageDraw.Draw(img)

for s in attempt.steps:
    ymin, xmin, ymax, xmax = s.box_2d

    x1 = xmin / 1000 * w
    y1 = ymin / 1000 * h
    x2 = xmax / 1000 * w
    y2 = ymax / 1000 * h

    d.rectangle(
        (x1, y1, x2, y2),
        outline="red",
        width=4
    )

    d.text(
        (x1, max(0, y1 - 15)),
        str(s.number),
        fill="red"
    )

img.save("out.png")

print("\nAnnotated image saved as out.png")