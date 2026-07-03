# OfficeForge

OfficeForge is a Flask-based AI office document generator. It creates editable PPTX, DOCX, and XLSX files from structured prompts.

## Features

- PPT generation with 3-30 slides and multiple style presets.
- Word generation for reports, proposals, business plans, market analysis, resumes, contract drafts, and research outlines.
- Excel generation with realistic rows, styled headers, filters, frozen panes, summary rows, and formula notes.
- Local fallback templates when the AI API is unavailable, so downloads still work during setup.
- Single-page SaaS-style workbench served directly by Flask.

## Local Setup

```powershell
python -m pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set your AI provider details:

```env
OPENAI_API_KEY=sk-hGRP2lyCRuYUTkLD7wv6hnF8GocLosyEx36Qjg4THuFQ2clP
OPENAI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
OUTPUT_DIR=outputs
FLASK_ENV=production
```

Do not commit `.env`. It contains secrets and is ignored by Git.

## Run Locally

```powershell
python app.py
```

Open:

```text
http://127.0.0.1:8080
```

Health check:

```text
http://127.0.0.1:8080/api/health
```

## Temporary Public Sharing

For a short-lived public preview, run the Flask app locally and expose port `8080` with a tunnel tool such as Cloudflare Tunnel, ngrok, or another equivalent service.

Example with Cloudflare Tunnel after installing `cloudflared`:

```powershell
cloudflared tunnel --url http://127.0.0.1:8080
```

Use this for demos and testing only. Keep your computer and Flask process running while sharing the temporary link.

## Formal Deployment

OfficeForge is ready for a Python web service host such as Render or Railway. The repository includes:

- `render.yaml` for Render Blueprint deployment.
- `railway.json` for Railway deployment.
- `Procfile` for generic Python web hosts.
- `.python-version` pinned to Python 3.12.8.

Generated files are stored in `OUTPUT_DIR`. On most free web hosts this filesystem is ephemeral, which is fine for immediate download after generation but not long-term file storage.

### Render

1. Push this repository to GitHub or another Git host.
2. In Render, choose **New > Blueprint**.
3. Connect the repository.
4. Render reads `render.yaml` and creates the web service.
5. Set `OPENAI_API_KEY` when Render asks for environment variables.
6. Deploy and open the generated Render URL.
7. Test:

```text
https://your-render-url.onrender.com/api/health
```

### Railway

1. Push this repository to GitHub.
2. In Railway, choose **New Project > Deploy from GitHub repo**.
3. Select the repository.
4. Railway reads `railway.json`.
5. Add variables:

```env
OPENAI_API_KEY=your_real_key
OPENAI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
OUTPUT_DIR=outputs
FLASK_ENV=production
```

6. Deploy and open the Railway public domain.
7. Test `/api/health`.

### Generic Python Web Host

Build command:

```text
pip install -r requirements.txt
```

Start command:

```text
gunicorn app:app --bind 0.0.0.0:$PORT
```

Required environment variables:

```env
OPENAI_API_KEY=your_real_key
OPENAI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
OUTPUT_DIR=outputs
FLASK_ENV=production
```

## API Key Safety

Never place a real API key in `app.py`, `index.html`, Git commits, screenshots, or public issue trackers. Configure keys only through `.env` locally or host environment variables in production.

## Tests

```powershell
python -m pytest -q
python -m py_compile app.py
```
