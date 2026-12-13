"""The pronoun practice gives all six grammatical persons equal exposure."""

import json
import unittest
from collections import Counter
from pathlib import Path
from typing import Any


class PronounBalanceTest(unittest.TestCase):
    def test_six_persons_have_ten_forms_each(self) -> None:
        path = (
            Path(__file__).resolve().parents[1]
            / "app/src/petitsPas/assets/games/le-present-1-qui-parle.json"
        )
        game = json.loads(path.read_text(encoding="utf-8"))
        persons = {
            "je": "je",
            "tu": "tu",
            "il": "il/elle",
            "elle": "il/elle",
            "nous": "nous",
            "vous": "vous",
            "ils": "ils/elles",
            "elles": "ils/elles",
        }
        counts = Counter(
            persons[form["answer"]]
            for question in game["questions"]
            for form in [question, *question["variations"]]
        )
        self.assertEqual(counts, {person: 10 for person in set(persons.values())})
        for question in game["questions"]:
            self.assertEqual(
                1,
                len({persons[form["answer"]] for form in [question, *question["variations"]]}),
            )


class ConjugationPersonBalanceTest(unittest.TestCase):
    def test_present_practice_has_two_slots_for_each_person(self) -> None:
        import re

        root = Path(__file__).resolve().parents[1] / "app/src/petitsPas/assets/games"
        person = {
            "je": "je",
            "j’": "je",
            "tu": "tu",
            "il": "il/elle",
            "elle": "il/elle",
            "nous": "nous",
            "vous": "vous",
            "ils": "ils/elles",
            "elles": "ils/elles",
        }

        def target(form: dict[str, Any]) -> str:
            prompt = form["prompt"]
            match = re.search(
                r"(?:côté de|Avec) « (je|tu|il|elle|nous|vous|ils|elles) »", prompt, re.I
            )
            if match:
                return person[match.group(1).lower()]
            if prompt.startswith("Quel pronom"):
                return person[form["answer"].lower()]
            if prompt.startswith("J’…"):
                return "je"
            match = re.match(r"^(Je|Tu|Il|Elle|Nous|Vous|Ils|Elles)\b", prompt)
            if match:
                return person[match.group(1).lower()]
            subject = prompt.split(" …")[0]
            if subject.startswith(("Les ", "Mes ", "Emma et Sara", "Papa et Tom")):
                return "ils/elles"
            if "vous" in subject:
                return "vous"
            if "nous" in subject:
                return "nous"
            self.assertIn(subject, {"Léa", "Papa", "Maman", "Le chat", "Le bébé", "Tom", "Emma"})
            return "il/elle"

        for number in (2, 3, 5, 6):
            with self.subTest(part=number):
                path = next(root.glob(f"le-present-{number}-*.json"))
                game = json.loads(path.read_text(encoding="utf-8"))
                slots = []
                for question in game["questions"]:
                    targets = {target(form) for form in [question, *question["variations"]]}
                    self.assertEqual(len(targets), 1)
                    slots.append(targets.pop())
                self.assertEqual(Counter(slots), {name: 2 for name in set(person.values())})


if __name__ == "__main__":
    unittest.main()
