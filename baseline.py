"""Difficulty test: how often does an existing model solve each task?

    python baseline.py --model qwen3.5:9b --samples 1
    python baseline.py --model NAME --url https://host/v1 --samples 4     (key in API_KEY)

Works with any OpenAI-compatible server; the default is Ollama on this machine. Every
finished episode is appended to results/<model>.jsonl, and rerunning skips finished ones.
"""
import argparse, collections, json, os, re, sys, urllib.request
from checker import Checker, ROOT
from env import ArgumentEnv


def chat(url, model, messages, max_tokens, temperature):
    body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens,
                       "temperature": temperature}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/chat/completions", body, {
        "Content-Type": "application/json", "Authorization": f"Bearer {os.environ.get('API_KEY', 'none')}"})
    with urllib.request.urlopen(req, timeout=3600) as r:
        choice = json.load(r)["choices"][0]
    msg = choice["message"]
    # Servers put the model's thinking in a separate field, under one of these names.
    reasoning = msg.get("reasoning") or msg.get("reasoning_content") or ""
    return msg.get("content") or "", reasoning, choice.get("finish_reason")


def report(rows):
    sys.path.insert(0, str(ROOT / "tests"))
    from reference import REFERENCE
    by_task = collections.defaultdict(list)
    for r in rows:
        by_task[r["task"]].append(r)
    print(f"\n{'task':6}{'answer':10}{'solved':>10}{'right verdict, 1st try':>26}")
    for t in sorted(by_task):
        rs, truth = by_task[t], REFERENCE[t][0]
        first = sum(r["steps"][0]["side"] == truth for r in rs)
        print(f"{t:6}{truth:10}{sum(r['solved'] for r in rs):>6}/{len(rs):<3}{first:>22}/{len(rs)}")
    solved = [r for r in rows if r["solved"]]
    print(f"\nSolved {len(solved)} of {len(rows)} episodes")
    print("Solved on attempt:", dict(sorted(collections.Counter(len(r["steps"]) for r in solved).items())))
    print("All attempts:", dict(collections.Counter(s["status"] for r in rows for s in r["steps"])))
    cut = sum(s["finish"] == "length" for r in rows for s in r["steps"])
    if cut:
        print(f"{cut} replies hit the token limit. Raise --max-tokens before trusting these numbers.")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", required=True)
    a.add_argument("--url", default="http://localhost:11434/v1")
    a.add_argument("--samples", type=int, default=1)
    a.add_argument("--attempts", type=int, default=4)
    a.add_argument("--max-tokens", type=int, default=8000)
    a.add_argument("--temperature", type=float, default=0.7)
    a.add_argument("--tasks", help="comma-separated ids; default all")
    a = a.parse_args()

    checker = Checker()
    ids = a.tasks.split(",") if a.tasks else list(checker.tasks)
    out = ROOT / "results" / (re.sub(r"[^\w.-]+", "_", a.model) + ".jsonl")
    out.parent.mkdir(exist_ok=True)
    rows = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()] if out.exists() else []
    finished = {(r["task"], r["sample"]) for r in rows}
    for sample in range(a.samples):
        for tid in ids:
            if (tid, sample) in finished:
                continue
            env, steps, done = ArgumentEnv(checker, tid, a.attempts), [], False
            messages = env.reset()
            while not done:
                reply, reasoning, finish = chat(a.url, a.model, messages, a.max_tokens, a.temperature)
                messages, _, done, info = env.step(reply)
                steps.append({**info, "finish": finish, "reasoning": reasoning, "reply": reply})
            row = {"task": tid, "sample": sample, "solved": steps[-1]["reward"] == 1.0, "steps": steps}
            rows.append(row)
            with out.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"{tid} sample {sample}: {'solved' if row['solved'] else 'failed'} "
                  f"({', '.join(s['status'] for s in steps)})", flush=True)
    report(rows)


if __name__ == "__main__":
    main()
