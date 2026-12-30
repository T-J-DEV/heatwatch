"""Port Stephens marine outlook. Standard library only, Python 3.9+."""

import json
from datetime import datetime
from http.client import HTTPException
from math import isfinite
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo


_API = 'https://marine-api.open-meteo.com/v1/marine'
_SOURCE = 'Source: Open-Meteo Marine (models, not observations) — https://open-meteo.com/en/docs/marine-weather-api'


def _number(value):
    return isinstance(value, (int, float)) and isfinite(value)


def _conditions(current, now, zone):
    stamp = current.get('time')
    if not _number(stamp) or not 0 <= now - stamp <= 3600:
        return 'Current conditions unavailable or stale.'
    parts = []
    for key, label, unit in [('wave_height', 'Significant waves', 'm'),
                             ('swell_wave_height', 'Swell', 'm'),
                             ('sea_surface_temperature', 'Sea surface', '°C')]:
        value = current.get(key)
        if not _number(value):
            continue
        text = f'{label} {value:g} {unit}'
        if key.endswith('_height'):
            prefix = key[:-6]
            period = current.get(prefix + 'period')
            direction = current.get(prefix + 'direction')
            if _number(period):
                text += f' at {period:g} s'
            if _number(direction):
                text += f' from {direction:g}°'
        parts.append(text)
    if not parts:
        return 'Current conditions unavailable.'
    return f'{datetime.fromtimestamp(stamp, zone):%d %b %H:%M %Z}: ' + '; '.join(parts)


def _tides(hourly, now, zone):
    samples = list(zip(hourly.get('time') or [], hourly.get('sea_level_height_msl') or []))
    events = []
    for (before, a), (stamp, b), (after, c) in zip(samples, samples[1:], samples[2:]):
        if not all(map(_number, (before, stamp, after, a, b, c))):
            continue
        if not now < stamp <= now + 86400 or stamp - before != 3600 or after - stamp != 3600:
            continue
        if a < b >= c:
            kind = 'High'
        elif a > b <= c:
            kind = 'Low'
        else:
            continue
        events.append(f'{kind} ~{datetime.fromtimestamp(stamp, zone):%d %b %H:%M %Z} ({b:+.2f} m)')
    return 'Estimated tides, next 24 h: ' + ('; '.join(events) or 'unavailable')


def report(cfg) -> str:
    """Fetch the nearest sea grid and format its forecasts in cfg's local time."""
    zone = ZoneInfo(cfg['timezone'])
    query = urlencode({
        'latitude': cfg['latitude'], 'longitude': cfg['longitude'],
        'cell_selection': 'sea', 'timeformat': 'unixtime',
        'current': 'wave_height,wave_period,wave_direction,swell_wave_height,'
                   'swell_wave_period,swell_wave_direction,sea_surface_temperature',
        'hourly': 'sea_level_height_msl', 'past_hours': 2, 'forecast_hours': 28,
    })
    lines = ['Coastal outlook for configured coordinates']
    try:
        with urlopen(f'{_API}?{query}', timeout=10) as response:
            data = json.load(response)
        now = datetime.now(zone).timestamp()
        lines.extend([
            f"Sea grid: {data['latitude']:.3f}, {data['longitude']:.3f}",
            _conditions(data.get('current') or {}, now, zone),
            _tides(data.get('hourly') or {}, now, zone),
            'Tides are hourly sea-level peaks and troughs relative to mean sea level, not chart datum. Weather can shift them.',
        ])
    except (OSError, HTTPException, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        lines.append('Coastal conditions and tides unavailable — could not retrieve valid marine data.')
    lines.extend([_SOURCE, 'Local beaches and the bay may differ. Not for navigation. Check BOM marine warnings and official tide tables.'])
    return '\n'.join(lines)
