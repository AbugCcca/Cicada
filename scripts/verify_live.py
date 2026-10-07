"""Exercise the actual running demo API. Run the independent worker alongside API.

Creates isolated demo users; checks course PDF, citations, editing, dialogue,
clarification, limits, persistence, reports and inaccessible foreign resources.
No external APIs or secrets are required. Raises AssertionError on regression.
"""
import json
import os
from pathlib import Path
import time
import urllib.error
import urllib.request


BASE = os.environ.get("CICADA_TEST_API", "http://127.0.0.1:8000/api")


def upload(path, token, filename, content):
    boundary = "CicadaVerificationBoundary"
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/pdf\r\n\r\n'.encode()
            + content + f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(BASE + path, body, {
        "Authorization": f"Bearer {token}",
        "Content-Type": f"multipart/form-data; boundary={boundary}",
    }, method="POST")
    with urllib.request.urlopen(req, timeout=float(os.environ.get("CICADA_TEST_TIMEOUT", "120"))) as response:
        return json.loads(response.read())


def wait_document(docid, token):
    for _ in range(40):
        detail = request(f"/documents/{docid}", token)
        if detail["document"]["status"] not in ("queued", "processing", "parsing", "running"):
            return detail
        time.sleep(0.5)
    raise AssertionError("Independent document worker did not finish within 20 seconds.")


def request(path, token=None, data=None, method=None, expect=200, binary=False):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, body, headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("CICADA_TEST_TIMEOUT", "120"))) as response:
            status, payload = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, payload = error.code, error.read()
    assert status == expect, (path, status, payload[:500])
    return payload if binary else json.loads(payload) if payload else None


def main():
    health = request("/health")
    assert health["mode"] == "demo", "Live verification expects explicit demo mode."
    alice = request("/auth/demo", data={}, method="POST")["token"]
    bob = request("/auth/demo", data={}, method="POST")["token"]
    assert request("/courses", alice) == [], "New local accounts must start empty."
    request("/examples/market-research", alice, {}, "POST")
    course = request("/courses", alice)[0]
    cid = course["id"]
    docs = request(f"/courses/{cid}/documents", alice)
    docid = docs[0]["id"]
    detail = request(f"/documents/{docid}", alice)
    assert detail["document"]["page_count"] == 4
    assert request(f"/documents/{docid}/file", alice, binary=True).startswith(b"%PDF")
    sources = request(f"/courses/{cid}/sources", alice)
    source_map = {s["id"]: s for s in sources}
    assert all(1 <= s["page"] <= 4 for s in sources)
    for card in detail["cards"]:
        assert card["source_ids"] and all(s in source_map for s in card["source_ids"])
    sampling = next(c for c in detail["cards"] if "sampl" in (c["title"] + c["en"]).lower())
    assert any(source_map[s]["page"] == 2 for s in sampling["source_ids"])
    for path in (f"/courses/{cid}", f"/courses/{cid}/sources", f"/documents/{docid}", f"/documents/{docid}/file"):
        request(path, bob, expect=404)
    request(f"/documents/{docid}/file", expect=401)
    answer = request(f"/courses/{cid}/ask", alice, {"question": "Why does correlation not establish causation?"}, "POST")
    assert any(source_map[s]["page"] == 3 for s in answer["source_ids"])
    assert "caus" in answer["en"].lower()
    unsupported = request(f"/courses/{cid}/ask", alice, {"question": "How cold is Mars?"}, "POST")
    assert not unsupported["source_ids"]
    uploaded = upload(f"/courses/{cid}/documents", alice, "uploaded-verification.pdf", (Path(__file__).resolve().parents[1] / "examples/market-research.pdf").read_bytes())
    extracted = wait_document(uploaded["id"], alice)
    assert not extracted["document"]["is_demo"]
    assert len(extracted["pages"]) == 4
    if not health["ai_configured"]:
        assert not extracted["cards"], "User upload must not receive fixed demo knowledge cards."
        assert extracted["document"]["ai_status"] != "ready"
    request(f"/documents/{uploaded['id']}", alice, method="DELETE")
    request(f"/documents/{uploaded['id']}/file", alice, expect=404)
    broken = upload(f"/courses/{cid}/documents", alice, "broken.pdf", b"%PDF-1.7\ninvalid test fixture\n")
    failed = wait_document(broken["id"], alice)
    assert failed["document"]["status"] == "failed" and failed["document"]["error"]
    request(f"/documents/{broken['id']}/retry", bob, {}, "POST", expect=404)
    queued = request(f"/documents/{broken['id']}/retry", alice, {}, "POST")
    assert queued["status"] == "queued"
    retried = wait_document(broken["id"], alice)
    assert retried["document"]["status"] == "failed" and not retried["cards"]
    request(f"/documents/{broken['id']}", alice, method="DELETE")
    phrases = request(f"/courses/{cid}/phrases/generate", alice, {
        "scene": "progress", "level": "B1", "region": "US", "topic": "sampling",
        "project_context": "I have drafted a campus cafe survey.",
        "formality": "neutral", "relationship": "familiar",
    }, "POST")
    assert phrases and all(p["course_id"] == cid for p in phrases)
    phrase = phrases[0]
    edited = "I have drafted the survey, and I will check for sampling bias next."
    request(f"/phrases/{phrase['id']}", alice, {"en": edited, "favorite": True}, "PATCH")
    saved = next(p for p in request(f"/courses/{cid}/phrases", alice) if p["id"] == phrase["id"])
    assert saved["en"] == edited and saved["favorite"]
    request(f"/phrases/{phrase['id']}", bob, {"en": "foreign write"}, "PATCH", expect=404)
    roles = [
        {"id": "maya", "name": "Maya", "responsibility": "Data analysis", "style": "Ask for evidence", "voice_id": "", "accent": "US", "known_info": "Campus cafe survey"},
        {"id": "leo", "name": "Leo", "responsibility": "Presentation", "style": "Summarize decisions", "voice_id": "", "accent": "UK", "known_info": "Campus cafe survey"},
    ]
    meeting = request("/meetings", alice, {
        "course_id": cid, "goal": "Evaluate campus cafe demand",
        "responsibility": "Survey design", "progress": "Drafted five questions",
        "task": "Discuss sampling bias and confirm the next step",
        "region": "US", "level": "B1", "roles": roles,
        "max_turns": 8, "max_minutes": 15,
    }, "POST")
    mid = meeting["id"]
    meeting = request(f"/meetings/{mid}/turns", alice, {"text": "I have drafted five survey questions. We may have sampling bias.", "action": "respond"}, "POST")
    role = meeting["turns"][-1]["role_id"]
    count, stage = meeting["turn_count"], meeting["stage"]
    meeting = request(f"/meetings/{mid}/turns", alice, {"text": "Could you rephrase that?", "action": "rephrase"}, "POST")
    assert meeting["turns"][-1]["role_id"] == role
    assert meeting["turn_count"] == count and meeting["stage"] == stage
    meeting = request(f"/meetings/{mid}/turns", alice, {"text": "I will compare our convenience sample with the student population.", "action": "respond"}, "POST")
    assert meeting["turns"][-1]["role_id"] != role
    request(f"/meetings/{mid}/pause", alice, {}, "POST")
    assert request(f"/meetings/{mid}", alice)["status"] == "paused"
    request(f"/meetings/{mid}/resume", alice, {}, "POST")
    ended = request(f"/meetings/{mid}/end", alice, {}, "POST")
    assert ended["status"] == "ended" and ended["feedback"]
    assert request(f"/meetings/{mid}", alice)["status"] == "ended"
    report = ended["feedback"]
    rid = report["id"]
    assert any(r["id"] == rid for r in request("/reports", alice))
    markdown = request(f"/reports/{rid}/markdown", alice, binary=True).decode()
    assert markdown.strip().startswith("#")
    request(f"/meetings/{mid}", bob, expect=404)
    request(f"/reports/{rid}", bob, expect=404)
    print(json.dumps({"result": "passed", "checks": ["authenticated PDF", "page citations", "retrieval and insufficient evidence", "independent worker PDF parsing", "no fixture for user upload", "failed task retry", "document cleanup", "two-user isolation", "phrase generation/edit/favorite", "alternating roles", "clarification preserves state", "pause/resume", "saved feedback", "Markdown export"], "meeting_id": mid}, ensure_ascii=False))


if __name__ == "__main__":
    main()
