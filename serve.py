from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from api.dashboard import handler


class LocalServer(SimpleHTTPRequestHandler):
    respond = handler.respond

    def do_GET(self):
        if urlsplit(self.path).path == "/api/dashboard":
            handler.do_GET(self)
        elif self.command == "POST":
            self.send_error(404)
        else:
            super().do_GET()

    do_POST = do_GET


if __name__ == "__main__":
    serve_files = partial(LocalServer, directory="public")
    print("Open http://127.0.0.1:8080")
    ThreadingHTTPServer(("127.0.0.1", 8080), serve_files).serve_forever()
