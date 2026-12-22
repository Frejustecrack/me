"""Tests du module de détection (section 3.1 + critères de réussite 2 et 4)."""

from __future__ import annotations

import time

import pytest

from src.post_detector import (
    DetectionLoop,
    NewPost,
    PostDetector,
    extract_created_time,
    extract_message,
    extract_permalink,
    extract_post_id,
    normalize_post_id,
)


# --------------------------------------------------------------------------- #
# Extraction / normalisation
# --------------------------------------------------------------------------- #
def test_normalize_post_id():
    assert normalize_post_id("123_456") == "123_456"
    assert normalize_post_id(42) == "42"
    assert normalize_post_id(None) == ""
    assert normalize_post_id("  abc  ") == "abc"


def test_extract_post_id_formats():
    assert extract_post_id({"id": "1_2"}) == "1_2"
    # Webhooks : story_fbid porte l'id complet, 'id' est celui de la page
    assert extract_post_id({"story_fbid": "1_9", "id": "1"}) == "1_9"
    assert extract_post_id({"object_id": "555"}) == "555"
    assert extract_post_id({}) == ""


def test_extract_permalink_prefers_api_value(sample_post):
    assert extract_permalink(sample_post) == sample_post["permalink_url"]


def test_extract_permalink_reconstruction():
    # Pas de permalink_url → reconstruction à partir de l'id
    assert extract_permalink({"id": "111_222"}) == "https://www.facebook.com/111/posts/222"
    assert (
        extract_permalink({"id": "333"}, page_id="999")
        == "https://www.facebook.com/999/posts/333"
    )


def test_extract_message_and_created_time(sample_post):
    assert extract_message(sample_post) == sample_post["message"]
    assert extract_created_time(sample_post) == sample_post["created_time"]
    assert extract_message({}) is None
    assert extract_created_time({}) is None


def test_extract_message_truncates_long_text():
    long = {"message": "x" * 1000}
    msg = extract_message(long, limit=100)
    assert len(msg) == 100
    assert msg.endswith("…")


# --------------------------------------------------------------------------- #
# Détection : nouveau post, doublons, persistance
# --------------------------------------------------------------------------- #
def test_detects_new_post(tmp_db, sample_post):
    detector = PostDetector(tmp_db, page_id="100093998385846")
    new = detector.detect([sample_post])

    assert len(new) == 1
    post = new[0]
    assert post.post_id == sample_post["id"]
    assert post.permalink == sample_post["permalink_url"]
    assert post.message == sample_post["message"]
    assert post.created_time == sample_post["created_time"]
    assert post.detected_at  # horodatage de détection


def test_no_duplicates_on_second_call(tmp_db, sample_post):
    """Critère de réussite 4 : pas de notifications répétées."""
    detector = PostDetector(tmp_db)
    first = detector.detect([sample_post])
    second = detector.detect([sample_post])

    assert len(first) == 1
    assert second == []  # déjà traité


def test_duplicate_within_same_batch(tmp_db, sample_posts):
    """L'API peut renvoyer deux fois le même post dans un lot."""
    detector = PostDetector(tmp_db)
    new = detector.detect(sample_posts)  # contient un doublon
    ids = [p.post_id for p in new]
    assert len(ids) == len(set(ids)) == 2


def test_persistence_in_database(tmp_db, sample_post):
    detector = PostDetector(tmp_db)
    detector.detect([sample_post])

    assert tmp_db.has_post(sample_post["id"])
    assert tmp_db.count_posts() == 1
    record = tmp_db.get_post(sample_post["id"])
    assert record.permalink == sample_post["permalink_url"]


def test_post_without_id_is_ignored(tmp_db):
    detector = PostDetector(tmp_db)
    new = detector.detect([{"message": "sans identifiant"}])
    assert new == []
    assert tmp_db.count_posts() == 0


def test_non_dict_items_are_ignored(tmp_db):
    detector = PostDetector(tmp_db)
    new = detector.detect(["pas un dict", 42, None])  # type: ignore[list-item]
    assert new == []


def test_detector_resyncs_from_database(tmp_db, sample_post):
    """Reprise après interruption : un nouveau détecteur voit l'historique."""
    PostDetector(tmp_db).detect([sample_post])

    fresh = PostDetector(tmp_db)  # nouvel objet, même base
    assert fresh.detect([sample_post]) == []
    assert fresh.stats()["known_ids"] == 1


def test_resync_method(tmp_db, sample_post):
    detector = PostDetector(tmp_db)
    detector.detect([sample_post])
    detector._processed = None  # simule une perte du cache mémoire
    assert detector.resync() == 1


def test_is_duplicate_without_id_is_true(tmp_db):
    detector = PostDetector(tmp_db)
    assert detector.is_duplicate("") is True


def test_mark_processed(tmp_db):
    detector = PostDetector(tmp_db)
    detector.mark_processed("1_2")
    assert detector.is_duplicate("1_2") is True


# --------------------------------------------------------------------------- #
# NewPost
# --------------------------------------------------------------------------- #
def test_new_post_to_dict_and_link(tmp_db, sample_post):
    detector = PostDetector(tmp_db)
    post = detector.detect([sample_post])[0]
    d = post.to_dict()
    assert d["post_id"] == sample_post["id"]
    assert d["permalink"] == sample_post["permalink_url"]
    assert post.link == post.permalink


# --------------------------------------------------------------------------- #
# Boucle de détection (fréquence configurable — section 6)
# --------------------------------------------------------------------------- #
def test_detection_loop_calls_callback(tmp_db, sample_post):
    detector = PostDetector(tmp_db)
    received = []

    loop = DetectionLoop(
        detector=detector,
        fetch_page=lambda: [sample_post],
        on_new_posts=received.append,
        interval_seconds=1,
        max_iterations=1,
        sleep_fn=lambda _s: None,
    )
    loop.run()

    assert loop.iterations == 1
    assert len(received) == 1
    assert received[0][0].post_id == sample_post["id"]


def test_detection_loop_no_duplicate_notifications(tmp_db, sample_post):
    detector = PostDetector(tmp_db)
    received = []

    loop = DetectionLoop(
        detector=detector,
        fetch_page=lambda: [sample_post],
        on_new_posts=received.append,
        interval_seconds=1,
        max_iterations=3,
        sleep_fn=lambda _s: None,
    )
    loop.run()

    assert loop.iterations == 3
    assert len(received) == 1  # une seule notification malgré 3 cycles


def test_detection_loop_survives_fetch_error(tmp_db, sample_post):
    detector = PostDetector(tmp_db)
    calls = {"n": 0}

    def flaky_fetch():
        calls["n"] += 1
        if calls["n"] == 1:
            raise ConnectionError("API down")
        return [sample_post]

    loop = DetectionLoop(
        detector=detector,
        fetch_page=flaky_fetch,
        interval_seconds=1,
        max_iterations=2,
        sleep_fn=lambda _s: None,
    )
    loop.run()  # ne doit pas lever

    assert calls["n"] == 2
    assert loop.last_error is None  # récupéré après l'échec


def test_detection_loop_latency_measured(tmp_db):
    detector = PostDetector(tmp_db)
    ticks = iter([0.0, 0.25])  # 250 ms entre début et fin

    loop = DetectionLoop(
        detector=detector,
        fetch_page=lambda: [],
        interval_seconds=1,
        max_iterations=1,
        sleep_fn=lambda _s: None,
        clock_fn=lambda: next(ticks),
    )
    loop.run_once()
    assert loop.last_latency_ms == pytest.approx(250.0)


def test_loop_interval_is_configurable(tmp_db):
    """Fréquence : 15, 30, 60 s (section 6) — le loop respecte la valeur."""
    detector = PostDetector(tmp_db)
    for interval in (15, 30, 60):
        sleeps = []
        loop = DetectionLoop(
            detector=detector,
            fetch_page=lambda: [],
            interval_seconds=interval,
            max_iterations=2,
            sleep_fn=sleeps.append,
        )
        loop.run()
        assert sleeps == [interval]
