"""Screenshot each tab of dashboard/index.html so the weekly brief can carry the dashboard
visuals inline. The dashboard fetches output/*.json, which browsers block under file://, so the
repo root is served over a throwaway localhost http server for the duration of the capture."""
import base64
import functools
import http.server
import socketserver
import threading
from pathlib import Path

from config import OUTPUT, ROOT

PAGES = ['coverage', 'balance', 'pipecreate', 'scoring', 'sentiment']
PAGE_TITLES = {'coverage': 'Coverage', 'balance': 'Pipe Balance', 'pipecreate': 'Pipe Create',
               'scoring': 'Deal Scoring', 'sentiment': 'Call Sentiment'}


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _serve(directory):
    handler = functools.partial(_QuietHandler, directory=str(directory))
    httpd = socketserver.TCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def capture_dashboard(out_dir=None, pages=PAGES, root=None):
    """Write one PNG per dashboard tab into out_dir (default output/reports/weekly/assets).
    Returns {page: Path}; an empty dict if the browser or dashboard data is unavailable, so a
    missing screenshot degrades the brief instead of failing the weekly run."""
    root = Path(root) if root else Path(ROOT)
    out = Path(out_dir) if out_dir else Path(OUTPUT) / 'reports' / 'weekly' / 'assets'
    out.mkdir(parents=True, exist_ok=True)
    httpd, port = _serve(root)
    shots = {}
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={'width': 1440, 'height': 1000}, device_scale_factor=2)
            page.goto(f'http://127.0.0.1:{port}/dashboard/index.html', wait_until='networkidle')
            for name in pages:
                page.click(f'#pageNav button[data-page="{name}"]')
                page.wait_for_timeout(600)
                path = out / f'dashboard-{name}.png'
                page.screenshot(path=str(path), full_page=True)
                shots[name] = path
            browser.close()
    except Exception as e:
        print(f'Dashboard capture skipped ({e})')
    finally:
        httpd.shutdown()
        httpd.server_close()
    return shots


def data_uri(png_path):
    return 'data:image/png;base64,' + base64.b64encode(Path(png_path).read_bytes()).decode()


if __name__ == '__main__':
    for name, path in capture_dashboard().items():
        print(f'{name}: {path}')
