"""Static documents only. Host behind the owner's authenticated Cloud portal."""
import http.server
from pathlib import Path
from urllib.parse import urlsplit
import os, sys

root = Path(sys.argv[1]).absolute()
class Preview(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        for k,v in {'Cache-Control':'private, no-store','X-Robots-Tag':'noindex, nofollow, noarchive',
            'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer',
            'Permissions-Policy':'camera=(), microphone=(), geolocation=()'}.items():
            self.send_header(k,v)
        super().end_headers()

    def send_head(self):
        name=urlsplit(self.path).path
        if name=='/':name='/index.html'
        parts=name[1:].split('/')
        if (not name.startswith('/') or any(not x or x.startswith('.') or not all(
           c.isascii() and (c.isalnum() or c in '-_.') for c in x) for x in parts)
           or Path(name).suffix not in {'.js','.html','.css','.txt','.zip','.png','.svg','.ico','.webmanifest','.woff2'}):
            return self.send_error(404)
        path=root.resolve()
        for entry in parts:
            path=path/entry
            if path.is_symlink():return self.send_error(404)
        if not path.is_file():return self.send_error(404)
        stream=path.open('rb')
        self.send_response(200)
        self.send_header('Content-Type',self.guess_type(str(path)))
        self.send_header('Content-Length',str(os.fstat(stream.fileno()).st_size))
        if path.suffix=='.zip':self.send_header('Content-Disposition','attachment; filename="'+path.name+'"')
        self.end_headers()
        return stream

    def log_message(self,*args):
        pass

if __name__=='__main__':
    http.server.ThreadingHTTPServer(('0.0.0.0',3000),Preview).serve_forever()
