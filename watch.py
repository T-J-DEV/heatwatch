import json, time, sys, re, os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent

def request(url, payload=None):
    data = json.dumps(payload).encode() if payload else None
    req = Request(url, data, {'User-Agent':'HeatWatch/1.0','Content-Type':'application/json'})
    with urlopen(req, timeout=25) as response:
        return json.load(response)

def assess(data, limit, zone):
    c, h = data['current'], data['hourly']
    now = c['time']
    if abs(time.time()-now)>2700:
        raise ValueError('Stale weather')
    air, feel = c['temperature_2m'], c['apparent_temperature']
    future = [(t,max(a,b)) for t,a,b in zip(h['time'],h['temperature_2m'],h['apparent_temperature']) if t>now]
    if not future: raise ValueError('Missing forecast')
    clock = lambda t: datetime.fromtimestamp(t,ZoneInfo(zone)).strftime('%a %H:%M')
    status = f'{air}°C · feels like {feel}°C · {clock(now)}'
    if max(air,feel)>limit:
        cool = next((clock(t) for t,v in future if v<=limit),None)
        return 'hot', status + (f' · Forecast back to ≤{limit}°C around {cool}' if cool else '')
    if future[0][1]>limit and future[0][0]-now<=3600:
        return 'warning', status + f' · Above {limit}°C forecast by {clock(future[0][0])}'
    return 'cool',status

def main():
    cfg=json.loads((ROOT/'town.json').read_text())
    fields='temperature_2m,apparent_temperature'
    query=urlencode(dict(latitude=cfg['latitude'],longitude=cfg['longitude'],current=fields,hourly=fields,forecast_hours=25,timeformat='unixtime'),safe=',')
    state, detail=assess(request('https://api.open-meteo.com/v1/forecast?'+query),cfg['limit'],cfg['timezone'])
    path=ROOT/'state.json'
    old=json.loads(path.read_text()) if path.exists() else {}
    prev=old.get('state') if old.get('town')==cfg else None
    title={'hot':'🔴 Above limit','warning':'🟠 Heat approaching','cool':'🟢 Within limit'}[state]
    text=f"{title} · {cfg['name']} · {cfg['limit']}°C limit\n{detail} (Open-Meteo)"
    print(text,flush=True)
    if '--preview' in sys.argv: return
    hook=(sys.stdin.readline() if '--stdin' in sys.argv else (ROOT/'.webhook').read_text()).strip()
    if not re.fullmatch(r'https://discord[.]com/api/webhooks/[0-9]+/[A-Za-z0-9_-]+',hook): raise ValueError('Invalid webhook')
    test='--test' in sys.argv
    if test or (state!=prev and (prev or state!='cool')):
        result=request(hook+'?wait=true',{'content':('TEST · ' if test else '')+text,'allowed_mentions':{'parse':[]}})
        if not result.get('id'): raise ValueError('Delivery not confirmed')
    if not test:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(town=cfg,state=state)))
        tmp.replace(path)

if __name__=='__main__':
    while True:
        try: main()
        except Exception as e:
            print('Check failed:',type(e).__name__,getattr(e,'code',''),file=sys.stderr)
            if '--loop' not in sys.argv: sys.exit(1)
        if '--loop' not in sys.argv: break
        time.sleep(900)
