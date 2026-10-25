# Comparative RAG on Legal Documents

A side-by-side implementation of five Retrieval-Augmented Generation (RAG) architectures, applied to the same corpus of Indian legal statutes: **BNS** (Bharatiya Nyaya Sanhita), **BNSS** (Bharatiya Nagarik Suraksha Sanhita), and **BSA** (Bharatiya Sakshya Adhiniyam).

The goal is to compare retrieval strategies, not just answer questions. All five implementations share the same chunking, embedding model, and LLM so that differences in output come from the retrieval method itself.

The full write up is on Medium in two parts. Part 1 covers how each variant works and when to use which. Part 2 measures how many tokens each one uses and how often each one answers correctly.

📖 [Part 1: Five Ways to Retrieve: Comparing RAG Architectures on Legal Statutes](https://medium.com/@haryakshbhardwaj/comparing-different-types-of-rag-5ac6f6a1782f)

📖 [Part 2: Comparing Different Types of RAG, Token Counts](https://medium.com/@haryakshbhardwaj/five-ways-to-retrieve-comparing-rag-architectures-on-legal-statutes-part-2-token-counts-0bb4cf4bdc40)

## RAG variants implemented

| Variant | Retrieval method |
|---|---|
| Vector RAG | Dense embedding similarity search (FAISS) |
| Keyword RAG | BM25 sparse keyword matching |
| Hybrid RAG | Vector + BM25 results merged and deduplicated |
| Tree RAG | Routes query to the correct statute (BNS / BNSS / BSA) before retrieving |
| Graph RAG | BM25 retrieval expanded with neighboring chunks |

## Shared configuration

- **Chunking:** `RecursiveCharacterTextSplitter`, chunk size 1000, overlap 200
- **Embedding model:** `all-MiniLM-L6-v2` (Sentence-Transformers)
- **LLM:** `phi3:mini` via Ollama (local inference)
- **Context window:** k = 5 chunks per query

## Project structure

```
simple-rag/
├── README.md
├── requirements.txt
├── pdfs/                  # Source statutes (not included, see below)
│   ├── bns.pdf
│   ├── bnss.pdf
│   └── bsa.pdf
├── src/
│   ├── vector_rag.py
│   ├── keyword_rag.py
│   ├── hybrid_rag.py
│   ├── tree_rag.py
│   ├── graph_rag.py
│   ├── compare_tokens.py
│   └── evaluate_quality.py
├── questions.json          # 50 test questions with the key facts each answer should contain
├── results/                # Raw answers, scores (quality.csv) and the heatmap
└── samples/                # Example query/answer screenshots
    ├── vector_rag_sample.png
    ├── keyword_rag_sample.png
    ├── hybrid_rag_sample.png
    ├── tree_rag_sample.png
    └── graph_rag_sample.png
```

## Setup

1. Install [Ollama](https://ollama.com) and pull the model:
   ```
   ollama pull phi3:mini
   ```
2. Install Python dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Place `bns.pdf`, `bnss.pdf`, and `bsa.pdf` in the `pdfs/` directory.

## Usage

Run any variant from the project root:

```
python src/vector_rag.py
```

Type a question at the `Ask:` prompt. Type `exit` to quit.

After every answer the script prints how many tokens the call used:

```
Tokens: 1287 in, 248 out, 1535 total
```

The numbers come straight from Ollama (`prompt_eval_count` and `eval_count`), so they are the model's real token counts, not an estimate.

## Token usage

To compare token usage across all five variants, run:

```
python src/compare_tokens.py
```

It sends the same six questions to each script and prints the average input, output, and total tokens per question.

Results on `phi3:mini`, average tokens per question over the six questions:

| Variant | Input | Output | Total |
|---|---|---|---|
| Vector RAG | 1230 | 220 | 1450 |
| Keyword RAG | 1214 | 93 | 1307 |
| Hybrid RAG | 1250 | 142 | 1392 |
| Tree RAG | 1290 | 124 | 1415 |
| Graph RAG | 1287 | 239 | 1526 |

Input tokens are mostly the retrieved context, so they stay close because every variant sends at most 5 chunks of about 1000 characters. The bigger difference is in output. Keyword RAG gave the shortest answers and Graph RAG the longest, partly because its prompt asks for section numbers and penalties. Output tokens will vary a little between runs since the model is not deterministic.

## Answer quality

To score all five variants on the same 50 questions, run:

```
python src/evaluate_quality.py
```

It sends every question in `questions.json` to each script, saves the raw answers in `results/`, and writes `results/quality.csv` and `results/quality_heatmap.png`. On a laptop CPU it takes about 1 to 1.5 hours per variant. Saved answers are reused, so delete a `results/raw_*.txt` file to run that variant again.

### How answers are scored

- 45 questions come from the statutes: 17 from BNS, 16 from BNSS and 12 from BSA. Each one lists one or two key facts taken word for word from the statute text, for example "three years" and "fine" for the punishment for theft. An answer scores 1 if it contains all of them, 0.5 if it contains half, and 0 if it contains none. Numbers written as digits count, so "3 years" matches "three years".
- 5 questions are not covered by any of the three documents, such as the repo rate or the number of Lok Sabha seats. An answer scores 1 only if it says the documents do not contain the answer. Answering from the model's own memory scores 0.

Every score can be checked against the full answer in `results/quality.csv`.

### Results

Average score on `phi3:mini` (1.0 is best):

| Variant | Overall | BNS | BNSS | BSA | Out of scope |
|---|---|---|---|---|---|
| Vector RAG | 0.66 | 0.65 | 0.59 | 0.79 | 0.60 |
| Keyword RAG | 0.66 | 0.62 | 0.56 | 0.79 | 0.80 |
| Hybrid RAG | 0.58 | 0.62 | 0.50 | 0.46 | 1.00 |
| Tree RAG | 0.64 | 0.65 | 0.59 | 0.71 | 0.60 |
| Graph RAG | 0.58 | 0.56 | 0.62 | 0.71 | 0.20 |

![Answer score per question for each variant](results/quality_heatmap.png)

What stands out:

- **Keyword RAG matches Vector RAG at half the output.** Both score 0.66 overall, but keyword answers average 132 output tokens against 254 for vector, and keyword needs no embedding model at all.
- **Hybrid RAG is the most honest and the least accurate on evidence law.** It refused all 5 out of scope questions but scored only 0.46 on BSA.
- **Graph RAG answers from memory when the documents have nothing.** It refused only 1 of the 5 out of scope questions and answered the rest from the model's own knowledge, for example "There are 543 seats in the Lok Sabha".
- **Some questions fail everywhere.** No variant listed the kinds of punishment in BNS, and almost none handled the zero FIR question. When the right chunk is not retrieved, the small model fills the gap with old IPC section numbers.

### A bug the evaluation found

The first run gave Tree RAG a BNSS score of 0.09. The router checked for "BNS" in the question before "BNSS", and since "BNSS" contains "BNS", every BNSS question was sent to the BNS document. `tree_rag.py` now checks for "BNSS" first, and the table above is from the fixed version.

### Limits

- Key fact matching is strict. A correct answer that paraphrases a number or a term can still lose points.
- Every variant ran once on one small local model, and the answers change slightly between runs.
- With 50 questions, a gap of a few hundredths is one or two answers, so treat it as a tie.

## Sample output

Each `samples/` screenshot shows the same query, *"What is the punishment for organized crime under BNS?"* run against all five variants, illustrating how retrieval strategy affects the retrieved context and final answer.

## When to use which

Each variant trades off differently on speed, setup cost, and retrieval quality depending on the query type. The theory and examples are in [Part 1](https://medium.com/@haryakshbhardwaj/comparing-different-types-of-rag-5ac6f6a1782f).

## Further reading

- [Part 1: Five Ways to Retrieve: Comparing RAG Architectures on Legal Statutes](https://medium.com/@haryakshbhardwaj/comparing-different-types-of-rag-5ac6f6a1782f)
- [Part 2: Comparing Different Types of RAG, Token Counts](https://medium.com/@haryakshbhardwaj/five-ways-to-retrieve-comparing-rag-architectures-on-legal-statutes-part-2-token-counts-0bb4cf4bdc40)
