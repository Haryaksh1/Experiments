# Score all five RAG scripts on the 50 questions in questions.json
# and save a CSV plus a heatmap in results/
import csv
import json
import os
import re
import subprocess
import sys

import matplotlib.pyplot as plt

scripts = {
    "vector": "src/vector_rag.py",
    "keyword": "src/keyword_rag.py",
    "hybrid": "src/hybrid_rag.py",
    "tree": "src/tree_rag.py",
    "graph": "src/graph_rag.py",
}

numbers = {
    "twenty-four": "24", "one": "1", "two": "2", "three": "3", "five": "5",
    "seven": "7", "ten": "10", "fourteen": "14", "fifteen": "15",
    "thirty": "30", "forty": "40", "sixty": "60", "ninety": "90",
}


def normalise(text):
    # The model often writes "3 years" where the statute says "three years"
    text = text.lower().replace("-", " ")
    for word, digit in numbers.items():
        text = re.sub(rf"\b{word.replace('-', ' ')}\b", digit, text)
    return re.sub(r"\s+", " ", text)


refusals = ["not found", "does not contain", "do not contain", "does not specify",
            "not specified", "no information", "not mentioned", "not provided"]


def score(answer, question):
    if question.get("expect_refusal"):
        # Correct only if it says the documents do not have the answer
        return 1.0 if any(p in answer.lower() for p in refusals) else 0.0
    answer = normalise(answer)
    hits = [k for k in question["must_include"] if normalise(k) in answer]
    return len(hits) / len(question["must_include"])


# Quick check that the scoring logic behaves
assert score("Up to 3 years, or fine", {"must_include": ["three years", "fine"]}) == 1.0
assert score("Information not found in provided documents.", {"must_include": ["fine"]}) == 0.0
assert score("Information not found in provided documents.", {"expect_refusal": True}) == 1.0
assert score("There are 543 seats in the Lok Sabha.", {"expect_refusal": True}) == 0.0

questions = json.load(open("questions.json", encoding="utf-8"))
os.makedirs("results", exist_ok=True)

rows = []
for name, path in scripts.items():
    raw_path = f"results/raw_{name}.txt"
    # Keep each run's raw output so a long evaluation can resume after a crash
    if not os.path.exists(raw_path):
        print(f"Running {name} RAG on {len(questions)} questions...", flush=True)
        out = subprocess.run(
            [sys.executable, path],
            input="\n".join(q["question"] for q in questions) + "\nexit\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        ).stdout
        open(raw_path, "w", encoding="utf-8").write(out)
    out = open(raw_path, encoding="utf-8").read()

    answers = re.findall(r"Answer:\s*\n(.*?)\n\s*Tokens: (\d+) in, (\d+) out", out, re.S)
    if len(answers) != len(questions):
        sys.exit(f"{name}: expected {len(questions)} answers, got {len(answers)}. Delete {raw_path} and rerun.")

    for q, (answer, tokens_in, tokens_out) in zip(questions, answers):
        rows.append({
            "rag": name,
            "id": q["id"],
            "document": q["document"] or "out of scope",
            "score": score(answer, q),
            "input_tokens": int(tokens_in),
            "output_tokens": int(tokens_out),
            "answer": answer.strip(),
        })

with open("results/quality.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

# Summary table: average score per RAG, overall and per document
groups = ["BNS", "BNSS", "BSA", "out of scope"]
print(f"\n{'RAG':<10}{'Overall':>9}" + "".join(f"{g:>14}" for g in groups))
for name in scripts:
    mine = [r for r in rows if r["rag"] == name]
    line = f"{name:<10}{sum(r['score'] for r in mine) / len(mine):>9.2f}"
    for g in groups:
        part = [r["score"] for r in mine if r["document"] == g]
        line += f"{sum(part) / len(part):>14.2f}"
    print(line)

# Heatmap: one row per question, one column per RAG
grid = [[next(r["score"] for r in rows if r["rag"] == name and r["id"] == q["id"]) for name in scripts] for q in questions]
fig, ax = plt.subplots(figsize=(7, 16))
image = ax.imshow(grid, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
ax.set_xticks(range(len(scripts)), labels=list(scripts))
ax.set_yticks(range(len(questions)), labels=[q["id"] for q in questions], fontsize=7)
ax.xaxis.tick_top()
ax.set_title("Answer score per question (1 = all key facts present)", pad=30)
fig.colorbar(image, ax=ax, fraction=0.04, pad=0.02)
fig.tight_layout()
fig.savefig("results/quality_heatmap.png", dpi=150)
print("\nSaved results/quality.csv and results/quality_heatmap.png")
