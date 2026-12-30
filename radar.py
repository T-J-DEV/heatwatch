"""Fetch a BOM rainfall radar snapshot on demand."""
import re
from pathlib import Path
from urllib.request import urlopen


def link(cfg):
    code = cfg.get('radar', '')
    if not re.fullmatch(r'IDR[A-Z0-9]{3}', code):
        return 'BOM radar map: https://www.bom.gov.au/weather-and-climate/rain-radar'
    return f'BOM radar loop: https://reg.bom.gov.au/products/{code}.loop.shtml'


def snapshot(cfg):
    print(link(cfg))
    code = cfg.get('radar', '')
    if not re.fullmatch(r'IDR[A-Z0-9]{3}', code):
        return
    with urlopen(f'https://reg.bom.gov.au/radar/{code}.gif', timeout=15) as response:
        image = response.read(4000000)
        if not image.startswith((b'GIF87a', b'GIF89a')) or not image.endswith(b';'):
            raise ValueError('Invalid radar image')
        path = Path(__file__).with_name('radar.gif')
        tmp = path.with_suffix('.tmp')
        tmp.write_bytes(image)
        tmp.replace(path)
        print('BOM snapshot:', path, '· Check image timestamp before use')
