"""Browser test of the whole product: compare, vendor approval, buy, fulfil, settle.

    cd frontend && npm run build && cd ..
    playwright install chromium
    pytest e2e -c backend/pytest.ini --rootdir .

Starts its own server on a temporary database. Set CHROMIUM_PATH to use an installed browser.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = os.getenv("SCREENSHOT_DIR")
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # ignore system proxies


@pytest.fixture(scope="module")
def base_url():
    assert (ROOT / "frontend" / "dist" / "index.html").exists(), "Run `npm run build` in frontend/ first"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = os.environ | {
        "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/e2e.db", "REFRESH_MINUTES": "0",
        "SEED_DEMO_DATA": "true", "APP_ENV": "development", "ANTHROPIC_API_KEY": "", "FEED_URL": "",
    }
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)],
                              cwd=ROOT / "backend", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                opener.open(url + "/api/health", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        else:
            pytest.fail("Server did not start")
        yield url
    finally:
        server.terminate()
        server.wait(timeout=10)


def shot(page, name):
    if SHOTS:
        page.wait_for_load_state("networkidle")
        page.screenshot(path=f"{SHOTS}/{name}.png", full_page=True)


def login(page, who):
    page.get_by_role("link", name="Log in", exact=True).click()
    page.get_by_label("Email").fill(f"{who}@example.com")
    page.get_by_label("Password").fill("Demo@12345")
    page.get_by_role("button", name="Log in", exact=True).click()
    expect(page.get_by_role("button", name="Log out")).to_be_visible()


def logout(page):
    page.get_by_role("button", name="Log out").click()


def test_full_journey(base_url):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page(viewport={"width": 1100, "height": 800})
        page.set_default_timeout(8000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(base_url)

        # 1. price comparison
        expect(page.locator("article.compare")).to_have_count(5)
        shot(page, "01-compare")
        page.get_by_label("Search").fill("milk under 40")
        page.get_by_role("button", name="Search").click()
        expect(page.locator("article.compare")).to_have_count(1)
        expect(page.locator("article tr.lowest")).to_contain_text("Zepto")
        page.get_by_role("button", name="Add to basket").click()
        page.get_by_role("button", name="Compare total with delivery").click()
        # With delivery fees the winner changes: Instamart 33+20 beats Zepto 32+30
        winner = page.locator("section tr.lowest")
        expect(winner).to_contain_text("Swiggy Instamart")
        expect(winner).to_contain_text("₹53")
        shot(page, "02-basket")

        # 2. new vendor registers, admin approves
        page.get_by_role("link", name="Log in", exact=True).click()
        page.get_by_role("button", name="Create a customer or vendor account").click()
        page.get_by_label("Account type").select_option("vendor")
        page.get_by_label("Name", exact=True).fill("Suma")
        page.get_by_label("Store name").fill("Suma Organics")
        page.get_by_label("Email").fill("suma@example.com")
        page.get_by_label("Password").fill("Demo@12345")
        page.get_by_role("button", name="Register").click()
        expect(page.get_by_text("must approve your store")).to_be_visible()
        logout(page)
        login(page, "admin")
        row = page.get_by_role("row").filter(has_text="Suma Organics")
        row.get_by_role("button", name="Approve").click()
        expect(row.get_by_text("approved")).to_be_visible()
        shot(page, "03-admin-vendors")
        logout(page)

        # 3. vendor adds and edits a product
        login(page, "suma")
        page.get_by_label("Product name").fill("Organic Honey 250g")
        page.get_by_label("Product category").select_option(label="Staples")
        page.get_by_label("Price").fill("180")
        page.get_by_label("Stock").fill("5")
        page.get_by_role("button", name="Add product").click()
        expect(page.get_by_text("Product added")).to_be_visible()
        page.get_by_role("button", name="Edit").click()
        page.get_by_label("Price").fill("175")
        page.get_by_role("button", name="Save changes").click()
        expect(page.get_by_role("cell", name="₹175")).to_be_visible()
        shot(page, "04-vendor-products")
        logout(page)

        # 4. customer buys from two vendors
        login(page, "customer")
        expect(page.locator("article")).to_have_count(11)
        shot(page, "05-shop")
        for name in ("Organic Honey 250g", "Onion 1kg"):
            page.locator("article").filter(has_text=name).get_by_role("button", name="Add to cart").click()
        page.get_by_role("link", name="Cart (2)").click()
        expect(page.get_by_text("split into 2 vendor shipments")).to_be_visible()
        page.get_by_label("Delivery address").fill("12 MCC B Block, Davangere")
        page.get_by_label("Mobile number").fill("9876543210")
        shot(page, "06-checkout")
        page.get_by_role("button", name="Place order").click()
        expect(page.get_by_role("heading", name="Order #1")).to_contain_text("₹210")
        shot(page, "07-order-history")
        page.reload()  # deep link served by the backend
        expect(page.get_by_role("heading", name="Order #1")).to_be_visible()
        logout(page)

        # 5. vendor fulfils its part
        login(page, "suma")
        for status in ("accepted", "packed", "shipped", "delivered"):
            page.get_by_role("button", name=f"Mark {status}").click()
            expect(page.get_by_text(f"Order marked {status}")).to_be_visible()
        shot(page, "08-vendor-orders")
        logout(page)

        # 6. admin settles the payout
        login(page, "admin")
        page.get_by_role("button", name="Orders & settlements").click()
        page.get_by_role("button", name="Settle", exact=True).click()
        expect(page.get_by_text("Payout settled")).to_be_visible()
        expect(page.get_by_text("settled", exact=True)).to_be_visible()
        shot(page, "09-admin-settlements")

        # 7. phone-sized screen has no sideways page scroll
        page.set_viewport_size({"width": 375, "height": 740})
        page.get_by_role("link", name="Compare", exact=True).click()
        expect(page.locator("article.compare").first).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        shot(page, "10-mobile")

        assert errors == []
        browser.close()
