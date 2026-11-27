from eval_retrieval import evaluate, is_chunk_hit, is_hit, is_refused, load_cases, rate


def note(source, distance=0.5, text="..."):
    return {"text": text, "source": source, "distance": distance}


def test_hit_when_any_chunk_is_from_expected_page():
    assert is_hit("url-A", [note("url-B"), note("url-A"), note("url-C")])


def test_miss_when_no_chunk_is_from_expected_page():
    assert not is_hit("url-A", [note("url-B"), note("url-C")])


def test_none_is_never_a_hit():
    assert not is_hit(None, [note("url-A"), note("url-B")])


def test_refused_only_when_best_is_above_cutoff():
    assert is_refused([note("url-A", 1.5)], max_distance=1.1)
    assert not is_refused([note("url-A", 1.1)], max_distance=1.1)  # equal is not refused, same as answer()


def test_evaluate_scores_on_and_off_topic_separately():
    fake = {  # question -> chunks the fake retriever returns, best first
        "on hit": [note("url-A", 0.6, "the answer"), note("url-B", 0.7)],  # right page and right chunk
        "on miss": [note("url-B", 0.6), note("url-C", 0.7)],
        "on hit but cut": [note("url-A", 1.3)],
        "off refused": [note("url-A", 1.8)],
        "off passed": [note("url-A", 0.9)],
    }
    cases = [
        {"question": "on hit", "source": "url-A", "expected": "answer"},
        {"question": "on miss", "source": "url-A", "expected": "answer"},
        {"question": "on hit but cut", "source": "url-A", "expected": "answer"},  # right page, wrong chunk
        {"question": "off refused", "source": None},
        {"question": "off passed", "source": None},
    ]
    report = evaluate(cases, retrieve_fn=lambda q, k: fake[q], max_distance=1.1)
    assert (report["hits"], report["on_topic"]) == (2, 3)
    assert report["chunk_hits"] == 1
    assert report["wrongly_refused"] == 1
    assert (report["refused"], report["off_topic"]) == (1, 2)


def test_rate_with_no_cases_is_zero():
    assert rate(0, 0) == 0.0


def test_chunk_hit_needs_the_whole_phrase_in_one_chunk():
    notes = [{"text": "lets you run code without", "source": "url-A", "distance": 0.5},
             {"text": "provisioning or managing servers", "source": "url-A", "distance": 0.6}]
    assert not is_chunk_hit("run code without provisioning", notes)  # split across two chunks
    assert is_chunk_hit("managing servers", notes)


def test_cases_file_is_valid():
    cases = load_cases()
    assert len(cases) > 0
    for case in cases:
        if case["source"] is None:
            assert set(case) == {"question", "source"}
        else:
            assert set(case) == {"question", "source", "expected"}
            assert len(case["expected"].split()) < 50  # shorter than the chunk overlap, so never split


def test_every_expected_source_is_ingested():
    from ingest import URLS
    for case in load_cases():
        if case["source"] is not None:
            assert case["source"] in URLS, case["question"]
