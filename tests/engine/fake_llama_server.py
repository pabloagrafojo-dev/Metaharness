"""Servidor falso con la API mínima de llama-server, para probar el ciclo de vida del motor."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

arguments = sys.argv[1:]
port = int(arguments[arguments.index("--port") + 1])
alias = arguments[arguments.index("--alias") + 1]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"data": [{"id": alias}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        """/completion con tiempos como los de llama-server; con --spec-type, también el borrador."""
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        timings = {"prompt_n": 900, "prompt_per_second": 1800.0, "predicted_n": 384, "predicted_per_second": 90.0}
        if "--spec-type" in arguments:
            timings.update(predicted_per_second=126.0, draft_n=300, draft_n_accepted=240)
        body = json.dumps({"content": "x", "timings": timings}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


HTTPServer(("127.0.0.1", port), Handler).serve_forever()
