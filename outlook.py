"""HeatWatch outlook: model forecasts only, independent of station alerts."""

import json
from datetime import datetime
from itertools import groupby
from math import ceil
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


_FIELDS = 'temperature_2m,apparent_temperature,uv_index'


def _forecast(cfg):
    params = {key: cfg[key] for key in ('latitude', 'longitude', 'timezone')}
    params.update(timeformat='unixtime', forecast_days=7, current=_FIELDS,
                  hourly=_FIELDS, daily='temperature_2m_min,temperature_2m_max,uv_index_max,sunrise,sunset')
    url = 'https://api.open-meteo.com/v1/forecast?' + urlencode(params)
    with urlopen(Request(url, headers={'User-Agent': 'HeatWatch/1.0'}), timeout=15) as response:
        return json.load(response)


def _value(number):
    return '—' if number is None else f'{number:g}'


def _cooldown(current, future, limit, now):
    def within(air, feels):
        return air is not None and feels is not None and max(air, feels) <= limit

    if (within(current['temperature_2m'], current['apparent_temperature']) and future
            and future[0][0].timestamp() - now <= 3600 and within(*future[0][1:3])):
        return 'already within limit in the current forecast'
    for (start, air, feels, _), (end, air2, feels2, _) in zip(future, future[1:]):
        if end.timestamp() - start.timestamp() != 3600:
            continue
        if within(air, feels) and within(air2, feels2):
            hours, minutes = divmod(ceil((start.timestamp() - now) / 60), 60)
            return f'in {hours}h {minutes:02d}m ({start:%a %H:%M}; two consecutive hourly forecasts)'
    return 'no two consecutive hours within limit found in forecast'


def _protection(samples):
    if not samples or any(uv is None for _, uv in samples):
        return 'unavailable'
    high = [i for i, (_, uv) in enumerate(samples) if uv >= 3]
    if not high:
        return 'all hourly UV below 3'
    # Round outwards to the surrounding samples, including any brief dips.
    start = samples[max(0, high[0] - 1)][0]
    end = samples[min(len(samples) - 1, high[-1] + 1)][0]
    return f'{start:%H:%M}–{end:%H:%M}'


def report(cfg):
    """Return a seven-day outlook in the configured local time zone and °C."""
    zone = ZoneInfo(cfg['timezone'])
    limit = float(cfg['limit'])
    data = _forecast(cfg)
    current, hourly, daily = data['current'], data['hourly'], data['daily']
    now = datetime.now(zone).timestamp()

    def local(stamp):
        return datetime.fromtimestamp(stamp, zone)

    def clock(stamp):
        return local(stamp).strftime('%H:%M') if stamp is not None else '—'

    future, uv_by_day = [], {}
    for stamp, air, feels, uv in zip(hourly['time'], hourly['temperature_2m'],
                                    hourly['apparent_temperature'], hourly['uv_index']):
        when = local(stamp)
        uv_by_day.setdefault(when.date(), []).append((when, uv))
        if stamp > now:
            future.append((when, air, feels, uv))

    lines = [
        f'Open-Meteo forecast only · {zone} · {local(current["time"]):%a %d %b %H:%M}',
        f'Air {_value(current["temperature_2m"])}°C · feels {_value(current["apparent_temperature"])}°C · UV {_value(current["uv_index"])}',
        f'Cooldown (air and feels ≤ {limit:g}°C): {_cooldown(current, future, limit, now)}',
        '', 'Hourly · air/feels (°C)',
    ]
    for date, rows in groupby(future[:24], key=lambda row: row[0].date()):
        readings = [f'{t:%H:%M} {_value(a)}/{_value(f)}' for t, a, f, _ in rows]
        for i in range(0, len(readings), 3):
            lines.append(f'{date:%a} ' + '  '.join(readings[i:i + 3]))

    lines.extend(['', '7-day forecast · low/high (°C) · estimated sun protection times (UV ≥ 3)'])
    for i, stamp in enumerate(daily['time']):
        day = local(stamp)
        low, high = (_value(daily[key][i]) for key in ('temperature_2m_min', 'temperature_2m_max'))
        peak = _value(daily['uv_index_max'][i])
        window = _protection(uv_by_day.get(day.date()))
        lines.append(f'{day:%a %d %b}  {low}/{high} · UV max {peak} · protect {window}')
        lines.append(f'  Sunrise {clock(daily["sunrise"][i])} · Sunset {clock(daily["sunset"][i])}')
    return '\n'.join(lines)
