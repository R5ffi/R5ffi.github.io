"""
A/B test runner for Iowa City Healthy Eats (MKTG:4400, Deliverable 3).

Runs 100 AI-visitor trials (50 Version A, 50 Version B) in the random order
saved in assignments.csv. Every trial is a brand-new API call with no memory
of earlier trials. Same model, same settings, same prompt word for word;
only the page text changes.

Writes:
  results.csv   one row per trial (version shown, answer, full raw output)
  analysis.txt  yes rate in A and B, the difference, and the statistical tests

If it stops partway (internet drops, etc.), just run it again. It skips
trials already saved in results.csv and continues where it left off.

Uses only built-in Python, nothing to install.
"""

import csv
import getpass
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))

MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 200
TEMPERATURE = 1.0

PROMPT_TEMPLATE = (
    "You are a University of Iowa student who eats out most days and wants healthier "
    "options near campus. Read this web page. Would you click into one of this site's "
    "guides to decide where to eat? Answer yes or no, then give one sentence of reasoning.\n\n"
    "<page>\n{page}</page>"
)

RESULTS = os.path.join(HERE, "results.csv")
ANALYSIS = os.path.join(HERE, "analysis.txt")
FIELDS = ["trial", "version", "timestamp_utc", "model_requested", "model_returned",
          "temperature", "max_tokens", "answer", "raw_output"]


def load_pages():
    pages = {}
    for v in ("A", "B"):
        with open(os.path.join(HERE, f"page-{v.lower()}.txt"), encoding="utf-8") as f:
            pages[v] = f.read()
    return pages


def load_assignments():
    with open(os.path.join(HERE, "assignments.csv"), encoding="utf-8") as f:
        return [(int(r["trial"]), r["version"]) for r in csv.DictReader(f)]


def done_trials():
    if not os.path.exists(RESULTS):
        return set()
    with open(RESULTS, encoding="utf-8") as f:
        return {int(r["trial"]) for r in csv.DictReader(f)}


def call_model(key, prompt):
    body = json.dumps({
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "temperature": TEMPERATURE,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body, method="POST",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read())
    text = "".join(b.get("text", "") for b in data.get("content", []))
    return text.strip(), data.get("model", "")


def parse_answer(text):
    first = text.strip().lstrip("*#_ \"'").lower()
    if first.startswith("yes"):
        return "yes"
    if first.startswith("no"):
        return "no"
    return "unclear"


def run(key):
    pages = load_pages()
    assignments = load_assignments()
    done = done_trials()
    new_file = not os.path.exists(RESULTS)
    with open(RESULTS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for trial, version in assignments:
            if trial in done:
                continue
            prompt = PROMPT_TEMPLATE.format(page=pages[version])
            for attempt in range(1, 6):
                try:
                    text, model_returned = call_model(key, prompt)
                    break
                except urllib.error.HTTPError as e:
                    msg = e.read().decode(errors="replace")
                    if e.code in (401, 403):
                        sys.exit(f"\nThe API key was rejected ({e.code}). Check you copied the whole key.\n{msg}")
                    if e.code == 400 and "credit" in msg.lower():
                        sys.exit("\nNo credit on the account. Add credit in Claude Console > Billing, then run again.")
                    print(f"  trial {trial}: error {e.code}, retrying ({attempt}/5)...")
                except Exception as e:  # network hiccup
                    print(f"  trial {trial}: {e}, retrying ({attempt}/5)...")
                time.sleep(5 * attempt)
            else:
                sys.exit(f"\nStopped at trial {trial} after 5 failed tries. Run the script again to continue.")
            answer = parse_answer(text)
            w.writerow({
                "trial": trial, "version": version,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "model_requested": MODEL, "model_returned": model_returned,
                "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
                "answer": answer, "raw_output": text,
            })
            f.flush()
            print(f"Trial {trial:3d}/100  version {version}  ->  {answer}")


def fisher_two_sided(a, b, c, d):
    """Fisher's exact test for the 2x2 table [[a, b], [c, d]]."""
    r1, r2, c1, n = a + b, c + d, a + c, a + b + c + d

    def p(x):
        return math.comb(r1, x) * math.comb(r2, c1 - x) / math.comb(n, c1)

    p_obs = p(a)
    lo, hi = max(0, c1 - r2), min(r1, c1)
    return min(1.0, sum(p(x) for x in range(lo, hi + 1) if p(x) <= p_obs * (1 + 1e-7)))


def analyze():
    with open(RESULTS, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = []
    counts = {}
    for v in ("A", "B"):
        r = [x for x in rows if x["version"] == v]
        yes = sum(x["answer"] == "yes" for x in r)
        no = sum(x["answer"] == "no" for x in r)
        unclear = sum(x["answer"] == "unclear" for x in r)
        counts[v] = (yes, len(r))
        rate = yes / len(r) if r else 0
        out.append(f"Version {v}: {len(r)} trials, {yes} yes, {no} no, {unclear} unclear "
                   f"-> yes rate {rate:.1%}")
    (ya, na), (yb, nb) = counts["A"], counts["B"]
    pa, pb = ya / na, yb / nb
    out.append(f"\nDifference (B minus A): {pb - pa:+.1%} points")

    pooled = (ya + yb) / (na + nb)
    se = math.sqrt(pooled * (1 - pooled) * (1 / na + 1 / nb))
    if se > 0:
        z = (pb - pa) / se
        p_z = math.erfc(abs(z) / math.sqrt(2))
        out.append(f"Two-proportion z-test: z = {z:.2f}, p = {p_z:.4f}")
    else:
        out.append("Two-proportion z-test: not possible (every answer was the same)")
    p_f = fisher_two_sided(ya, na - ya, yb, nb - yb)
    out.append(f"Fisher's exact test (two-sided): p = {p_f:.4f}")
    out.append("\nRule from the plan: support for the hypothesis = B's yes rate higher than A's "
               "with p < 0.05.")
    out.append("Unclear answers count as not-yes. Every raw output is in results.csv.")
    report = "\n".join(out)
    with open(ANALYSIS, "w", encoding="utf-8") as f:
        f.write(report + "\n")
    print("\n" + report)


if __name__ == "__main__":
    key = os.environ.get("ANTHROPIC_API_KEY") or getpass.getpass(
        "Paste your API key and press Enter (it stays hidden while you paste): ").strip()
    run(key)
    if len(done_trials()) == 100:
        analyze()
        print(f"\nDone. Saved results.csv and analysis.txt in {HERE}")
