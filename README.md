# Public Sector Assistant — Flask + NLP (Hackathon-Ready)

A lightweight, local-first chatbot and document analysis demo for large public sector organizations. It answers HR/IT FAQs with TF‑IDF similarity and supports **document upload**, **summarization**, and **keyword extraction** for policy circulars, SOPs, etc.

> **No external LLM calls**. Everything runs on your machine for easy hackathon setup.

## Features
-  **FAQ Chatbot**: TF‑IDF + cosine similarity over a small FAQ base (`data/faq.json`).
-  **Document Analysis**: Upload **PDF/DOCX/TXT** and get
  - **Extractive summary** (frequency-based)
  - **Top keywords/keyphrases** (TF‑IDF with n‑grams)
-  **Single‑page UI**: Bootstrap, Axios; no build steps.
-  **Local only**: No data leaves your machine.

## Quickstart

```bash
# 1) Create venv (recommended)
python -m venv .venv
.venv\Scripts\activate

# 2) Install dependencies
pip install -r requirements.txt

# 3) Run the app
python app.py
# App runs at http://localhost:5000
```

## Project Structure
```
ps-chatbot/
├─ app.py
├─ requirements.txt
├─ data/
│  └─ faq.json
├─ templates/
│  └─ index.html
├─ static/
│  └─ js/
├─ uploads/               
└─ README.md
```

## Customizing for Your Organization
1. **Replace FAQs**: Edit `data/faq.json`. Keys = question variants, values = answers.
2. **Thresholds**: In `app.py`, adjust `score >= 0.35` for stricter/looser matches.
3. **UI Text**: Update hints in `templates/index.html`.
4. **Security**: For production, validate file contents, scan uploads, and store them outside web root.

## Document Processing Details
- **Extraction**:
  - PDF: `PyPDF2` page text extraction.
  - DOCX: `python-docx` paragraph concatenation.
  - TXT: plain text.
- **Summarization**: Simple frequency‑based extractive method:
  - Compute word frequencies (stopword‑filtered) over the full text.
  - Score sentences by frequency sum and keep the best 6 sentences (order preserved).
- **Keywords**:
  - `TfidfVectorizer(stop_words='english', ngram_range=(1,3))`
  - Top 12 terms/phrases displayed.

> For a richer demo, swap in libraries like `sumy`, `spacy`, or `yake`—but this base works offline with just scikit‑learn.

## API Endpoints
- `POST /ask` — form-data `msg=...`
  - `{"response": "...","match_score": 0.742}`
- `POST /upload` — form-data `file=@policy.pdf`
  - `{"message":"Upload successful.","filename":"policy.pdf"}`
- `POST /analyze` — form-data `filename=policy.pdf&mode=summary|keywords`
  - Summary: `{"summary":"..."}`
  - Keywords: `{"results":[{"keyword":"...", "score":0.42}, ...]}`

## Sample Prompts
- “How to apply for leave?”
- “How do I reset my password?”
- “Where can I get service forms?”
- Upload an 8–10 page policy circular and click **Summarize** or **Extract Keywords**.

