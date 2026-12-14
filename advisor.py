"""Answer handbook questions using retrieved text and the attendance table."""
import argparse
import json
import re
from functools import lru_cache

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

from index import Index, sentences

# Common question wording carries little evidence about the requested policy.
FILLER = ENGLISH_STOP_WORDS | set("""
student students campus university mirai school semester policy policies rule rules
happen happens required receive appear tell need want know allowed apply given
authority period using use request asked percentage percent total does did getting
process
""".split())
ALIASES = {
    "examination": "exam", "eligibility": "eligible", "sit": "eligible",
    "proposing": "propose", "proposal": "propose", "establishing": "propose",
    "start": "propose", "form": "propose", "forming": "propose",
    "submitted": "submit", "submission": "submit", "submitting": "submit",
    "deadline": "day", "recovering": "recovery", "needed": "minimum",
    "wearing": "wear", "clothes": "dress", "penalty": "fee", "payment": "due", "overdue": "outstanding",
    "minimum": "least", "weight": "weightage",
}


def terms(text):
    tokens = re.findall(r"[a-z]+", text.lower())
    words = set()
    for word in tokens:
        if (word in FILLER and word != "least") or len(word) <= 1:
            continue
        if word not in ALIASES and not word.endswith("ss"):
            word = word.removesuffix("s")
        words.add(ALIASES.get(word, word))
    return words


def mark_for(value, text):
    for band, marks in re.findall(r"- ([^-:]+): (\d+) marks", text):
        limits = [float(n) for n in re.findall(r"([\d.]+)%", band)]
        if len(limits) == 2 and limits[0] <= value <= limits[1]:
            return marks
        if len(limits) == 1:
            if ("above" in band and value >= limits[0]) or ("Below" in band and value < limits[0]):
                return marks


def attendance(question, evidence):
    minimum = re.search(r"minimum of (\d+)% attendance to be eligible", evidence)
    if not minimum:
        return None
    threshold = minimum[1]
    numbers = re.findall(r"(-?\d+(?:\.\d+)?)\s*(?:%|percent\b)", question.lower())
    if not numbers:
        if "mark" in terms(question):
            return evidence.split("tier table: ")[-1].split(" DEBARMENT POLICY")[0]
        return f"You need at least {threshold}% attendance to be eligible for the final exam."
    if len(numbers) != 1 or not 0 <= float(numbers[0]) <= 100:
        return None
    value = float(numbers[0])
    marks = mark_for(value, evidence)
    if marks is None:
        return None
    result = f"At {value:g}% attendance, you receive {marks} attendance marks. "
    if value >= float(threshold):
        return result + f"You meet the {threshold}% attendance requirement for the final exam."
    exception = re.search(r"unless condoned via an (approved medical exemption buffer \(up to \d+%\))", evidence)
    if exception:
        return (result + f"You are below the {threshold}% minimum and cannot sit the final exam "
                f"for that subject unless an {exception[1]} applies.")


def summarize(question, words, evidence):
    if "tier table:" in evidence and words & {"attendance", "eligible", "threshold", "mark"}:
        if "weightage" in words or "weight" in words:
            weight = re.search(r"Attendance carries [^.]+\.", evidence)
            return weight[0] if weight else None
        return attendance(question, evidence)

    # Extract obligations and consequences together, including their qualifiers.
    leave = re.search(r"All supporting documents for (.+?) \((.+?)\) must be submitted to the "
                      r"(.+?) within (.+?) \(counted from (.+?)\)\.", evidence)
    if leave:
        kind, docs, recipient, deadline, start = leave.groups()
        response = f"Submit the {kind} documents to the {recipient} within {deadline}, counted from {start}."
        if "document" in words and "day" not in words:
            response += f" The required documents are a {docs}."
        late = re.search(r"Requests submitted after .+? will NOT be accepted under any circumstances\. "
                         r"The absence will be treated as a regular (unauthorized absence) "
                         r"and will count against the student’s (attendance percentage) "
                         r"with zero relaxation granted", evidence)
        if late:
            response += (f" Late requests are rejected without exception. The {late[1]} "
                         f"counts against your {late[2]} with no relaxation.")
        return response

    support = re.search(r"establishing a (.+?) must first demonstrate verifiable support from "
                        r"at least (.+?) of the total batch students\.", evidence)
    review = re.search(r"the (formal proposal and budget) must be submitted to the designated (.+?) "
                       r"for initial review and feasibility approval before .+? forwards it to (.+?)\.", evidence)
    if support and review:
        return (f"A {support[1]} needs verified support from at least {support[2]} of the batch. "
                f"The {review[2]} reviews the {review[1]} first and checks feasibility "
                f"before forwarding it to {review[3]}.")

    # Prefer individual source sentences for the remaining handbook topics.
    body = re.sub(r"^SECTION [\d.]+: [A-Z &-]+(?=[A-Z][a-z])", "", evidence)
    ranked = [(len(words & terms(s)), s) for s in sentences(body)]
    score, best = max(ranked)
    if score >= max(1, len(words) * 0.65):
        return best


@lru_cache(maxsize=1)
def index():
    return Index()


def answer(question: str) -> dict:
    """Returns {"answer": <str>, "sources": [<page_or_chunk_id>, ...]}."""
    missing = {"answer": "[not found]", "sources": []}
    words = terms(question)
    if not words:
        return missing
    matches = index().search(question)
    # Merge overlapping windows on the same page, retaining the heading first.
    pages = {}
    for text, page, similarity in matches:
        if similarity >= 0.40:
            pages.setdefault(page, []).append(text)
    for page, texts in pages.items():
        texts.sort(key=lambda t: not t.startswith("SECTION"))
        evidence = " ".join(dict.fromkeys(s for t in texts for s in sentences(t)))
        shared = words & terms(evidence)
        if shared != words:
            continue
        if not evidence.startswith("SECTION"):
            # A topic in a module heading alone cannot establish a policy.
            if not shared & {"archive", "archived", "record", "protocol", "audit", "review"}:
                continue
        result = summarize(question, words, evidence)
        if result:
            return {"answer": result, "sources": [page]}
    return missing


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ask the Mirai handbook a question.")
    parser.add_argument("question")
    print(json.dumps(answer(parser.parse_args().question), indent=2, ensure_ascii=False))
