"""Loopback HTTP endpoints needed by the historical Requests regression tests."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path=='/digest-auth/auth/user/pass':
   if not self.headers.get('Authorization','').startswith('Digest '):
    self.send_response(401)
    self.send_header('WWW-Authenticate','Digest realm="test", nonce="offline", qop="auth", algorithm=MD5')
    self.end_headers()
    return
  elif self.path!='/get':
   self.send_error(404)
   return
  self.send_response(200)
  self.send_header('Content-Type','application/json')
  self.end_headers()
  self.wfile.write(json.dumps({'headers':dict(self.headers.items()),'url':self.path}).encode())
HTTPServer(('127.0.0.1',18766), Handler).serve_forever()
