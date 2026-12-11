"""Demonstrate the three extraction techniques against a local practice store.

    python -m app.pipeline.demo              (requests + BeautifulSoup)
    python -m app.pipeline.demo --browser    (also Playwright; needs `playwright install chromium`)

Nothing here contacts Blinkit or Zepto.
"""
import functools
import os
import sys
import threading
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from .polite import PoliteClient, allowed_by_robots
from .sources import FIXTURES, BrowserSource, JsonFeedSource, parse_html


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def practice_store():
    handler = functools.partial(QuietHandler, directory=str(FIXTURES / "practice_store"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def main():
    import httpx

    with practice_store() as base:
        # trust_env=False: never send localhost through a system proxy
        client = PoliteClient(min_interval=0.2, client=httpx.Client(trust_env=False))
        print("robots.txt allows /static.html:", allowed_by_robots(f"{base}/static.html", client))
        print("robots.txt allows /private/:   ", allowed_by_robots(f"{base}/private/x", client))
        print("\n1) HTML parsing with BeautifulSoup")
        for item in parse_html(client.get(f"{base}/static.html").text):
            print(f"   {item.title:<28} Rs.{item.price}  available={item.available}")
        print("\n2) JSON API response")
        for item in JsonFeedSource("zepto", f"{base}/api/products.json", client=client).fetch():
            print(f"   {item.title:<28} Rs.{item.price}  available={item.available}")
        if "--browser" in sys.argv:
            print("\n3) Playwright: capture the JSON a JavaScript page loads")
            os.environ.setdefault("NO_PROXY", "127.0.0.1,localhost")
            source = BrowserSource("zepto", f"{base}/dynamic.html", "/api/products.json",
                                   executable_path=os.getenv("CHROMIUM_PATH"))
            for item in source.fetch():
                print(f"   {item.title:<28} Rs.{item.price}  available={item.available}")


if __name__ == "__main__":
    main()
