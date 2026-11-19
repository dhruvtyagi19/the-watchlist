"""Check the browser UI against an isolated local server, without cloud services.

Install requirements-browser.txt, then run `python -m scripts.check_browser`.
Uses installed Google Chrome; WATCHLIST_CHROME_PATH can select another binary.
"""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx
from playwright.sync_api import expect, sync_playwright


PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAC_CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


@contextmanager
def local_server():
    with tempfile.TemporaryDirectory(prefix="watchlist-browser-") as directory:
        data_dir = Path(directory)
        environment = {
            **os.environ,
            "WATCHLIST_DB_PATH": str(data_dir / "watchlist.sqlite3"),
            "WATCHLIST_DATA_DIR": str(data_dir),
            "WATCHLIST_EMBEDDINGS": "none",
            "OPENAI_API_KEY": "",
            "OPENROUTER_API_KEY": "",
            "WATCHLIST_LLM_PROVIDER": "openai",
            "PINECONE_API_KEY": "",
            "PINECONE_INDEX_HOST": "",
            "PINECONE_INDEX": "",
            "NEO4J_URI": "",
            "NEO4J_USERNAME": "",
            "NEO4J_PASSWORD": "",
            "LANGSMITH_API_KEY": "",
            "LANGSMITH_TRACING": "false",
            "LANGCHAIN_API_KEY": "",
            "LANGCHAIN_TRACING": "false",
            "LANGCHAIN_TRACING_V2": "false",
        }
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        base_url = f"http://127.0.0.1:{port}"
        log_path = data_dir / "server.log"
        with log_path.open("w") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                cwd=PROJECT_ROOT, env=environment, stdout=log, stderr=subprocess.STDOUT,
            )
            try:
                with httpx.Client(base_url=base_url, timeout=0.5, trust_env=False) as client:
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        if process.poll() is not None:
                            raise RuntimeError("The isolated app server exited before becoming ready.")
                        try:
                            if client.get("/api/health").is_success:
                                break
                        except httpx.TransportError:
                            pass
                        time.sleep(0.1)
                    else:
                        raise RuntimeError("The isolated app server did not become ready within 10 seconds.")
                yield base_url
            except Exception:
                log.flush()
                print(log_path.read_text()[-4000:], file=sys.stderr)
                raise
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


def result_ids(page):
    return page.locator("#results [data-save-id]").evaluate_all("nodes => nodes.map(node => node.dataset.saveId)")


def wait_for_results(page):
    expect(page.locator("#results")).to_have_attribute("aria-busy", "false")
    expect(page.locator("#app-error")).to_be_hidden()


def check_images(page):
    page.locator("img").evaluate_all("""async images => {
        images.forEach(image => image.loading = 'eager');
        await Promise.all(images.map(image => image.decode()));
    }""")


def check_width(page):
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "The page overflows horizontally."


def search(page, query):
    page.locator("#query").fill(query)
    with page.expect_response(lambda response: "/api/search?" in response.url):
        page.locator("#search-form").get_by_role("button").click()
    wait_for_results(page)


def run_checks(base_url, screenshot_dir):
    with httpx.Client(base_url=base_url, timeout=5, trust_env=False) as client:
        status = client.get("/api/status").raise_for_status().json()
        catalog = client.get("/api/catalog").raise_for_status().json()["results"]
        series_collection = next(section for section in client.get("/api/home").json()["sections"] if section["id"] == "series")
        assert all(not status[name]["configured"] for name in ("llm", "embeddings", "pinecone", "neo4j", "langsmith"))
        errors = []
        with sync_playwright() as playwright:
            executable = os.getenv("WATCHLIST_CHROME_PATH") or (str(MAC_CHROME) if MAC_CHROME.exists() else None)
            launch = {"executable_path": executable} if executable else {"channel": "chrome"}
            with playwright.chromium.launch(headless=True, **launch) as browser:
                context = browser.new_context(viewport={"width": 1440, "height": 1000})
                context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base_url + "/") else route.abort())
                page = context.new_page()
                page.set_default_timeout(8000)
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(base_url)
                expect(page.locator("#hero")).to_be_visible()
                expect(page.locator(".rail-section")).not_to_have_count(0)
                check_images(page)
                check_width(page)
                page.screenshot(path=str(screenshot_dir / "desktop-home.png"), full_page=True)
                print("PASS home, original artwork, and desktop layout")

                rail = page.locator(".rail-section").filter(has=page.get_by_role("heading", name=series_collection["title"], exact=True))
                rail.get_by_role("button", name="Explore all").click()
                wait_for_results(page)
                expect(page.locator("#view-heading")).to_have_text(series_collection["title"])
                assert set(result_ids(page)) == {title["id"] for title in series_collection["results"]}, "Explore all lost the selected collection."
                assert all(title["type"] == "Series" for title in catalog if title["id"] in result_ids(page))
                print("PASS collection Explore all keeps the Series collection")

                page.goto(base_url)
                expect(page.locator("#hero-details")).to_be_visible()
                page.locator("#hero-details").click()
                expect(page.locator("#detail-title")).to_have_text("The Last Signal")
                save = page.locator('#title-dialog [data-save-id="last-signal"]')
                save.click()
                expect(save).to_have_attribute("aria-pressed", "true")
                page.locator('[data-close="title-dialog"]').click()
                client.put("/api/watchlist/harbor-of-echoes", json={"saved": True}).raise_for_status()
                page.reload()
                expect(page.locator("#watchlist-count")).to_have_text("2")
                page.locator('[data-view="watchlist"]').click()
                wait_for_results(page)
                saved_ids = {"last-signal", "harbor-of-echoes"}
                assert set(result_ids(page)) == saved_ids, "Saved titles did not survive reload."
                page.locator('#genre-filter').select_option("Mystery")
                wait_for_results(page)
                page.locator('[data-type="Movie"]').click()
                wait_for_results(page)
                page.locator("#sort-filter").select_option("year")
                wait_for_results(page)
                expect(page.locator('[data-view="watchlist"]')).to_have_attribute("aria-current", "page")
                assert result_ids(page) == ["last-signal"], "My list filters included an unsaved title or ignored type."
                page.locator('[data-type="Series"]').click()
                wait_for_results(page)
                assert result_ids(page) == ["harbor-of-echoes"], "My list filtering left the saved collection."
                print("PASS details, saved persistence, and My list genre/type/sort filters")

                page.goto(base_url)
                expect(page.locator("#hero")).to_be_visible()
                search(page, "space")
                displayed = set(result_ids(page))
                assert "last-signal" in displayed
                page.locator("#query").fill("romance")
                engines = ["manual"] + [name for name in ("langchain", "langgraph") if status[name]["installed"]]
                for engine in engines:
                    if engine != "manual":
                        page.locator("#search-details").evaluate("details => details.open = true")
                        page.locator("#pipeline-engine").select_option(engine)
                    with page.expect_response(lambda response: response.url.endswith("/api/ask") and response.request.method == "POST") as response_info:
                        page.locator("#explain-button").click()
                    response = response_info.value
                    assert response.ok, f"The {engine} guide request failed."
                    assert response.request.post_data_json["query"] == "space", "The guide used an unsubmitted query."
                    guide = response.json()
                    assert guide["engine"] == engine and guide["generated_by"] == "catalog"
                    assert guide["citations"] and {citation["id"] for citation in guide["citations"]}.issubset(displayed)
                    expect(page.locator("#guide-answer")).not_to_be_empty()
                    expect(page.locator("#explain-button")).to_be_enabled()
                    print(f"PASS {engine} grounded guide and submitted-query snapshot")
                check_images(page)
                page.screenshot(path=str(screenshot_dir / "desktop-guide.png"), full_page=True)

                page.locator("#profile-button").click()
                page.locator("#display-name").fill("Browser learner")
                page.locator('#genre-preferences input[value="Mystery"]').check()
                page.locator("#preferred-type").select_option("Series")
                page.locator("#hide-unavailable").check()
                page.locator("#save-profile").click()
                expect(page.locator("#profile-dialog")).not_to_be_visible()
                expect(page.locator("#profile-name")).to_have_text("Browser learner")
                profile = client.get("/api/profile").raise_for_status().json()
                assert profile["favorite_genres"] == ["Mystery"] and profile["preferred_type"] == "Series" and profile["hide_unavailable"]
                page.reload()
                expect(page.locator("#profile-name")).to_have_text("Browser learner")
                print("PASS profile preferences and persistence")

                mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
                mobile.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base_url + "/") else route.abort())
                phone = mobile.new_page()
                phone.set_default_timeout(8000)
                phone.on("pageerror", lambda error: errors.append(str(error)))
                phone.goto(base_url)
                expect(phone.locator("#hero")).to_be_visible()
                check_images(phone)
                check_width(phone)
                phone.screenshot(path=str(screenshot_dir / "mobile-home.png"), full_page=True)
                search(phone, "space")
                check_width(phone)
                phone.locator("#results .poster-open").first.click()
                expect(phone.locator("#detail-title")).to_be_visible()
                check_width(phone)
                assert phone.locator("#title-dialog").evaluate("dialog => dialog.scrollWidth <= dialog.clientWidth + 1"), "The mobile details dialog overflows."
                print("PASS mobile 390px home, search, and details without overflow")
                assert not errors, "Browser JavaScript errors: " + "; ".join(errors)
                mobile.close()
                context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshots", type=Path, default=PROJECT_ROOT / ".data/browser-check", help="Screenshot output directory")
    arguments = parser.parse_args()
    arguments.screenshots.mkdir(parents=True, exist_ok=True)
    with local_server() as base_url:
        print(f"Checking isolated Watchlist server at {base_url}")
        run_checks(base_url, arguments.screenshots)
    print(f"Browser checks passed. Screenshots: {arguments.screenshots}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
