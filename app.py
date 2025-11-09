from flask import Flask, render_template, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.metrics.pairwise import cosine_similarity
import os
import json
import re
from collections import Counter
from typing import List, Tuple

try:
    from docx import Document as DocxDocument  # python-docx
except Exception:
    DocxDocument = None

try:
    import PyPDF2
except Exception:
    PyPDF2 = None

# ------------------ Config ------------------
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"pdf", "docx", "txt"}

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ------------------ Knowledge Base ------------------
# Load sample public-sector flavored FAQs from data/faq.json
KB_PATH = os.path.join("data", "faq.json")
with open(KB_PATH, "r", encoding="utf-8") as f:
    responses = json.load(f)

known_questions = list(responses.keys())
vectorizer = TfidfVectorizer()
question_vectors = vectorizer.fit_transform(known_questions)

# ------------------ Helpers ------------------
def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def normalize_text(text: str) -> str:
    # Lowercase, remove extra spaces
    return re.sub(r"\s+", " ", text.strip().lower())

def split_sentences(text: str) -> List[str]:
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s.strip() for s in parts if s.strip()]

def summarize_text(text: str, max_sentences: int = 5) -> str:
    sentences = split_sentences(text)
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    words = re.findall(r"[A-Za-z]{2,}", text.lower())
    stops = set(ENGLISH_STOP_WORDS)
    words = [w for w in words if w not in stops]
    freqs = Counter(words)
    if not freqs:
        return " ".join(sentences[:max_sentences])

    sent_scores = []
    for i, sent in enumerate(sentences):
        tokens = re.findall(r"[A-Za-z]{2,}", sent.lower())
        score = sum(freqs.get(t, 0) for t in tokens)
        sent_scores.append((i, score, sent))

    top = sorted(sorted(sent_scores, key=lambda x: -x[1])[:max_sentences], key=lambda x: x[0])
    return " ".join(s for (_, _, s) in top)

def extract_keywords(text: str, top_k: int = 12) -> List[Tuple[str, float]]:
    if not text or len(text.split()) < 3:
        return []
    tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 3), max_features=5000)
    X = tfidf.fit_transform([text])
    scores = X.toarray()[0]
    terms = tfidf.get_feature_names_out()
    pairs = list(zip(terms, scores))
    pairs = sorted(pairs, key=lambda x: x[1], reverse=True)
    filtered = [(t, float(s)) for t, s in pairs if not re.fullmatch(r"\d+", t)]
    return filtered[:top_k]

def extract_text_from_file(filepath: str) -> str:
    ext = filepath.rsplit(".", 1)[-1].lower()
    if ext == "txt":
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    if ext == "pdf":
        if PyPDF2 is None:
            return ""
        text = []
        try:
            with open(filepath, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    try:
                        text.append(page.extract_text() or "")
                    except Exception:
                        continue
        except Exception:
            return ""
        return "\n".join(text)

    if ext == "docx":
        if DocxDocument is None:
            return ""
        try:
            doc = DocxDocument(filepath)
            return "\n".join(p.text for p in doc.paragraphs)
        except Exception:
            return ""

    return ""

# ------------------ Routes ------------------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/ask", methods=["POST"])
def ask():
    user_msg = request.form.get("msg", "").strip()
    if not user_msg:
        return jsonify({"response": "Please type a question."})

    user_vector = vectorizer.transform([normalize_text(user_msg)])
    similarities = cosine_similarity(user_vector, question_vectors)
    idx = similarities.argmax()
    score = float(similarities[0, idx])

    if score >= 0.35:
        best_q = known_questions[idx]
        reply = responses[best_q]
    else:
        reply = ("I'm not fully sure. Could you rephrase that? "
                 "You can also upload a policy document below for summarization or keyword extraction.")

    return jsonify({"response": reply, "match_score": round(score, 3)})

@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Empty filename."}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        file.save(save_path)
        return jsonify({"message": "Upload successful.", "filename": filename})
    else:
        return jsonify({"error": "Unsupported file type. Use PDF, DOCX, or TXT."}), 400

@app.route("/analyze", methods=["POST"])
def analyze():
    filename = request.form.get("filename", "")
    mode = request.form.get("mode", "summary")  # "summary" or "keywords"
    if not filename:
        return jsonify({"error": "Missing filename."}), 400

    path = os.path.join(app.config["UPLOAD_FOLDER"], secure_filename(filename))
    if not os.path.exists(path):
        return jsonify({"error": "File not found."}), 404

    text = extract_text_from_file(path)
    if not text or len(text.strip()) == 0:
        return jsonify({"error": "Could not read text from the file."}), 422

    if mode == "keywords":
        pairs = extract_keywords(text, top_k=12)
        return jsonify({"filename": filename, "mode": "keywords",
                        "results": [{"keyword": k, "score": round(s, 4)} for k, s in pairs]})
    else:
        summary = summarize_text(text, max_sentences=6)
        return jsonify({"filename": filename, "mode": "summary", "summary": summary})

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
