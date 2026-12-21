# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright"]
# ///
"""Visual and layout verification for jgibes.org across desktop and Pixel 7 mobile."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright


def check_overflow(page, label):
    metrics = page.evaluate("""() => ({
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        title: document.title,
    })""")
    overflow = metrics["scrollWidth"] > metrics["clientWidth"]
    print(f"[{label}] title={metrics['title']!r} width={metrics['clientWidth']} scrollWidth={metrics['scrollWidth']} overflow={overflow}")
    return overflow


def verify_root(browser, url, out_dir):
    errors = []
    for label, width, height in (("desktop", 1440, 900), ("mobile", 412, 915)):
        page = browser.new_page(viewport={"width": width, "height": height}, color_scheme="dark")
        page.on("pageerror", lambda e, l=label: errors.append(f"{l} pageerror: {e}"))
        page.on("console", lambda m, l=label: errors.append(f"{l} console.error: {m.text}") if m.type == "error" else None)
        page.goto(url, wait_until="networkidle")
        page.wait_for_timeout(400)
        if check_overflow(page, label):
            errors.append(f"{label} horizontal overflow detected")
        page.screenshot(path=str(out_dir / f"root-{label}-top.png"), full_page=False)
        page.screenshot(path=str(out_dir / f"root-{label}-full.png"), full_page=True)
        page.close()
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8787")
    parser.add_argument("--out", default=".verify-screenshots")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = None
        for channel in ("msedge", "chrome", None):
            try:
                browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()
                break
            except Exception:
                continue
        if browser is None:
            raise RuntimeError("Could not launch Edge, Chrome, or Playwright Chromium")
        errors = verify_root(browser, args.url, out_dir)
        browser.close()

    if errors:
        for err in errors:
            print("ERROR:", err)
        raise SystemExit(1)
    print("ALL PLAYWRIGHT CHECKS PASSED (0 console/page errors, 0 overflow)")


if __name__ == "__main__":
    main()
