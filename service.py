"""Small synthetic site-handover service used to exercise release checks."""
import json
import os
from urllib.parse import urlsplit, parse_qs
from http.server import BaseHTTPRequestHandler, HTTPServer

def invoice_ready(sites):
    return bool(sites) and all(site == "signed" for site in sites)

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        request = urlsplit(self.path)
        sites = parse_qs(request.query, keep_blank_values=True).get("site", [])
        paths = {"/health": {"ready": os.getenv("STAGING_CONFIG") == "valid"},
                 "/handover": {"invoice_ready": invoice_ready(sites)}}
        body = paths.get(request.path, {"error": "unknown path"})
        status = 404 if request.path not in paths else 503 if body.get("ready") is False else 200
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(dict(body, release=os.environ["RELEASE"])).encode())

if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
