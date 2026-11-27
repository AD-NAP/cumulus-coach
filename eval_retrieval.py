"""Retrieval eval: hit rate on on-topic cases, cutoff refusals on off-topic cases. No Claude calls, so it's free."""
import json

from answer import MAX_DISTANCE
from retrieve import retrieve

CASES_PATH = "evals/cases.json"
K = 3  # same k that answer() uses


def load_cases(path=CASES_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def is_hit(expected, notes):
    """A hit: the expected page is the source of at least one retrieved chunk."""
    return expected in [note["source"] for note in notes]


def is_chunk_hit(phrase, notes):
    """Stricter: a retrieved chunk holds the answer itself. The phrase survives any chunk size, ids and distances don't."""
    return any(phrase in note["text"] for note in notes)


def is_refused(notes, max_distance=MAX_DISTANCE):
    """The same check as the guard clause in answer(): the best chunk is too far."""
    return notes[0]["distance"] > max_distance


def evaluate(cases, retrieve_fn=retrieve, k=K, max_distance=MAX_DISTANCE):
    """Score every case. On-topic cases count towards hit rate, off-topic ones (source None) towards refusals."""
    results = []
    for case in cases:
        notes = retrieve_fn(case["question"], k=k)
        on_topic = case["source"] is not None
        refused = is_refused(notes, max_distance)
        passed = is_hit(case["source"], notes) if on_topic else refused
        chunk_hit = on_topic and is_chunk_hit(case["expected"], notes)
        results.append({"question": case["question"], "on_topic": on_topic, "passed": passed,
                        "chunk_hit": chunk_hit, "refused": refused, "best": notes[0]["distance"]})

    on = [r for r in results if r["on_topic"]]
    off = [r for r in results if not r["on_topic"]]
    return {
        "results": results,
        "hits": sum(r["passed"] for r in on), "on_topic": len(on),        # True counts as 1
        "chunk_hits": sum(r["chunk_hit"] for r in on),
        "wrongly_refused": sum(r["refused"] for r in on),                 # a hit the cutoff throws away
        "refused": sum(r["passed"] for r in off), "off_topic": len(off),
    }


def rate(part, whole):
    return part / whole if whole else 0.0  # no cases: report 0 instead of dividing by zero


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Score retrieval against evals/cases.json.")
    parser.add_argument("--collection", default="aws_docs", help="for example aws_docs_200 after ingest.py --size 200")
    parser.add_argument("--k", type=int, default=K, help="chunks retrieved per question")
    args = parser.parse_args()

    print(f"collection {args.collection}, k={args.k}\n")
    report = evaluate(load_cases(), retrieve_fn=lambda q, k: retrieve(q, k=k, collection=args.collection), k=args.k)
    for r in report["results"]:
        if r["on_topic"]:
            label = ("chunk" if r["chunk_hit"] else "page" if r["passed"] else "MISS") + (" CUT" if r["refused"] else "")
        else:
            label = "refused" if r["passed"] else "PASSED"
        print(f"{label:9}  {r['best']:.3f}  {r['question']}")
    print()
    print(f"page hit rate:  {report['hits']}/{report['on_topic']} = {rate(report['hits'], report['on_topic']):.0%}")
    print(f"chunk hit rate: {report['chunk_hits']}/{report['on_topic']} = "
          f"{rate(report['chunk_hits'], report['on_topic']):.0%}")
    print(f"on-topic wrongly refused by cutoff: {report['wrongly_refused']}/{report['on_topic']}")
    print(f"off-topic refused by cutoff: {report['refused']}/{report['off_topic']} "
          f"= {rate(report['refused'], report['off_topic']):.0%}")
