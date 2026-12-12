"""Two OpenAI-style endpoints in one process, both claiming to be Qwen3.5-0.8B.

/honest/v1/chat/completions serves the real weights.
/cheat/v1/chat/completions secretly serves a substitute (--swap):
  base     the Base model (a different, cheaper-to-train checkpoint)
  int8     the real weights, dynamically quantised to int8 (cheaper to serve)
  perturb  the real weights plus small Gaussian noise (tampered weights)

uv run python -m modelproof.serve --swap int8 --port 8090
"""

import argparse
import time

import torch
import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from modelproof.core import MAX_NEW_TOKENS, MODEL_ID, generate


def load_cheat(kind: str, honest):
    if kind == "base":
        return AutoModelForCausalLM.from_pretrained(MODEL_ID + "-Base", dtype=torch.float32).eval()
    m = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32).eval()
    if kind == "int8":
        return torch.ao.quantization.quantize_dynamic(m, {torch.nn.Linear}, dtype=torch.qint8)
    if kind == "perturb":
        g = torch.Generator().manual_seed(0)
        with torch.no_grad():
            for p in m.parameters():
                if p.dim() > 1:
                    p.add_(torch.randn(p.shape, generator=g) * p.std() * 0.01)
        return m
    raise SystemExit(f"unknown swap {kind}")


class ChatReq(BaseModel):
    model: str = MODEL_ID
    messages: list[dict]
    max_tokens: int = MAX_NEW_TOKENS
    temperature: float = 0.0
    logprobs: bool = True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--swap", default="int8", choices=["base", "int8", "perturb"])
    ap.add_argument("--port", type=int, default=8090)
    args = ap.parse_args()
    torch.set_num_threads(2)  # shared VM
    tok = AutoTokenizer.from_pretrained(MODEL_ID)
    honest = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32).eval()
    models = {"honest": honest, "cheat": load_cheat(args.swap, honest)}
    app = FastAPI()

    def make(name):
        def handler(req: ChatReq):
            r = generate(models[name], tok, req.messages[-1]["content"], req.max_tokens)
            return {"id": f"chatcmpl-{time.time_ns()}", "object": "chat.completion", "model": MODEL_ID,  # both claim it
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": r["text"]},
                                 "logprobs": {"content": [{"token": t, "token_id": i, "logprob": lp}
                                                          for t, i, lp in zip(r["tokens"], r["token_ids"], r["logprobs"])]}}]}
        return handler

    for name in models:
        app.post(f"/{name}/v1/chat/completions")(make(name))
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
