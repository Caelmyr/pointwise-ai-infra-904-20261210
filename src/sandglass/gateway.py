import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from .service import ACTIONS
from .shelf import Refusal, raw_json


class Gateway(BaseHTTPRequestHandler):
    def respond(self, status, value):
        data = raw_json(value)
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == '/healthz':
            self.respond(200, {'ready': True, 'service': 'sandglass'})
        elif route == '/routes':
            self.respond(200, sorted('/api/' + name for name in ACTIONS))
        else:
            self.respond(404, {'error': 'path'})

    def do_POST(self):
        route = urlsplit(self.path).path
        action = route.removeprefix('/api/')
        if not route.startswith('/api/') or action not in ACTIONS:
            self.respond(404, {'error': 'path'})
            return
        try:
            length = int(self.headers.get('Content-Length', 0))
            if not 0 < length <= 1_500_000:
                raise Refusal('body', 'send a JSON request up to 1.5 MB')
            values = json.loads(self.rfile.read(length))
            result = self.server.counter.command(action, values)
        except Refusal as exc:
            status = 404 if exc.code == 'missing' else 409 if exc.code in {'mounted', 'issued', 'conflict'} else 422
            self.respond(status, {'error': exc.code, 'message': str(exc)})
        except (ValueError, UnicodeError):
            self.respond(400, {'error': 'json'})
        else:
            self.respond(200, result)


def listener(counter, host, port):
    node = ThreadingHTTPServer((host, port), Gateway)
    node.counter = counter
    return node
