"""Authenticated workspace isolation against real Docker services; ephemeral CI tokens only."""
import concurrent.futures
import http.cookiejar
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
import uuid

API = "http://127.0.0.1:8000/api/v1"
WEB = "http://127.0.0.1:3000"
A = os.environ["PHASE7_TOKEN_A"]
B = os.environ["PHASE7_TOKEN_B"]


def request(path, token=None, method="GET", body=None, headers=None, opener=None, data=None):
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = "Bearer " + token
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    req = urllib.request.Request(path, data=data, headers=headers, method=method)
    try:
        with (opener or urllib.request.build_opener()).open(req, timeout=30) as res:
            raw = res.read()
            return res.status, json.loads(raw) if raw else None, res.headers
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read()), exc.headers


def upload(token, name, content):
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
            'Content-Type: text/plain\r\n\r\n').encode() + content + f"\r\n--{boundary}--\r\n".encode()
    return request(API + "/documents", token, "POST", data=body,
                   headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})


def wait(doc, token):
    for _ in range(120):
        code, result, _ = request(API + "/documents/" + doc, token)
        assert code == 200, code
        if result["status"] == "ready":
            return
        assert result["status"] != "failed", result["error_code"]
        time.sleep(.25)
    raise AssertionError("Document not ready")


def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(WEB)
        page.get_by_role("heading", name="Sign in to your workspace").wait_for()
        page.get_by_label("Workspace access token").fill(A)
        page.get_by_role("button", name="Sign in", exact=True).click()
        page.get_by_text("Backend ready").wait_for()
        page.get_by_text("same.txt", exact=True).wait_for()
        cookies = ctx.cookies()
        cookie = next(c for c in cookies if c["name"] == "documind_session")
        assert cookie["httpOnly"] and cookie["sameSite"] == "Strict"
        assert page.evaluate("document.cookie.includes('documind_session')") is False
        page.get_by_role("button", name="Sign out").click()
        page.get_by_role("heading", name="Sign in to your workspace").wait_for()
        assert not any(c["name"] == "documind_session" for c in ctx.cookies())
        browser.close()
    print("Protected browser login, isolated workspace and logout verified")


def main():
    assert request(API + "/documents")[0] == 401
    assert request(API + "/session", "Z"*43)[0] == 401
    assert request(API + "/health")[0] == 200
    assert request(API + "/documents", B)[1] == []
    content = b"Annual leave allowance is 24 days."
    code, one, _ = upload(A, "same.txt", content)
    assert code == 202, code
    a = one["document"]["id"]
    code, two, _ = upload(B, "same.txt", content)
    assert code == 202, code
    b = two["document"]["id"]
    assert a != b
    assert upload(A, "duplicate.txt", content)[1]["document"]["id"] == a
    wait(a, A)
    wait(b, B)
    assert [d["id"] for d in request(API + "/documents", B)[1]] == [b]
    for endpoint in ("", "/pages/1"):
        assert request(API + "/documents/" + a + endpoint, B)[0] == 404
    assert request(API + "/documents/" + a, B, "DELETE")[0] == 404
    assert request(API + "/documents/" + a, A, "DELETE", headers={"Origin":"https://evil.invalid"})[0] == 403
    body = {"question":"What is the annual leave allowance?", "document_ids":[a]}
    for path in ("/retrieval/search", "/chat", "/conversations"):
        assert request(API + path, B, "POST", body)[0] == 404
        assert request(API + path, B, "POST", {**body, "document_ids":[a,b]})[0] == 404
    for mode in ("vector", "keyword", "hybrid"):
        assert request(API + "/retrieval/search", B, "POST", {**body, "retrieval_mode":mode})[0] == 404
    code, conv, _ = request(API + "/conversations", A, "POST", body)
    assert code == 201 and conv["turns"][0]["result"]["citations"][0]["document_id"] == a
    cid = conv["id"]
    assert request(API + "/conversations", B)[1] == []
    assert request(API + "/conversations/" + cid, B)[0] == 404
    assert request(API + "/conversations/" + cid + "/turns", B, "POST",
                   {**body,"document_ids":[b]})[0] == 404
    assert request(API + "/conversations/" + cid, B, "DELETE")[0] == 404
    assert request(API + "/conversations", A, "POST", body)[0] == 409
    # Two simultaneous new uploads with only one slot left; quota serialized.
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda n: upload(B, f"file{n}.txt", f"Original text {n}".encode())[0], [1,2]))
    assert sorted(outcomes) == [202,409], outcomes
    assert upload(B, "again.txt", content)[0] == 200
    assert len(request(API + "/documents", B)[1]) == 2
    # Browser proxy: never forward a caller's Authorization header as trusted browser identity.
    assert request(WEB + "/api/documents", A)[0] == 401
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    code, _, headers = request(WEB + "/api/session", method="POST", body={"token":B},
                               headers={"Origin": WEB}, opener=opener)
    assert code == 200 and "HttpOnly" in headers["Set-Cookie"] and "samesite=strict" in headers["Set-Cookie"].lower()
    assert {d["id"] for d in request(WEB + "/api/documents", opener=opener)[1]} == {d["id"] for d in request(API + "/documents", B)[1]}
    assert request(WEB + "/api/documents/" + b, method="DELETE",
                   headers={"Origin":"https://evil.invalid"}, opener=opener)[0] == 403
    assert request(WEB + "/api/session", method="DELETE", headers={"Origin":WEB}, opener=opener)[0] == 204
    assert request(WEB + "/api/documents", opener=opener)[0] == 401
    browser()
    # Delete a source; conversation cascade stays in A, B's identical document remains.
    assert request(API + "/documents/" + a, A, "DELETE")[0] == 204
    assert request(API + "/conversations/" + cid, A)[0] == 404
    assert request(API + "/documents/" + b, B)[0] == 200
    print("Authentication, foreign IDs, mixed scopes, deduplication, quotas, CSRF and cascade verified")
    # Force general rate limit with legitimate B requests; A uses a separate bucket.
    for _ in range(250):
        code, _, headers = request(API + "/session", B)
        if code == 429:
            assert headers["Retry-After"] == "60"
            break
        assert code == 200
    else:
        raise AssertionError("Rate limit never enforced")
    assert request(API + "/session", A)[0] == 200
    subprocess.run(["docker","compose","-p","documind-security","stop","redis"], check=True)
    try:
        assert request(API + "/documents", A)[0] == 503
        assert request(API + "/health")[0] == 200
    finally:
        subprocess.run(["docker","compose","-p","documind-security","start","redis"], check=True)
    for _ in range(20):
        if request(API + "/documents", A)[0] == 200:
            break
        time.sleep(1)
    else:
        raise AssertionError("Rate limiter did not recover")
    print("Redis atomic rate limit, independent tenant buckets, fail-closed outage and recovery verified")


if __name__ == "__main__":
    main()
