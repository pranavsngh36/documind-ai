"""Exercise every fixed demo recording and inspect browser layouts."""

import argparse
import contextlib
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright


def check(directory: Path, artifacts: Path) -> None:
    payload = json.loads((directory / "data.json").read_text())
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(directory))
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/"
    artifacts.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors, external = [], []
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.on(
                "request",
                lambda request: (
                    external.append(request.url)
                    if not request.url.startswith(url)
                    else None
                ),
            )
            page.goto(url)
            page.locator("#interactive").wait_for(state="visible")
            assert page.locator("#question option").count() == 20
            assert page.locator("#metric-rows tr").count() == 15
            assert (
                page.locator("#hero-mrr").inner_text()
                == f"{payload['metrics'][payload['configs'][1]]['mrr_at_5']:.4f}"
            )
            for question in payload["questions"]:
                page.select_option("#question", question["id"])
                for i, config in enumerate(payload["configs"]):
                    page.locator("label").filter(
                        has=page.locator(f'input[value="{i}"]')
                    ).click()
                    row = payload["results"][question["id"]][config]
                    assert page.locator("#answer").text_content() == row["answer"]
                    assert page.locator("#citations button").count() == len(
                        row["citations"]
                    )
                    assert page.locator("#evidence button").count() == len(
                        row["retrieved"]
                    )
                    for j, cite in enumerate(row["citations"]):
                        page.locator("#citations button").nth(j).click()
                        assert page.locator("mark").text_content() == cite["quote"]
                        assert (
                            page.locator("#page-number").inner_text()
                            == f"Page {cite['page']}"
                        )
                    for j, passage in enumerate(row["retrieved"]):
                        page.locator("#evidence button").nth(j).click()
                        assert page.locator("mark").text_content() == passage["text"]
                    assert page.locator("#abstention").is_visible() == row["abstained"]
            assert not errors, errors
            assert not external, external
            page.select_option("#question", payload["questions"][0]["id"])
            page.locator("label").filter(has=page.locator('input[value="1"]')).click()
            page.screenshot(path=str(artifacts / "demo-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            page.screenshot(path=str(artifacts / "demo-mobile.png"), full_page=True)
            assert page.get_by_role("heading", name="Inspect an answer").is_visible()
            assert not errors
            browser.close()
        print(
            "Verified all 40 replay answers, all citations/retrieved spans, "
            "no external requests/page errors, desktop/mobile layout."
        )
    finally:
        server.shutdown()
        with contextlib.suppress(Exception):
            server.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("artifacts", type=Path)
    args = parser.parse_args()
    check(args.directory, args.artifacts)
