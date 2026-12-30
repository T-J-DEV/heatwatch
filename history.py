"""Hourly charts for the most recent 24 hours of BOM observations."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def charts(records, zone):
    bins = {}
    for row in records:
        stamp = datetime.strptime(row['aifstime_utc'], '%Y%m%d%H%M%S').replace(tzinfo=timezone.utc)
        bins.setdefault(int(stamp.timestamp()) // 3600, row)
    if not bins:
        return 'No history available'
    end = max(bins)
    hours = range(end - 23, end + 1)
    clock = lambda hour: datetime.fromtimestamp(hour*3600, ZoneInfo(zone)).strftime('%d %b %H:%M')
    lines = [f"BOM {records[0]['name']} · {clock(end-23)} to {clock(end)} (hourly buckets)",
             'Latest sample each hour · independent scales · · = missing']
    for key, label, unit in [('air_temp','Air','°C'), ('apparent_t','Feels','°C'),
                             ('rel_hum','Humidity','%'), ('wind_spd_kmh','Wind',' km/h'),
                             ('press_msl','MSL',' hPa')]:
        series = [bins.get(h,{}).get(key) for h in hours]
        values = [v for v in series if isinstance(v,(int,float))]
        if not values:
            continue
        lo, hi = min(values), max(values)
        graph = ''.join('▁▂▃▄▅▆▇█'[round(7*(v-lo)/(hi-lo or 1))] if isinstance(v,(int,float)) else '·' for v in series)
        lines.append(f'{label:9} {graph}  {lo}–{hi}{unit}')
    return '\n'.join(lines)
