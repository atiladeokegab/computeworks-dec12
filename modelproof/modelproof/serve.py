"""OpenAI-style endpoints in one process, all claiming to be the same model.

Every endpoint answers as the claimed model (Qwen3-1.7B):
  /honest/v1     the real weights
  /sibling/v1    secretly Qwen3-0.6B, the cheaper sibling
  /q4/v1         secretly the claimed weights quantised to 4 bits (round-to-nearest, groups of 128, as cheap hosts do)
  /perturb/v1    secretly the claimed weights plus small noise (tampered), only with --perturb

uv run python -m modelproof.serve --port 8090
"""

import argparse
import time

import torch
import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer

from modelproof.core import MAX_NEW_TOKENS, MODEL_ID, generate


SIBLING = "Qwen/Qwen3-0.6B"


def load_cheat(kind: str):
    if kind == "sibling":
        return AutoModelForCausalLM.from_pretrained(SIBLING, dtype=torch.float32).eval()
    m = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32).eval()
    if kind == "q4":  # 4-bit symmetric RTN per group of 128, dequantised back to fp32 so it runs on CPU
        with torch.no_grad():
            for mod in m.modules():
                if isinstance(mod, torch.nn.Linear) and mod.weight.shape[1] % 128 == 0:
                    w = mod.weight.view(-1, 128)
                    scale = w.abs().amax(dim=1, keepdim=True).clamp(min=1e-8) / 7
                    w.copy_((w / scale).round().clamp(-8, 7) * scale)
        return m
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
    ap.add_argument("--perturb", action="store_true", help="also serve /perturb (one more copy in memory)")
    ap.add_argument("--port", type=int, default=8090)
    args = ap.parse_args()
    torch.set_num_threads(2)  # shared VM
    tok = AutoTokenizer.from_pretrained(MODEL_ID)
    honest = AutoModelForCausalLM.from_pretrained(MODEL_ID, dtype=torch.float32).eval()
    models = {"honest": honest, "sibling": load_cheat("sibling"), "q4": load_cheat("q4")}
    if args.perturb:
        models["perturb"] = load_cheat("perturb")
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
