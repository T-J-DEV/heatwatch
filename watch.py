import json, time, sys, re, math
from concurrent.futures import ThreadPoolExecutor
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

MODELS = {'Best match':'', 'ECMWF':'&models=ecmwf_ifs025', 'GFS':'&models=gfs_global'}
READING = ROOT/'reading.json'

def local_reading(cfg):
    if READING.exists():
        record=json.loads(READING.read_text())
        if record['town']==cfg and 0 <= time.time()-record['time'] < 1800:
            return record['value']

def compare(rows, cfg, local):
    limit=cfg['limit']
    now=max(row['current']['time'] for row in rows.values())
    clock=lambda t: datetime.fromtimestamp(t,ZoneInfo(cfg['timezone'])).strftime('%a %H:%M')
    lines=[]
    hot=local is not None and local>limit
    if local is not None: lines.append(f'Local report: {local:g}°C (manual)')
    forecasts=[]
    for label,row in rows.items():
        c,h=row['current'],row['hourly']
        air,feel=c['temperature_2m'],c['apparent_temperature']
        lines.append(f"{label} · {clock(c['time'])}: {air}°C, feels {feel}°C")
        hot |= max(air,feel)>limit
        forecasts.append({t:max(a,b) for t,a,b in zip(h['time'],h['temperature_2m'],h['apparent_temperature']) if t>now and a is not None and b is not None})
    common=sorted(set.intersection(*(set(f) for f in forecasts)))
    if len(rows)<len(MODELS): lines.append('Partial data — no all-clear')
    warning=any(v>limit for f in forecasts for t,v in f.items() if t<=now+3600)
    state='hot' if hot else 'warning' if warning else 'cool'
    if state=='cool' and (len(rows)<len(MODELS) or not common or common[0]>now+3600): state='unknown'
    if warning and not hot: lines.append('Above limit forecast within an hour')
    if hot and len(rows)==len(MODELS):
        for t in common:
            if t+3600 in common and all(max(f[t],f[t+3600])<=limit for f in forecasts):
                lines.append(f'Models forecast two readings within limit from {clock(t)}')
                break
    return state,'\n'.join(lines)

def station_details(row, records, station):
    def field(key, unit=''):
        value=row.get(key)
        return '—' if value in (None,'-','') else f'{value}{unit}'
    f=field
    lines=[
        f"Humidity {f('rel_hum','%')} · Dew point {f('dewpt','°C')} · Delta T {f('delta_t','°C')}",
        f"Wind {f('wind_dir')} {f('wind_spd_kmh',' km/h')} ({f('wind_spd_kt',' kt')}) · Gust {f('gust_kmh',' km/h')} ({f('gust_kt',' kt')})",
        f"Rain since 9 am {f('rain_trace',' mm')} · Visibility {f('vis_km',' km')}",
        f"Cloud {f('cloud')} ({f('cloud_oktas','/8')}) · Base {f('cloud_base_m',' m')} · Type {f('cloud_type')}",
        f"Pressure {f('press',' hPa')} · MSL {f('press_msl',' hPa')} · QNH {f('press_qnh',' hPa')} · Trend {f('press_tend')}",
        f"Weather {f('weather')} · Sea {f('sea_state')} · Swell {f('swell_dir_worded')} {f('swell_height',' m')} {f('swell_period',' s')}",
    ]
    day=str(row.get('local_date_time_full',''))[:8]
    today=[r for r in records if day and str(r.get('local_date_time_full','')).startswith(day) and isinstance(r.get('air_temp'),(int,float))]
    if today:
        def extreme(fn):
            r=fn(today,key=lambda x:x['air_temp'])
            stamp=str(r['local_date_time_full'])
            return f"{r['air_temp']}°C at {stamp[8:10]}:{stamp[10:12]}"
        lines.append(f'Today’s sampled air temperatures · Low {extreme(min)} · High {extreme(max)}')
    lines.append(f"WMO {row['wmo']} · — = not reported")
    lines.append(f"<https://www.bom.gov.au/products/{station.split('.')[0]}/{station}.shtml>")
    return lines

def bom(cfg,local):
    station=cfg['bom_station']
    if not re.fullmatch(r'ID[A-Z]\d{5}\.\d{5}',station):
        raise ValueError('Invalid BOM station')
    url=f"https://reg.bom.gov.au/fwo/{station.split('.')[0]}/{station}.json"
    hot=local is not None and local>cfg['limit']
    lines=[] if local is None else [f'Manual report: {local:g}°C']
    complete=False
    try:
        payload=request(url)
        if '--raw' in sys.argv:
            print(json.dumps(payload,indent=2))
            raise SystemExit(0)
        records=payload['observations']['data']
        if '--history' in sys.argv:
            from history import charts
            print(charts(records,cfg['timezone']))
            raise SystemExit(0)
        row=records[0]
        stamp=datetime.strptime(row['aifstime_utc']+'+0000','%Y%m%d%H%M%S%z')
        if not -120<=time.time()-stamp.timestamp()<=2700 or str(row['wmo'])!=station[-5:]:
            raise ValueError('Stale or mismatched observation')
        clock=stamp.astimezone(ZoneInfo(cfg['timezone'])).strftime('%d %b %H:%M %Z')
        lines.append(f"Bureau of Meteorology · {row['name']} · {clock}")
        values=[]
        for key,label in [('air_temp','Air'),('apparent_t','Feels like')]:
            v=row.get(key)
            if isinstance(v,(float,int)) and -100<v<100:
                values.append(v)
                lines.append(f'{label}: {v}°C')
        hot |= any(v>cfg['limit'] for v in values)
        complete=len(values)==2
        lines.extend(station_details(row,records,station))
        if '--full' in sys.argv:
            from history import charts
            lines.append(charts(records,cfg['timezone']))
    except (OSError,ValueError,KeyError,IndexError,TypeError):
        lines.append(f'BOM {station}: fresh observation unavailable')
    if not complete: lines.append('Incomplete data — no all-clear')
    return ('hot' if hot else 'cool' if complete else 'unknown'),'\n'.join(lines)

def sections(cfg, selected):
    import importlib
    def render(name):
        try:
            return importlib.import_module(name).report(cfg)
        except Exception as error:
            return f'{name}: unavailable ({type(error).__name__})'
    with ThreadPoolExecutor(max_workers=3) as pool:
        print('\n\n'.join(pool.map(render, selected)))


def main():
    cfg=json.loads((ROOT/'town.json').read_text())
    import radar
    if '--radar' in sys.argv:
        return radar.snapshot(cfg)
    modules={'--forecast':'outlook','--coast':'coast','--hazards':'hazards'}
    for flag, name in modules.items():
        if flag in sys.argv:
            return sections(cfg,[name])
    if '--history' in sys.argv and not cfg.get('bom_station'):
        raise SystemExit('Configure bom_station in town.json for history')
    if '--reading' in sys.argv:
        value=sys.argv[2]
        if not value:
            READING.unlink(missing_ok=True)
        else:
            temp=float(value)
            if not -90<=temp<=65: raise ValueError('Temperature out of range')
            tmp=READING.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(value=temp,time=time.time(),town=cfg)))
            tmp.replace(READING)
        sys.argv.append('--preview')
    if cfg.get('bom_station'):
        state,detail=bom(cfg,local_reading(cfg))
    else:
        fields='temperature_2m,apparent_temperature'
        query=urlencode(dict(latitude=cfg['latitude'],longitude=cfg['longitude'],current=fields,hourly=fields,forecast_hours=25,timeformat='unixtime'),safe=',')
        def fetch(label):
            try:
                row=request('https://api.open-meteo.com/v1/forecast?'+query+MODELS[label])
                c=row['current']
                if abs(time.time()-c['time'])<=2700 and all(math.isfinite(c[k]) for k in fields.split(',')) and row['hourly']['time']:
                    return row
            except (OSError,ValueError,KeyError,TypeError): pass
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows={k:v for k,v in zip(MODELS,pool.map(fetch,MODELS)) if v}
        if not rows: raise ValueError('No current estimates')
        state,detail=compare(rows,cfg,local_reading(cfg))
        detail='Open-Meteo estimates\n'+detail
    if '--history' in sys.argv: raise SystemExit('Station history unavailable')
    if '--raw' in sys.argv: raise SystemExit('BOM feed unavailable or not configured')
    path=ROOT/'state.json'
    old=json.loads(path.read_text()) if path.exists() else {}
    prev=old.get('state') if old.get('town')==cfg else None
    title={'unknown':'⚪ Incomplete weather data','hot':'🔴 Above limit','warning':'🟠 Heat approaching','cool':'🟢 Within limit'}[state]
    text=f"{title} · {cfg['name']} · {cfg['limit']}°C limit\n{detail}"
    text+='\n'+radar.link(cfg)
    print(text,flush=True)
    if '--full' in sys.argv:
        return sections(cfg, list(modules.values()))
    if '--preview' in sys.argv: return
    hook=(sys.stdin.readline() if '--stdin' in sys.argv else (ROOT/'.webhook').read_text()).strip()
    if not re.fullmatch(r'https://discord[.]com/api/webhooks/[0-9]+/[A-Za-z0-9_-]+',hook): raise ValueError('Invalid webhook')
    test='--test' in sys.argv
    previous_alert=old.get('hazard','') if old.get('town')==cfg else ''
    hazard=previous_alert
    if cfg.get('hazard_alerts') and not test:
        try:
            import hazards
            update=hazards.alert(cfg)
            if isinstance(update,str):
                hazard=update.strip()
        except Exception as error:
            print('Hazard check failed:',type(error).__name__,file=sys.stderr)
    changed=bool(hazard and hazard!=previous_alert)
    if changed:
        text=hazard+'\n'+text
    if test or changed or (state!=prev and (prev or state!='cool')):
        result=request(hook+'?wait=true',{'content':('TEST · ' if test else '')+text[:1850],'allowed_mentions':{'parse':[]}})
        if not result.get('id'): raise ValueError('Delivery not confirmed')
    if not test:
        tmp=path.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(town=cfg,state=state,hazard=hazard)))
        tmp.replace(path)

if __name__=='__main__':
    while True:
        try: main()
        except Exception as e:
            print('Check failed:',type(e).__name__,getattr(e,'code',''),file=sys.stderr)
            if '--loop' not in sys.argv: sys.exit(1)
        if '--loop' not in sys.argv: break
        time.sleep(900)