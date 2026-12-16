import json, time
from pathlib import Path
import server

out = Path('data.json')
old = json.loads(out.read_text(encoding='utf-8')) if out.exists() else {'events': []}
events = {str(e['id']): e for e in old['events']}
results = [server.fetch(o) for o in range(-6, 7)]
for rows, _ in results:
    events.update({str(e['id']): e for e in rows})
errors = [err for _, err in results if err]
if not any(rows for rows, _ in results):
    raise SystemExit('ดึงข้อมูลไม่ได้: ' + (errors[0] if errors else 'ไม่มีรายการ'))
start, end = server.iso(server.month_start(-6)), server.iso(server.month_start(7))
keep = sorted((e for e in events.values() if start <= e['date'] < end), key=lambda e: e['date'])
error = f'ดึงไม่สำเร็จ {len(errors)}/13 เดือน' if errors else ''
out.write_text(json.dumps({'events': keep, 'fetched': int(time.time()), 'error': error}), encoding='utf-8')
print(len(keep), 'รายการ', error)
