import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from advisor import answer, index
from index import Index, ROOT, chunks

QUESTIONS = json.loads((ROOT / "questions.json").read_text())
MISSING = {"answer": "[not found]", "sources": []}


class AdvisorTests(unittest.TestCase):
    def test_assessment(self):
        expectations = [
            (7, ["4 attendance marks", "75%", "cannot sit", "approved medical", "15%"]),
            (24, ["7 days", "last day", "rejected", "unauthorized absence", "no relaxation"]),
            (None, []),
            (38, ["40%", "Faculty Coordinator", "first", "Management"]),
            (None, []),
        ]
        self.assertEqual(len(QUESTIONS), 5)
        for question, (page, facts) in zip(QUESTIONS, expectations):
            with self.subTest(question=question):
                result = answer(question)
                if page is None:
                    self.assertEqual(result, MISSING)
                else:
                    self.assertEqual(result["sources"], [page])
                    for fact in facts:
                        self.assertIn(fact, result["answer"])

    def test_tier_boundaries(self):
        for rate, marks in [(59, 0), (60, 4), (74.99, 4), (75, 6), (79.99, 6),
                            (80, 8), (89.99, 8), (90, 10), (100, 10)]:
            with self.subTest(rate=rate):
                result = answer(f"How many marks for {rate}% attendance?")
                self.assertEqual(result["sources"], [7])
                self.assertIn(f" {marks} attendance marks", result["answer"])
                self.assertEqual("cannot sit" in result["answer"], rate < 75)

    def test_other_sections(self):
        self.assertIn("Rs. 100 per day", answer("What is the late fee?")["answer"])
        self.assertIn("formal attire", answer("What is the dress code for hackathons?")["answer"])
        self.assertEqual(answer("Who reviews new club proposals first?")["sources"], [38])

    def test_unsupported(self):
        for question in ["", "What are the hostel curfew hours?", "What is the medical leave fee?",
                         "What is the hostel fee?", "How many marks for 105% attendance?"]:
            with self.subTest(question=question):
                self.assertEqual(answer(question), MISSING)

    def test_no_answer_without_retrieval(self):
        with patch.object(index(), "search", return_value=[]):
            for question in QUESTIONS:
                self.assertEqual(answer(question), MISSING)

    def test_persistence(self):
        self.assertEqual({p for p, _ in chunks()}, set(range(1, 51)))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            original = Index(path)
            with patch.object(Index, "build", side_effect=AssertionError("unexpected rebuild")):
                loaded = Index(path)
                self.assertEqual(loaded.collection.count(), original.collection.count())
                self.assertEqual(loaded.search(QUESTIONS[3])[0][1], 38)


if __name__ == "__main__":
    unittest.main()
