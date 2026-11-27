# EvidenceDesk Local

A local document Q&A tool: add your own file, ask a question, and inspect the passages behind the answer. The default works without an AI API key; optional AI and semantic-search modes are available.

> **Private by default:** Extractive mode and keyword search run on your computer. If you enable OpenAI or Gemini, your question and retrieved passages are sent to that provider. Always review the evidence—retrieval and AI answers can be wrong.

Preview image is included in encoded form; run `python restore_assets.py` to restore `docs/screenshot.png` locally.
## Quick start: one command

1. Install **Python 3.11, 3.12, or 3.13** from [python.org](https://www.python.org/downloads/). On Windows, enable **Add Python to PATH** during installation.
2. Extract this ZIP, open a terminal in the `EvidenceDesk-Local` folder, and run:

   ```bash
   python run.py
   ```

   If `python` is not available on macOS/Linux, use `python3 run.py`; on Windows, try `py run.py`.
3. Wait for the browser to open, or visit **http://127.0.0.1:8000/**. If you see a firewall prompt, do not expose the app to the network; it is intended for localhost only.
4. Choose **Upload**, **Paste text**, or **Local path**, then ask a question. Or click **Try a sample**.
5. Open a source card to see the passage and its page, line, or paragraph location. Stop the app with **Ctrl+C** in the terminal.

On the first run, the launcher creates `.venv` and installs Python dependencies, so an internet connection may be needed. **After installation, the default mode works offline**, without an API key. `python run.py --no-browser` starts without opening a browser.

## Use your own documents

| Format | Support and source location |
| --- | --- |
| PDF | Text-based PDFs; citations show the original page number |
| DOCX | Paragraphs and table rows; citations show the extracted paragraph/row number |
| TXT or extensionless UTF-8 text | Citations show lines in the extracted text |
| Markdown (`.md`, `.markdown`) | Citations show source line numbers; standalone MkDocs include directives and admonition markers are removed while retaining line breaks |
| Pasted text | Saved to the local index as a text document |

The maximum file size is **20 MB**; PDFs are limited to **250 pages**, and extracted content to **2 million characters**. Files must contain readable text. Scanned or image-only PDFs need OCR before upload. A PDF containing a mix of text and scanned pages may have incomplete extraction. Password-protected PDFs are not supported. Text must be UTF-8.

The app stores extracted content, filenames, locations, and indexes in `data/evidence.sqlite3`. It does not copy or change the original file. Citations refer to **normalized extracted text**, not byte offsets in the original file. PDF page numbers are one-based; Word paragraph/row numbers are extraction-order labels, not Word page numbers. Keep your original file to verify the source. Delete a document using the `×` beside it; this removes the indexed entry, not the original file. SQLite deletion is not guaranteed secure erasure.

The **Local path** option reads a file from the computer running the server—not from another device. Avoid entering untrusted paths. Only use the app locally; it does not include accounts or access controls.

## How the default answer works

The default is **Offline · Extractive**. The app searches for matching words and selects relevant sentences **directly from your documents**, with citations. It does not call a generative model and does not invent a synthesized answer. It may return irrelevant or incomplete excerpts, especially for paraphrased questions. Try more precise wording or enable semantic search below.

## Optional: real local semantic search

Semantic search uses the pretrained **BAAI/bge-small-en-v1.5** model through FastEmbed to find passages with related meaning, in addition to keyword search. It runs on the CPU and uses no AI API key. It is principally an English-language model.

```bash
python run.py --semantic
```

The first use needs internet to install the optional library and download model files. The model is downloaded when you first ask a question, so the first search can take longer. The cached model is stored under `data/model_cache`; subsequent searches can run offline. For persistent activation, copy `.env.example` to `.env`, set `SEMANTIC_SEARCH=true`, then use `python run.py` normally. Restart after changing `.env`.

If the optional model fails to load, EvidenceDesk falls back to keyword search and displays a warning. Similarity scores and the fallback threshold are heuristics, not calibrated confidence; always verify the passage. Neither embeddings nor the model cache require sending your documents to an AI provider.

## Optional: AI-generated answers

Choose **one** provider. Both send your question and selected document passages to the provider; neither is needed for the default offline mode. The UI displays the active mode and a notice when text will leave your computer. The actual provider paths have automated mocked tests, but have not been tested with a live API key in this package.

### Google Gemini: free-tier option

1. Open [Google AI Studio](https://aistudio.google.com/apikey), create or select a project, and generate your own API key. Availability varies by country, account, model, and quota.
2. Copy `.env.example` to a file named `.env` in this project folder.
3. Set:

   ```ini
   ANSWER_PROVIDER=gemini
   GEMINI_API_KEY=your-key-here
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
4. Restart with `python run.py`. Try a non-sensitive document first.

Google lists free-tier access for certain models, including the example model, subject to current terms and limits. **Google states free-tier content may be used to improve its products. Do not send confidential documents unless you have checked and accepted the applicable terms.** If you link billing or use a paid tier, charges can apply. Verify the current [pricing](https://ai.google.dev/gemini-api/docs/pricing) and [billing terms](https://ai.google.dev/gemini-api/docs/billing).

### OpenAI

1. Create an API key in your [OpenAI account](https://platform.openai.com/api-keys). API use can incur charges; check [pricing](https://developers.openai.com/api/docs/pricing).
2. Copy `.env.example` to `.env`, then set:

   ```ini
   ANSWER_PROVIDER=openai
   OPENAI_API_KEY=your-key-here
   OPENAI_MODEL=gpt-4o-mini
   ```
3. Restart with `python run.py`.

The app validates that cited IDs come from retrieved passages. This is **not** a guarantee that the cited passage supports the answer. Both providers may refuse, return invalid output, reach quota limits, change models, or change prices. Review the provider's data-handling policies before enabling AI mode.

**Never share or commit `.env`, and never enter your API key into the document question box.** The server reads keys from `.env`; they are not sent to the browser.

## Configuration

| `.env` variable | Default | Description |
| --- | --- | --- |
| `ANSWER_PROVIDER` | `extractive` | `extractive`, `openai`, or `gemini` |
| `SEMANTIC_SEARCH` | `false` | `true` enables local embedding-based hybrid search |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | empty / `gpt-4o-mini` | Optional OpenAI settings |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | empty / `gemini-3.5-flash-lite` | Optional Gemini settings |
| `PORT` | `8000` | Local web port |
| `EVIDENCE_DB` | `data/evidence.sqlite3` | Optional path to the local SQLite database |
| `MODEL_CACHE_DIR` | `data/model_cache` | Optional local embedding model cache |

Operating-system environment variables override values in `.env`. Restart after editing. To reset your entire library, stop the app and delete `data/evidence.sqlite3` and any matching SQLite journal files; this does not delete your original documents. Back up the database if you want to keep the index.

## How it works

1. The app reads a local file and extracts text with page, line, or paragraph locations.
2. It breaks extracted text into overlapping passages and stores them in SQLite with an FTS5 keyword index.
3. When enabled, local BGE embeddings add semantic retrieval; rankings are combined with reciprocal rank fusion.
4. Extractive mode selects source sentences. AI mode sends selected passages to your configured provider and accepts only citations to retrieved passage IDs.
5. The UI shows the answer mode and expandable evidence cards. Source support still needs human verification.

## Tests and development

```bash
# After running python run.py once:
.venv/bin/python -m pip install -r requirements-dev.txt  # Windows: .venv\Scripts\python.exe
.venv/bin/python -m pytest
```

Tests cover uploads, text and local paths; PDF/DOCX extraction; MkDocs cleanup; source locations; retrieval; `.env`; citation validation; local-origin checks; mocked AI responses; and semantic fallback. No paid API calls are made by the test suite. See `docs/AUDIT.md` for changes and limitations.

## Troubleshooting

- **The browser did not open:** Visit the URL printed in the terminal. Run `python run.py --no-browser` if you prefer.
- **Port already in use:** Set `PORT=8001` in `.env`, restart, and use the printed URL.
- **A PDF has no readable text:** It is likely scanned or image-only. Apply OCR to a copy first.
- **An AI answer fails:** Check the key, model, quota, region, and provider status. The error is shown in the app. Try extractive mode by setting `ANSWER_PROVIDER=extractive` and restarting.
- **Model download fails:** Check your internet connection or disable semantic mode; keyword search remains available once dependencies are installed.
- **`python` is not recognized:** Install Python and add it to PATH, or use `python3` / `py`.

## Limitations and safety

This is a single-user local demo, not a production or multi-user service. It binds to `127.0.0.1`; do not expose it publicly. Documents can contain hostile instructions. Basic prompt separation and citation validation reduce some risks but do not eliminate prompt injection. Results are not suitable as a sole basis for legal, medical, financial, or safety-critical decisions. No model-quality claim is made without evaluation.

## License

Project code: MIT (`LICENSE`). FastEmbed, the BGE model, Python dependencies, and AI providers have their own licenses and terms. No fixed FastAPI documentation corpus is bundled or required.

## Interview study guide

A beginner-friendly project and interview guide is included at `docs/INTERVIEW_STUDY_GUIDE.txt`. It can also be uploaded to NotebookLM; do not upload secrets or sensitive documents.
