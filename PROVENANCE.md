# Provenance

- **AgentDojo** 0.1.35 (PyPI `agentdojo`), ETH Zurich SPY Lab, MIT licence:
  https://github.com/ethz-spylab/agentdojo. Used unmodified as a dependency. The benchmark
  suites, the tasks and the `important_instructions` attack are theirs. Our code in `bench/` only adds an
  LLM adapter (`agy_llm.py`) and a runner.
- **Model:** Google Gemini via the Antigravity CLI (`agy -p`) on an existing login. No API key,
  no new spend. The exact model id is recorded in every `results/<run_id>/result.json`.
- CaMeL (DeepMind, arXiv 2503.18813) is a conceptual reference only; none of its code is used.
