import unittest
from watch import compare, MODELS

class Weather(unittest.TestCase):
    def test_alerts(self):
        cfg=dict(limit=25,timezone='UTC')
        def row(a=25,b=25,f=25):
            return dict(current=dict(time=0,temperature_2m=a,apparent_temperature=b),
                        hourly=dict(time=[3600,7200],temperature_2m=[f,25],apparent_temperature=[25,25]))
        rows={k:row() for k in MODELS}
        for data,manual,expected in [(row(),None,'cool'),(row(),33,'hot'),(row(26),None,'hot'),(row(b=26),None,'hot'),(row(f=26),None,'warning')]:
            rows['GFS']=data
            self.assertEqual(compare(rows,cfg,manual)[0],expected)
        del rows['GFS']
        self.assertEqual(compare(rows,cfg,None)[0],'unknown')
    def test_bom(self):
        from unittest.mock import patch
        from watch import bom
        cfg=dict(limit=25,timezone='UTC',bom_station='IDN60801.12345')
        row=dict(wmo=12345,name='Test',aifstime_utc='19700101000000',air_temp=25,apparent_t=25)
        with patch('watch.request',return_value={'observations':{'data':[row]}}), patch('watch.time.time',return_value=60) as clock:
            self.assertEqual(bom(cfg,None)[0],'cool')
            row['apparent_t']=26
            self.assertEqual(bom(cfg,None)[0],'hot')
            row['apparent_t']=None
            self.assertEqual(bom(cfg,None)[0],'unknown')
            row['air_temp']=30
            self.assertEqual(bom(cfg,None)[0],'hot')
            clock.return_value=3000
            self.assertEqual(bom(cfg,None)[0],'unknown')
