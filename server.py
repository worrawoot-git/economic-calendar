#!/usr/bin/env python3
"""รัน: python server.py แล้วเปิด http://localhost:8000 (ไม่ต้องลงไลบรารีเพิ่ม)"""
import json, sqlite3, time, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlencode, urlparse, parse_qs
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
DB = HERE / 'calendar.db'
COUNTRIES = 'US,EU,GB,JP,CN,TH,DE,FR,IN,KR,AU,CA'
URL = 'https://economic-calendar.tradingview.com/events'  # endpoint ไม่เป็นทางการ
lock = threading.Lock()
last = {'time': 0, 'error': ''}

def month_start(offset):
    now = datetime.now(timezone.utc)
    n = now.year * 12 + now.month - 1 + offset
    return datetime(n // 12, n % 12 + 1, 1, tzinfo=timezone.utc)

def iso(d):
    return d.strftime('%Y-%m-%dT%H:%M:%S.000Z')

def fetch(offset):
    q = urlencode({'from': iso(month_start(offset)), 'to': iso(month_start(offset + 1)), 'countries': COUNTRIES})
    req = Request(f'{URL}?{q}', headers={'Origin': 'https://www.tradingview.com', 'User-Agent': 'Mozilla/5.0'})
    try:
        with urlopen(req, timeout=30) as r:
            return json.load(r)['result'], ''
    except Exception as e:
        return [], str(e)

def load(force):
    with lock, sqlite3.connect(DB) as db:
        db.execute('CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, date TEXT, data TEXT)')
        if time.time() - last['time'] > (30 if force else 300):
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(fetch, range(-6, 7)))
            for rows, _ in results:
                db.executemany('INSERT OR REPLACE INTO events VALUES(?,?,?)',
                               [(str(e['id']), e['date'], json.dumps(e)) for e in rows])
            errors = [err for _, err in results if err]
            last['error'] = f'ดึงไม่สำเร็จ {len(errors)}/13 เดือน: {errors[0]}' if errors else ''
            last['time'] = time.time()
        rows = db.execute('SELECT data FROM events WHERE date>=? AND date<? ORDER BY date',
                          (iso(month_start(-6)), iso(month_start(7)))).fetchall()
    return {'events': [json.loads(r[0]) for r in rows], 'fetched': int(last['time']), 'error': last['error']}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == '/api/calendar':
            body, kind = json.dumps(load('force' in parse_qs(u.query))).encode(), 'application/json'
        elif u.path in ('/', '/economic-calendar.html'):
            body, kind = (HERE / 'economic-calendar.html').read_bytes(), 'text/html; charset=utf-8'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

if __name__ == '__main__':
    print('เปิด http://localhost:8000  (หยุดด้วย Ctrl+C)')
    ThreadingHTTPServer(('127.0.0.1', 8000), Handler).serve_forever()
