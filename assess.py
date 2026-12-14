"""Run all assessment questions and save the exact outputs for review."""
import json
from html import escape

from advisor import answer, index
from index import ROOT


def main():
    questions = json.loads((ROOT / "questions.json").read_text(encoding="utf-8"))
    results = [{"question": q, **answer(q)} for q in questions]
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    (out / "answers.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sections = []
    for i, row in enumerate(results, 1):
        page = ", ".join(map(str, row["sources"]))
        source = f"Page {page}" if page else ""
        citation = f" ({source})" if page else ""
        print(f"Q{i}. {row['question']}\n{row['answer']}{citation}\n")
        sections.append(f"""
        <article>
          <span class="num">Q{i}</span>
          <section><h2>{escape(row['question'])}</h2><p>{escape(row['answer'])}</p></section>
          <aside><strong>{source}</strong><button aria-label="Copy Q{i} answer">Copy</button></aside>
        </article>""")
    template = (ROOT / "report.html").read_text(encoding="utf-8")
    html = template.replace("{{count}}", str(index().collection.count())).replace("{{rows}}", "".join(sections))
    (out / "assessment.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    main()
