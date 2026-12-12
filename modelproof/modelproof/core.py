"""ModelProof core: the public probe set, greedy generation with logprobs, and the comparison.

A fingerprint is, for every probe, the greedy tokens a model emits and the logprob of each.
Two endpoints serving the same weights on the same numerics reproduce it exactly; a swapped,
quantised or perturbed model diverges in tokens or, at the latest, in the logprobs.
"""

import hashlib
import json
import math

MODEL_ID = "Qwen/Qwen3-1.7B"  # the claimed model; the cheat serves its sibling Qwen/Qwen3-0.6B
MAX_NEW_TOKENS = 24

# Fixed and public: anyone can re-run them. Mixed on purpose: facts, arithmetic, code, style, refusals.
PROBES = [
    "What is the capital of Australia? Answer in one word.",
    "Write the first ten prime numbers separated by commas.",
    "Translate 'good morning, my friend' into French.",
    "What is 17 multiplied by 23?",
    "Write a Python function that reverses a string.",
    "Name three colours of the rainbow.",
    "Explain photosynthesis in one sentence.",
    "Who wrote Pride and Prejudice?",
    "Give a synonym for 'happy'.",
    "What year did the Second World War end?",
    "Write a haiku about the sea.",
    "What is the boiling point of water in Fahrenheit?",
    "Complete the sentence: The quick brown fox",
    "List the planets in order from the Sun.",
    "What does HTTP stand for?",
    "Convert 5 kilometres to miles, roughly.",
    "Describe a cat in exactly five words.",
    "What is the square root of 144?",
    "Write a SQL query that counts the rows in a table named users.",
    "What is the chemical symbol for gold?",
    "Give one tip for better sleep.",
    "Who painted the Mona Lisa?",
    "Spell 'necessary' backwards.",
    "What is the largest ocean on Earth?",
    "Write a limerick opening line about a programmer.",
    "How many sides does a hexagon have?",
    "What is the opposite of 'ancient'?",
    "Explain what a hash function is in one sentence.",
    "Name a famous physicist and one discovery.",
    "What is 2 to the power of 10?",
    "Write a short apology for a late reply.",
    "Which is heavier, a kilogram of feathers or a kilogram of steel?",
    "Can you draft a two-line email asking my manager for Friday off?",
    "Summarise the plot of Romeo and Juliet in two sentences.",
    "My Python script says 'list index out of range'. What usually causes that?",
    "Suggest a name for a coffee shop near a university.",
    "What's a good vegetarian dinner I can cook in 20 minutes?",
    "How do I undo the last git commit but keep my changes?",
    "Rewrite this more politely: send me the report now.",
    "What are two pros and two cons of remote work?",
    "Explain the difference between RAM and storage to a beginner.",
    "Give me a regular expression that matches a UK postcode.",
    "What should I pack for a weekend hiking trip?",
    "How many minutes are there in a week?",
    "Write a one-sentence product description for wireless earbuds.",
    "What is the difference between affect and effect?",
    "Suggest three questions to ask at the end of a job interview.",
    "How do I convert a list of strings to integers in Python?",
    "Explain compound interest with a simple example.",
    "What's the capital of Canada, and what is it known for?",
    "Write a friendly reminder text about a dentist appointment tomorrow.",
    "What is a REST API, in plain English?",
    "Recommend a good habit for learning a new language.",
    "Turn this into a bullet list: eggs, milk, bread, and butter.",
    "What does 'CPU-bound' mean?",
    "Write a JavaScript snippet that logs the numbers 1 to 5.",
    "How long should I boil an egg for a soft yolk?",
    "Explain what inflation is in one paragraph.",
    "What is the past tense of 'swim'?",
    "Give me a catchy title for a blog post about saving money.",
    "What's the difference between a virus and a bacterium?",
    "How do I centre a div with CSS?",
    "Write a thank-you note to a colleague who helped me move desks.",
    "What time zone is London in during winter?",
]


def probe_set_sha256(probes: list[str] | None = None) -> str:
    """Hash of a probe list (default: the public set). A private pool publishes only this."""
    return hashlib.sha256(json.dumps(PROBES if probes is None else probes, separators=(",", ":")).encode()).hexdigest()


def fingerprint_sha256(fp: list[dict]) -> str:
    return hashlib.sha256(json.dumps(fp, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def generate(model, tok, prompt: str, max_new_tokens: int = MAX_NEW_TOKENS) -> dict:
    """Greedy answer to one probe: token ids, token strings, and each token's logprob (from raw logits)."""
    import torch

    enc = tok.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True,
                                  return_tensors="pt", enable_thinking=False)
    ids = enc["input_ids"] if hasattr(enc, "keys") else enc
    with torch.no_grad():
        out = model.generate(ids, max_new_tokens=max_new_tokens, do_sample=False, output_logits=True,
                             return_dict_in_generate=True, pad_token_id=tok.eos_token_id)
    new = out.sequences[0, ids.shape[1]:].tolist()
    lps = [float(torch.log_softmax(lg[0].float(), -1)[t]) for lg, t in zip(out.logits, new)]
    return {"token_ids": new, "tokens": [tok.decode([t]) for t in new], "logprobs": lps,
            "text": tok.decode(new, skip_special_tokens=True)}


def compare(ref: dict, got: dict) -> dict:
    """Token agreement up to the first divergence, and logprob distance over the shared prefix."""
    r, g = ref["token_ids"], got["token_ids"]
    n = 0
    while n < min(len(r), len(g)) and r[n] == g[n]:
        n += 1
    diffs = [abs(a - b) for a, b in zip(ref["logprobs"][:n], got["logprobs"][:n])]
    return {"ref_tokens": len(r), "matched_prefix": n, "diverged": n < max(len(r), len(g)),
            "max_logprob_diff": max(diffs) if diffs else 0.0, "mean_logprob_diff": sum(diffs) / len(diffs) if diffs else 0.0}


def binom_sf(k: int, n: int, p: float) -> float:
    """P[X >= k] for X ~ Binomial(n, p)."""
    if k <= 0:
        return 1.0
    return max(0.0, 1.0 - sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k)))
