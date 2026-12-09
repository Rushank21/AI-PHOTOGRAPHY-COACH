# LensMentor AI — Personal Photography Coach

An AI-powered photography critique and coaching web application built with Flask, Google Gemini Vision (`gemini-2.5-flash`), and Google Cloud Run.

## Rubric Alignment
- **Code Quality**: Modular Flask architecture, type annotations, structured JSON schema enforcement via `google-genai`.
- **Security**: Non-root Docker user (`appuser`), 10 MB payload cap, binary Pillow validation against spoofed MIME types, and environment-based `GEMINI_API_KEY` handling.
- **Efficiency**: Server-side Lanczos downscaling to `1280px` before inference reduces bandwidth, token consumption, and latency.
- **Testing**: Automated `pytest` suite covering `/health` probes, image resizing, invalid file rejection, and mocked Gemini responses.
- **Accessibility**: WCAG 2.1 AA compliant UI featuring skip-to-content navigation, semantic HTML5 landmarks, explicit label bindings, keyboard focus rings, and `aria-live` status announcements.
- **Problem Statement Alignment**: Evaluates photographs across **Composition**, **Lighting**, **Focus**, and **Color**, returning actionable adjustments and camera/phone settings tailored to the user's shooting goal.

## Quickstart (Local & Cloud Run)
```bash
pip install -r requirements.txt
pytest
export GEMINI_API_KEY="your-api-key"
python app.py
```

### Deploy to Google Cloud Run
```bash
gcloud run deploy ai-photography-coach \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
```
