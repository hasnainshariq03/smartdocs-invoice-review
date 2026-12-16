# The Invoice That Almost Got Paid: Hasnain Shariq

## The problem, in my words
Retyping invoices is slow and can lead to paying the same supplier twice. This prototype creates an editable draft with the source beside it, and shows clerks which findings to investigate. It does not approve, schedule or pay invoices.

## Questions I asked (and the answers), and questions I'd still ask
No council responses were provided; see [Questions & Assumptions](QUESTIONS_AND_ASSUMPTIONS.md) for supplier IDs, invoice conventions, permissions, privacy, retention and integration questions.

## Assumptions I made
English, single-currency invoices with recognizable labels, tested with fictional USD data only. If a code cannot be read, USD is presumed for this US council demo and the draft is flagged for review. Explicit codes are preserved; visibly mixed symbols need manual checking. The app does not convert currencies. Four preloaded ledger entries simulate already-paid invoices; new entries are only recorded reviews, never proof of payment. A missing PO or due date prompts review rather than automatic rejection.

## What I built and how to run it
Python 3.12, Flask, SQLite, PyMuPDF, Pillow, Tesseract 5 English OCR, HTML/CSS/JavaScript. Install Python 3.12 and Tesseract 5 (including English data). Verify that `tesseract --version` works and `tesseract --list-langs` lists `eng`. From the repository root, in Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe verify.py
.\.venv\Scripts\python.exe -m flask --app app run
```

On macOS/Linux, use `python3.12 -m venv .venv`, then substitute `.venv/bin/python` for `.\.venv\Scripts\python.exe` above. The checks use a temporary database and do not affect locally recorded invoices. The app's default SQLite file is created on first use; the four fictional paid records are seeded automatically.

Open http://127.0.0.1:5000 and select a fictional sample or upload a PDF, PNG, JPG or JPEG. The document and editable fields appear side by side. Check the badge, source wording and arithmetic before recording. Use the dropdown to try the seeded duplicate immediately.

**Design:** Digital PDFs use embedded text; image-only pages use neural OCR. Rule-based NLP normalizes Unicode/whitespace and recognizes context and label variants (for example, “Billed by,” “Pay by,” and “Purchase order”). The parser separates item rows from summaries, shows USD amounts using `$`, exposes source lines and leaves conflicting or missing values blank. SQLite matches normalized supplier name + invoice number against the demo ledger, using a unique key on insert. Decimal arithmetic checks each row, the subtotal, and the grand total. A nonzero difference up to $0.02 is amber; larger mismatches, duplicates and missing critical fields are red. Green means the implemented checks passed, not payment authorization.

## How I checked it works
Eight files and observed outcomes are in [VERIFICATION.md](VERIFICATION.md). `verify.py` reruns the fixtures and checks review controls against a disposable SQLite database.

## How I used AI tools
An OpenAI coding assistant helped implement and revise the application, generate synthetic fixtures, draft docs and checks, test fixture uploads, and create and revise the walkthrough, including the final captions-only version. See [project-only conversation excerpts](AI_TRANSCRIPT.md). The application uses local neural OCR plus deterministic rules; it does not send invoices to an LLM. The verification log reports observed results, not claims of handling every layout.

## What I'd do next with more time
Test against authorized, representative council invoices; use supplier IDs and purchase-order reconciliation; support barcode/image crop and per-field confidence; add authentication, audit logs and explicit retention; connect securely to the actual payment ledger. This demo supports up to four pages and 8 MB, has no authentication, and does not reliably handle handwriting-only notes, arbitrary layouts, or all number/date formats. Do not deploy as a public production invoice service.

## Demo: [Three-minute video walkthrough](demo/HasnainShariqSmartDocsSubtitlesOnly.mp4)
Follow five fictional invoices from upload to a clerk’s decision, with short on-screen captions and no audio. The recording is provided instead of a live deployment; this local prototype is not an authenticated service for real invoices. GitHub may show a download button for the MP4. [Submission checklist](SUBMISSION_CHECKLIST.md).
