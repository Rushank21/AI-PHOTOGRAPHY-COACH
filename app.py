import io
import json
import os
from flask import Flask, jsonify, render_template, request
from google import genai
from google.genai import types
from PIL import Image, UnidentifiedImageError

app = Flask(__name__)

# Security: Cap payload at 10 MB to prevent memory exhaustion / DoS
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}

SYSTEM_PROMPT = """
You are an expert, encouraging AI Personal Photography Coach.
Analyze the uploaded photograph across four core pillars:
1. Composition (rule of thirds, leading lines, framing, balance)
2. Lighting & Exposure (highlights, shadows, dynamic range, direction)
3. Focus & Sharpness (subject isolation, depth of field)
4. Color & Storytelling (white balance, contrast, emotional impact)

Return ONLY valid JSON matching this exact schema:
{
  "overall_score": <integer 1-100>,
  "summary": "<one concise encouraging sentence>",
  "strengths": ["<strength 1>", "<strength 2>"],
  "improvements": [
    {
      "category": "<Composition|Lighting|Focus|Color>",
      "issue": "<what could be better>",
      "actionable_tip": "<exact camera/framing adjustment to fix it next time>"
    }
  ],
  "recommended_settings": "<suggested aperture, shutter speed, ISO, or phone mode>"
}
"""


def get_gemini_client() -> genai.Client:
    """Initializes Gemini client securely from environment variables."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is not set.")
    return genai.Client(api_key=api_key)


def optimize_image(file_bytes: bytes, max_dim: int = 1280) -> tuple[bytes, str]:
    """
    Validates image integrity via Pillow (prevents spoofed MIME types)
    and resizes large photos to reduce latency and token cost.
    """
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            if img.format not in ALLOWED_FORMATS:
                raise ValueError(f"Unsupported image format: {img.format}")

            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")

            img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=85, optimize=True)
            return buf.getvalue(), "image/jpeg"
    except UnidentifiedImageError as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc


@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")


@app.route("/health", methods=["GET"])
def health():
    """Cloud Run readiness/liveness probe endpoint."""
    return jsonify({"status": "healthy"}), 200


@app.route("/api/critique", methods=["POST"])
def critique_photo():
    if "photo" not in request.files:
        return jsonify({"error": "No photo file provided."}), 400

    file = request.files["photo"]
    if not file.filename:
        return jsonify({"error": "Empty filename."}), 400

    user_goal = request.form.get("goal", "General photography improvement").strip()[:200]

    try:
        raw_bytes = file.read()
        optimized_bytes, mime_type = optimize_image(raw_bytes)
        client = get_gemini_client()

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(data=optimized_bytes, mime_type=mime_type),
                f"User's shooting goal: {user_goal}. Provide structured coaching.",
            ],
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.4,
            ),
        )

        feedback = json.loads(response.text)
        return jsonify(feedback), 200

    except ValueError as ve:
        return jsonify({"error": str(ve)}), 400
    except RuntimeError as re:
        return jsonify({"error": str(re)}), 500
    except Exception:
        return jsonify({"error": "Failed to analyze image. Please try again."}), 502


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
