# Where these texts come from

- `kubernetes.txt`: 267,000 words from the [Kubernetes documentation](https://kubernetes.io/docs/) as it was on 15 November 2026,
  © The Kubernetes Authors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code, tables and lists are left out.
- `token_counts.jsonl`: 40 short texts, each with the tokens Claude Haiku 5.5 counted for it in December 2026.
  The three named `docs-...` come from the Kubernetes documentation, too.
- `word_numbers.json`: 24 numbers for each of 3,963 words. Made with [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5)
  (MIT License), which gives 384 for each, and squeezed to 24.
