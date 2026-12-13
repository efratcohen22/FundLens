"""Screenshots of the running app. Nothing is mocked: start the API and the site first.

python scripts/capture_screenshots.py [--out DIR] [--channel msedge|chrome|chromium]
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = os.getenv("FUNDLENS_WEB_URL", "http://localhost:5173")
PAGES = {
    "01_executive_dashboard": "/",
    "02_donor_intelligence": "/donors",
    "03_campaign_analytics": "/campaigns",
    "04_campaign_detail": "/campaigns/389",
    "06_data_quality": "/data-quality",
    "07_metric_glossary": "/glossary#campaign_success_rate",
    "08_methodology": "/methodology",
}


def settle(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    page.locator("text=/^Loading /").first.wait_for(state="detached")
    page.evaluate("document.fonts.ready")
    page.evaluate("window.scrollTo(0, 0)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "screenshots" / "web")
    parser.add_argument("--channel", default="msedge" if os.name == "nt" else "chromium")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel, args=["--lang=en-US"])
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: problems.append(m.text) if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: problems.append(str(e)))
        for name, path in PAGES.items():
            page.goto(BASE + path)
            settle(page)
            page.screenshot(path=args.out / f"{name}.png", full_page=True)

        # Tall enough for the whole answer, so the fixed question box does not cover it.
        page.set_viewport_size({"width": 1440, "height": 1640})
        page.goto(BASE + "/assistant")
        settle(page)
        box = page.get_by_label("Your question")
        box.fill("Do match-funded campaigns succeed more often than standard ones?")
        box.press("Enter")
        page.get_by_role("article").first.wait_for()
        page.get_by_text("SQL and data").first.click()
        page.screenshot(path=args.out / "05_assistant.png")

        phone = browser.new_page(viewport={"width": 390, "height": 844})
        phone.goto(BASE + "/")
        settle(phone)
        width = phone.evaluate("document.documentElement.scrollWidth")
        if width > 390:
            problems.append(f"phone layout is {width}px wide")
        phone.screenshot(path=args.out / "09_phone.png", full_page=True)
        browser.close()
    print("\n".join(problems) or "no console errors")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(main())
