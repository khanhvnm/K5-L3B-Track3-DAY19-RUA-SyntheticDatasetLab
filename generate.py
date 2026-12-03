"""Sinh dữ liệu: gọi model N task x K lượt, chấm bằng verifier, ghi log (xem INTERFACE.md mục 4).

Ví dụ:
    python generate.py --n 30 --k 3
    python generate.py --n 2 --k 1 --dry     # không gọi API, chỉ in prompt
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

import env

load_dotenv()

RUNS_DIR = Path(__file__).resolve().parent / "data" / "runs"


def call(client, model, prompt, temp):
    """Gọi model, retry khi lỗi tạm thời. Trả về (text, lỗi hoặc None)."""
    kw = {"temperature": temp} if temp is not None else {}
    err = None
    for i in range(4):
        try:
            r = client.chat.completions.create(
                model=model, messages=[{"role": "user", "content": prompt}], **kw)
            return r.choices[0].message.content or "", None
        except Exception as e:  # rate limit, mạng...
            err = f"{type(e).__name__}: {e}"
            print(f"  retry {i + 1}/4: {err}", file=sys.stderr)
            time.sleep(2 ** i)
    return "", err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10, help="số task")
    ap.add_argument("--k", type=int, default=3, help="số lượt mỗi task")
    ap.add_argument("--seed0", type=int, default=0)
    ap.add_argument("--model", default="meta-llama/llama-3.1-8b-instruct")
    ap.add_argument("--temp", type=float, default=0.8)
    ap.add_argument("--provider", choices=["openai", "openrouter"], default="openrouter",
                    help="openrouter: dùng OPENROUTER_API_KEY, model dạng meta-llama/llama-3.1-8b-instruct")
    ap.add_argument("--dry", action="store_true", help="không gọi API, chỉ in prompt")
    a = ap.parse_args()
    # o-series của OpenAI (o1, o3, o4-mini...) không nhận temperature
    temp = None if re.match(r"(openai/)?o\d", a.model) else a.temp

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if a.dry:
        for seed in range(a.seed0, a.seed0 + a.n):
            t = env.reset(seed)
            print(f"=== {t['task_id']} (level {t['level']}) ===\n{env.build_prompt(t)}\n")
        return

    try:
        import verifier
    except ImportError:
        sys.exit("Chưa có verifier.py (phần của Khánh). Pull về rồi chạy lại.")
    from openai import OpenAI
    if a.provider == "openrouter":
        key = os.getenv("OPENROUTER_API_KEY")
        if not key:
            sys.exit("Thiếu OPENROUTER_API_KEY trong .env")
        client = OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1")
    else:
        client = OpenAI()

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"run_{verifier.VERIFIER_VERSION}_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    total = passed_n = 0
    with open(path, "w", encoding="utf-8") as f:
        for seed in range(a.seed0, a.seed0 + a.n):
            task = env.reset(seed)
            prompt = env.build_prompt(task)  # không tự viết prompt
            for attempt in range(a.k):
                raw, err = call(client, a.model, prompt, temp)
                if err:  # lỗi API: không ghi, tránh đếm nhầm thành "model sai"
                    print(f"  bỏ qua {task['task_id']}#{attempt}: {err}", file=sys.stderr)
                    continue
                ok, reason = verifier.verify(task, raw)
                total += 1
                passed_n += bool(ok)
                f.write(json.dumps({
                    "task_id": task["task_id"], "seed": seed, "level": task["level"],
                    "attempt": attempt, "model": a.model, "temperature": temp,
                    "prompt": prompt, "raw_output": raw, "passed": bool(ok),
                    "reason": reason, "verifier_version": verifier.VERIFIER_VERSION,
                    "ts": datetime.now().isoformat(timespec="seconds"),
                }, ensure_ascii=False) + "\n")
                f.flush()
            print(f"{task['task_id']} level {task['level']}: xong ({passed_n}/{total} PASS)")
    print(f"ghi {total} lượt, PASS {passed_n} -> {path}")


if __name__ == "__main__":
    main()
