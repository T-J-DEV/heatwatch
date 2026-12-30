"""Regional hazards for the Hunter region (not point forecasts).

The cfg argument matches watch.py; the monitored districts are fixed. Alert on
current regional warnings, High or worse fire danger today or a total fire ban.
"""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

BOM = 'https://reg.bom.gov.au'
WARNINGS = BOM + '/nsw/warnings/'
RSS = BOM + '/fwo/IDZ00054.warnings_nsw.xml'
HEAT = WARNINGS + 'heatwave.shtml'
RFS = 'https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans'
FIRE = 'https://www.rfs.nsw.gov.au/feeds/fdrToban.xml'
LOCAL = re.compile(r'\b(Hunter|Newcastle|Port Stephens|Nelson Bay)\b', re.I)
CANCEL = re.compile(r'\b(cancel\w*|final warning|no longer current)\b', re.I)


def _fetch(url):
    with urlopen(Request(url, headers={'User-Agent': 'HeatWatch/1.0'}), timeout=10) as response:
        return response.read(), response.headers.get('Last-Modified')


def _fresh(stamp, minutes):
    age = datetime.now(timezone.utc) - parsedate_to_datetime(stamp)
    if not timedelta(minutes=-5) <= age <= timedelta(minutes=minutes):
        raise ValueError('stale feed')


def _heat():
    page = _fetch(HEAT)[0].decode('latin1')
    # Only the district lists count, not narrative mentions or cancellations.
    paragraphs = re.findall(r'<p\b[^>]*>(.*?)</p>', page, re.I | re.S)
    levels = []
    for paragraph in paragraphs:
        text = ' '.join(unescape(re.sub('<[^>]+>', ' ', paragraph)).split())
        match = re.match(r'((?:Severe|Extreme) Heatwave Warning) for:\s*(.+)', text, re.I)
        if match and not CANCEL.search(text):
            levels.append(match.groups())
    if not levels:
        raise ValueError('unrecognised heatwave bulletin')
    valid = re.search(r'Valid for ([\w ]+) to ([\w ]+)', page)
    dates = ''
    if valid:
        end = datetime.strptime(valid[2].strip(), '%A %d %B %Y').date()
        if end < datetime.now(ZoneInfo('Australia/Sydney')).date():
            raise ValueError('expired bulletin')
        dates = ' through ' + end.strftime('%a %d %b')
    return [f'{level} — Hunter{dates}\n{HEAT}' for level, areas in levels if LOCAL.search(areas)]


def _warnings():
    channel = ET.fromstring(_fetch(RSS)[0]).find('channel')
    if channel is None or 'New South Wales' not in channel.findtext('title', ''):
        raise ValueError('unexpected feed')
    _fresh(channel.findtext('lastBuildDate'), 30)
    storms = []
    heat = False
    for item in channel.findall('item'):
        title = ' '.join(item.findtext('title').split())
        if CANCEL.search(title):
            continue
        if 'heatwave warning' in title.lower():
            heat = True
        if 'severe thunderstorm warning' in title.lower() and LOCAL.search(title):
            path = urlsplit(item.findtext('link', '')).path
            link = BOM + path if path.startswith('/products/') else WARNINGS
            storms.append(f'{title}\n{link}')
    rows = [(True, text) for text in storms]
    if not storms:
        rows.append((False, 'Severe thunderstorm: no matching regional warning'))
    try:
        notices = _heat() if heat else []
    except Exception:  # A broken heatwave page must not suppress storm alerts.
        rows.append((False, f'NSW heatwave warning listed; Hunter coverage unknown — check {HEAT}'))
    else:
        rows.extend((True, text) for text in notices)
        if not notices:
            rows.append((False, 'Heatwave: no matching regional warning'))
    return rows


def _fire():
    data, modified = _fetch(FIRE)
    _fresh(modified, 90)
    district = ET.fromstring(data).find("District[Name='Greater Hunter']")
    if district is None or 'Port Stephens' not in district.findtext('Councils', ''):
        raise ValueError('district mismatch')
    rows = []
    for day in ('Today', 'Tomorrow'):
        rating = district.findtext('DangerLevel' + day, '').strip().title()
        ban = district.findtext('FireBan' + day, '').strip().lower()
        high = rating in ('High', 'Extreme', 'Catastrophic')
        if not high and rating not in ('No Rating', 'Moderate'):
            rating = 'rating unavailable'
        status = {'yes': 'TOTAL FIRE BAN', 'no': 'no total fire ban'}.get(ban, 'ban status unknown')
        rows.append((day == 'Today' and (high or ban == 'yes'),
                     f'Greater Hunter fire danger {day.lower()}: {rating} · {status}'))
    return rows


def _render(active_only):
    lines = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        sources = [(pool.submit(_warnings), 'BOM severe thunderstorm and heatwave warnings', WARNINGS),
                   (pool.submit(_fire), 'NSW RFS Greater Hunter fire danger', RFS)]
        for future, name, link in sources:
            try:
                rows = future.result()
            except Exception:
                rows = [(False, f'{name}: unavailable — check source')]
            selected = [text for active, text in rows if active or not active_only]
            if selected:
                lines.extend(selected)
                if not active_only or link == RFS:
                    lines.append(link)
    if not lines:
        return ''
    return '\n'.join(['Hunter NSW · regional hazards — check maps for local coverage', *lines])


def report(cfg):
    """Include inactive and unavailable sources as well as current hazards."""
    if cfg.get('hazard_region') != 'greater_hunter':
        return 'Regional warnings not configured. Check https://www.bom.gov.au/'
    return _render(False)


def alert(cfg):
    """Only confirmed active hazards; an empty result is not an all-clear."""
    return _render(True) if cfg.get('hazard_region') == 'greater_hunter' else ''
