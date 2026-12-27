import http.server,threading,pytest
def test_proxy(monkeypatch):
    seen=[]
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(s): seen.append(s.path); s.send_response(200); s.end_headers()
        def log_message(*a): pass
    srv=http.server.HTTPServer(('127.0.0.1',0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
    monkeypatch.setenv('http_proxy',f'http://127.0.0.1:{srv.server_port}'); monkeypatch.setenv('no_proxy','')
    import requests
    try: requests.get('http://ejemplo.invalid/x',timeout=5)
    except BaseException as e: print(repr(e)[:200])
    srv.shutdown(); print('VISTO',seen)
