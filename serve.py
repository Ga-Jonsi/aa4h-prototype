import http.server, socketserver, functools, os
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")
Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=DIR)
with socketserver.TCPServer(("", 8766), Handler) as httpd:
    httpd.serve_forever()
