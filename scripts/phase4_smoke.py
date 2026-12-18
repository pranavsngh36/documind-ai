"""Verify durable conversations and the actual browser workspace on the Compose stack."""
from pathlib import Path
import subprocess
import time
import uuid

from playwright.sync_api import expect, sync_playwright

from phase2_smoke import API, request, wait_state
from phase3_smoke import ingest, post, verify_citations

WEB = "http://127.0.0.1:3000"
CONV = WEB + "/api/conversations"


def api_checks():
    a = ingest("phase4-api-a.txt", "Training starts Monday.\fTravel reimbursement is 82 credits.".encode())
    b = ingest("phase4-api-b.txt", "The library opens at sunrise.".encode())
    body = {"question": "What is the travel reimbursement?", "document_ids": [a]}
    code, history = post(CONV, body)
    assert code == 201, (code, history)
    cid = history["id"]
    verify_citations(history["turns"][0]["result"], {a})
    code, history = post(f"{CONV}/{cid}/turns", {"question": "Secret submarine launch code?", "document_ids": [b]})
    assert code == 200 and history["turns"][1]["result"]["abstained"]
    assert [t["ordinal"] for t in history["turns"]] == [1, 2]
    assert post(f"{CONV}/{uuid.uuid4()}/turns", body)[0] == 404
    assert post(f"{CONV}/{cid}/turns", {**body, "document_ids": []})[0] == 422
    assert request(f"{CONV}/{cid}")[1] == history
    assert any(c["id"] == cid for c in request(CONV)[1])
    # Backend process restart verifies storage is not an in-memory history.
    subprocess.run(["docker", "compose", "restart", "backend"], check=True)
    for _ in range(30):
        try:
            if request(f"{CONV}/{cid}")[1] == history:
                break
        except Exception:
            pass
        time.sleep(1)
    else:
        raise AssertionError("Conversation did not survive backend restart")
    # Explicit delete preserves documents; document delete removes every dependent chat.
    code, other = post(CONV, body)
    assert code == 201
    assert request(f"{CONV}/{other['id']}", "DELETE")[0] == 204
    assert request(f"{API}/{a}")[0] == 200
    assert request(f"{API}/{b}", "DELETE")[0] == 204
    assert request(f"{CONV}/{cid}")[0] == 404
    assert request(f"{API}/{a}", "DELETE")[0] == 204
    print("API verified ordered multi-turn history, restart persistence, abstention, scope validation, conversation deletion and source-deletion cleanup")


def browser_checks():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(WEB)
        expect(page.get_by_role("heading", name="New conversation")).to_be_visible()
        page.locator("#files").set_input_files({
            "name": "phase4-browser.txt", "mimeType": "text/plain",
            "buffer": "📘 Intro.\fResearch allowance is 69 credits.".encode(),
        })
        expect(page.get_by_text("phase4-browser.txt", exact=True)).to_be_visible(timeout=15000)
        docs = request(API)[1]
        doc = next(d for d in docs if d["name"] == "phase4-browser.txt")
        wait_state(doc["id"], "ready")
        checkbox = page.get_by_role("checkbox", name="Select phase4-browser.txt")
        expect(checkbox).to_be_enabled(timeout=20000)
        page.get_by_role("textbox", name="Search documents").fill("not present")
        expect(page.get_by_text("No matching documents.")).to_be_visible()
        page.get_by_role("textbox", name="Search documents").fill("")
        checkbox.check()
        page.get_by_role("textbox", name="Question").fill("What is the research allowance?")
        page.get_by_role("button", name="Ask question").click()
        expect(page.get_by_role("button", name="View source 1")).to_be_visible(timeout=30000)
        page.get_by_role("button", name="View source 1").click()
        expect(page.locator("mark")).to_have_text("Research allowance is 69 credits.")
        expect(page.get_by_text("Physical page 2 · extracted text")).to_be_visible()
        page.get_by_role("combobox", name="Retrieval mode").select_option("hybrid")
        page.get_by_role("combobox", name="Reranker").select_option("lexical")
        page.get_by_role("textbox", name="Question").fill("What is the secret launch code?")
        page.get_by_role("button", name="Ask question").click()
        expect(page.get_by_text("Insufficient evidence", exact=True)).to_be_visible(timeout=30000)
        page.reload()
        page.get_by_role("button", name="Open conversation What is the research allowance?", exact=True).click(timeout=15000)
        expect(page.get_by_text("Insufficient evidence", exact=True)).to_be_visible()
        assert page.locator(".turn").count() == 2
        expect(page.get_by_role("combobox", name="Retrieval mode")).to_have_value("hybrid")
        expect(page.get_by_role("combobox", name="Reranker")).to_have_value("lexical")
        page.get_by_role("button", name="View source 1").click()
        expect(page.locator("mark")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        Path("phase4-artifacts").mkdir(exist_ok=True)
        page.screenshot(path="phase4-artifacts/desktop.png", full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator("mark")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path="phase4-artifacts/mobile.png", full_page=True)
        page.get_by_role("button", name="Close", exact=True).click()
        page.get_by_role("button", name="Library", exact=True).click()
        expect(checkbox).to_be_visible()
        page.get_by_role("button", name="Delete phase4-browser.txt", exact=True).click()
        expect(page.get_by_text("Document and related conversations deleted.")).to_be_visible(timeout=15000)
        assert not errors, errors
        browser.close()
    print("Chromium verified upload, indexing, search filter, document selection, two saved turns, reload, exact citation highlight, mobile layout, and deletion")


if __name__ == "__main__":
    api_checks()
    browser_checks()
