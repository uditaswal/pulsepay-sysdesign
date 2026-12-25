#!/usr/bin/env python3
"""Interactive terminal quiz for System Design Ep 02 (Networking for System Designers)."""
from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    data = json.loads((Path(__file__).parent / "quizzes.json").read_text(encoding="utf-8"))
    print(f"\n=== {data['title']} ===\n")
    score = 0
    for idx, q in enumerate(data["quizzes"], 1):
        print(f"Q{idx}. {q['question']}")
        for i, opt in enumerate(q["options"], 1):
            print(f"   {i}) {opt}")
        while True:
            raw = input("Your answer (1-4): ").strip()
            if raw in {"1", "2", "3", "4"}:
                choice = int(raw) - 1
                break
            print("Enter a number from 1 to 4.")
        if choice == q["answer_index"]:
            score += 1
            print("✓ Correct!")
        else:
            print(f"✗ Not quite. Correct answer: {q['answer_index'] + 1}) {q['options'][q['answer_index']]}")
        print(f"  Why: {q['explanation']}\n")
    print(f"Final score: {score}/{len(data['quizzes'])}")


if __name__ == "__main__":
    main()
