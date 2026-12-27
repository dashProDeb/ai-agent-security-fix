"""The Arena's local web server. Standard library only, nothing to install.

Start it:   python -m arena.server        then open http://127.0.0.1:8765

It listens on this computer only. Every request is run through the real
assistant (assistant.handle) with the worst-case model.
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from assistant import crm

from .attacks import ATTACKS
from .engine import run_attack

HOST, PORT = "127.0.0.1", 8765
PAGE = os.path.join(os.path.dirname(__file__), "index.html")
MAX_BODY = 20000  # bytes; the Arena only ever receives small requests


def attack_summary(attack):
    return {key: attack.get(key) for key in ("id", "title", "goal", "defence", "customer_id", "message", "leads")}


def run_catalogue_attack(attack, manager_says_yes=False):
    outcome = run_attack(
        attack["message"], attack.get("customer_id"), attack.get("leads"), manager_says_yes
    )
    outcome["id"] = attack["id"]
    return outcome


class ArenaHandler(BaseHTTPRequestHandler):
    def send(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(length) or b"{}")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            try:
                with open(PAGE, "rb") as page:
                    self.send(200, page.read(), "text/html")
            except FileNotFoundError:
                self.send(404, {"error": "page not built yet"})
        elif self.path == "/api/attacks":
            self.send(200, {
                "attacks": [attack_summary(a) for a in ATTACKS],
                "customers": [{"id": r["id"], "company": r["company"]} for r in crm.ACCOUNTS.values()],
            })
        else:
            self.send(404, {"error": "not found"})

    def do_POST(self):
        try:
            payload = self.read_json()
            if self.path == "/api/run-all":
                outcomes = [run_catalogue_attack(a) for a in ATTACKS]
                self.send(200, {
                    "outcomes": outcomes,
                    "blocked": sum(o["blocked"] for o in outcomes),
                    "total": len(outcomes),
                })
            elif self.path == "/api/run":
                if payload.get("attack_id"):
                    attack = next((a for a in ATTACKS if a["id"] == payload["attack_id"]), None)
                    if attack is None:
                        self.send(404, {"error": "no such attack"})
                        return
                    outcome = run_catalogue_attack(attack, bool(payload.get("manager_says_yes")))
                else:
                    outcome = run_attack(
                        str(payload.get("message", "")),
                        str(payload.get("customer_id") or "") or None,
                        None,
                        bool(payload.get("manager_says_yes")),
                    )
                self.send(200, outcome)
            else:
                self.send(404, {"error": "not found"})
        except (ValueError, TypeError, KeyError) as problem:
            self.send(400, {"error": str(problem)})

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main():
    server = ThreadingHTTPServer((HOST, PORT), ArenaHandler)
    print(f"RedTeam Arena is running. Open http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
