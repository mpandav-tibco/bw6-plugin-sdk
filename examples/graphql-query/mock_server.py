#!/usr/bin/env python3
"""Tiny mock GraphQL HTTP endpoint for the BW GraphQL Query activity demo.

Run:  python3 examples/graphql-query/mock_server.py [port]
Then configure the activity endpoint as http://localhost:<port>/graphql
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") or "{}"
        try:
            request = json.loads(raw)
        except json.JSONDecodeError:
            request = {}

        query = request.get("query", "")
        variables = request.get("variables") or {}
        if "orders" in query:
            data = {
                "orders": [
                    {"id": "ORD-1001", "customer": "Ada Lovelace", "total": 324.71},
                    {"id": "ORD-1002", "customer": "Grace Hopper", "total": 199.50},
                ],
                "variables": variables,
            }
        else:
            data = {"echo": query, "variables": variables}

        body = json.dumps({"data": data}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # quiet
        sys.stderr.write("[mock-graphql] " + (fmt % args) + "\n")


if __name__ == "__main__":
    print(f"Mock GraphQL endpoint on http://localhost:{PORT}/graphql")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
