# Comparative RAG on Legal Documents

A side-by-side implementation of five Retrieval-Augmented Generation (RAG) architectures, applied to the same corpus of Indian legal statutes: **BNS** (Bharatiya Nyaya Sanhita), **BNSS** (Bharatiya Nagarik Suraksha Sanhita), and **BSA** (Bharatiya Sakshya Adhiniyam).

The goal is to compare retrieval strategies, not just answer questions. All five implementations share the same chunking, embedding model, and LLM so that differences in output come from the retrieval method itself.

The full write up is on Medium in two parts. Part 1 covers how each variant works and when to use which. Part 2 measures how many tokens each one uses.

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
│   └── compare_tokens.py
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

## Sample output

Each `samples/` screenshot shows the same query, *"What is the punishment for organized crime under BNS?"* run against all five variants, illustrating how retrieval strategy affects the retrieved context and final answer.

## When to use which

Each variant trades off differently on speed, setup cost, and retrieval quality depending on the query type. The theory and examples are in [Part 1](https://medium.com/@haryakshbhardwaj/comparing-different-types-of-rag-5ac6f6a1782f).

## Further reading

- [Part 1: Five Ways to Retrieve: Comparing RAG Architectures on Legal Statutes](https://medium.com/@haryakshbhardwaj/comparing-different-types-of-rag-5ac6f6a1782f)
- [Part 2: Comparing Different Types of RAG, Token Counts](https://medium.com/@haryakshbhardwaj/five-ways-to-retrieve-comparing-rag-architectures-on-legal-statutes-part-2-token-counts-0bb4cf4bdc40)

## Coming in the next update

A quantitative comparison of answer quality across all five variants using a fixed 50-question test set, with results visualized to make retrieval quality differences easier to compare at a glance.
