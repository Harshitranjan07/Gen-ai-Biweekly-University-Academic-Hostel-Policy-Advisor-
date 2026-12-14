# University Academic & Hostel Policy Advisor

Project 1 · Mirai School of Technology

This local Python advisor answers questions from the assigned 50-page handbook. It uses ChromaDB for retrieval and deterministic, evidence-based text generation. The embedded [execution screenshot](results/execution.png), [copy-ready results](results/assessment.html) and [JSON outputs](results/answers.json) come from running all five assessment questions.

## Run locally

Tested with Python 3.12. Place the original assignment PDF at `data/mirai_academic_and_hostel_handbook_50p.pdf`. The PDF, extracted text, virtual environment and Chroma database stay out of Git. No API key or model download is needed. Keep any future credentials in environment variables or an ignored `.env` file.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python assess.py
python advisor.py "How many marks for 80% attendance?"
python -m unittest -v
```

With the existing environment on this Mac, run `.venv/bin/python assess.py` directly. Open `results/assessment.html` in a browser to copy individual responses. Each new run regenerates the HTML and JSON. The screenshot is a saved capture of the assessment report.

## Python interface

```python
from advisor import answer

result = answer("What is the late fee?")
print(result["answer"])
print(result["sources"])  # [18]
```

`answer(question: str) -> dict` returns an answer string and a list of one-based PDF page numbers. If the evidence is insufficient, it returns `{"answer": "[not found]", "sources": []}`. A missing or mismatched PDF raises a setup error.

## How retrieval and generation work

1. **Ingest.** `index.py` checks the original PDF's SHA-256 digest and uses pypdf to read all 50 pages. It removes repeated headers, footers and compliance notices while preserving section text, attendance bands and page numbers.
2. **Chunk.** A sentence-based window targets 140 words with one sentence of overlap within each page. The attendance table stays together. The supplied handbook produces 96 chunks.
3. **Embed.** Scikit-learn counts words and adjacent word pairs, applies TF-IDF weighting and learns 48 latent semantic dimensions using truncated SVD. Both documents and questions use the same normalized projection learned from the handbook.
4. **Persist.** ChromaDB stores embeddings, documents, IDs and page metadata in `.chroma/`. The vocabulary and projection are saved beside the database. Subsequent runs reuse the matching collection and projection and embed only the incoming query.
5. **Retrieve.** Chroma returns the six closest chunks by cosine similarity. Candidates below 0.40 are discarded. The advisor merges overlapping evidence by page and checks the normalized content words of the question. This prevents a match on “fee” alone from turning the overdue payment policy into a sports subscription price.
6. **Generate.** `advisor.py` reads mark bands and the exam threshold from retrieved text, extracts deadlines and review steps, or selects a relevant source sentence. It uses local rules and templates without an external language model. The assessment questions, expected values and outputs are never read by the answering function.

The evidence checks are conservative. Unfamiliar phrasing, questions combining several pages, or details mentioned only in a heading can return `[not found]`. The tests cover the assessment, additional policies, missing evidence, attendance thresholds, unsupported details and index reuse with rebuilding disabled.

## Assessment questions and results

Expected facts were checked against the supplied handbook. Actual responses below are from `python assess.py`.

### Q1. I have 72% attendance this semester. How many attendance marks will I receive, and am I eligible to appear for the final examination?

| Expected | Generated | Source |
| --- | --- | --- |
| 4 marks. Below the 75% exam minimum unless covered by an approved medical exemption of up to 15% (page 7, section 3.4). | At 72% attendance, you receive 4 attendance marks. You are below the 75% minimum and cannot sit the final exam for that subject unless an approved medical exemption buffer (up to 15%) applies. | Page 7 |

### Q2. Within how many days after recovery must a student submit supporting documents for Medical Leave? What happens if the documents are submitted after this period?

| Expected | Generated | Source |
| --- | --- | --- |
| Within 7 days of recovery. Late requests are rejected and the absence counts against attendance without relaxation (page 24, section 7.1). | Submit the Medical Leave documents to the Campus Manager within 7 days of recovery, counted from the last day of illness or treatment. Late requests are rejected without exception. The unauthorized absence counts against your attendance percentage with no relaxation. | Page 24 |

### Q3. What is the monthly subscription fee for using the campus swimming pool and indoor squash court?

| Expected | Generated | Source |
| --- | --- | --- |
| `[not found]` | `[not found]` | — |

### Q4. What minimum percentage of batch-student support is required to propose a new student club, and which authority reviews the proposal first?

| Expected | Generated | Source |
| --- | --- | --- |
| At least 40% of the batch. The Faculty Coordinator reviews the proposal before Management (page 38, section 10.2). | A new student club needs verified support from at least 40% of the batch. The Faculty Coordinator reviews the formal proposal and budget first and checks feasibility before forwarding it to Management. | Page 38 |

### Q5. What is the default WPA2 password for the Mirai_Student_5G campus Wi-Fi network?

| Expected | Generated | Source |
| --- | --- | --- |
| `[not found]` | `[not found]` | — |

All five outputs match the expected facts or the exact missing-answer string.

## Execution screenshot

![Local assessment output showing all five answers and their source pages](results/execution.png)
