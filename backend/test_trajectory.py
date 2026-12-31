"""Regression tests for ingestion and API behavior."""
import copy
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pydantic import ValidationError
from ingest import ROOT, Snapshot, ingest
from main import app

class TrajectoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name)/'test.db'
        self.paths = sorted((ROOT/'data').glob('*.json'))
        ingest(self.paths,self.db)
        env = patch.dict(os.environ,{'TRAJECTORY_DB':str(self.db)})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app)
        self.raw = json.loads((ROOT/'data/neelrekha.json').read_text())

    def test_search(self):
        self.assertEqual(len(self.client.get('/api/companies').json()['companies']),3)
        self.assertEqual(len(self.client.get('/api/companies?q=NEEL').json()['companies']),1)
        self.assertEqual(self.client.get('/api/companies?q=%25').json()['companies'],[])

    def test_detail(self):
        r = self.client.get('/api/company/U62010TG2019PTC900001')
        self.assertEqual(r.status_code,200)
        data=r.json()
        self.assertTrue(data['company']['is_fictional'])
        f=data['financials']
        self.assertEqual(f[0]['revenue_inr'],4200000)
        self.assertEqual(f[0]['profit_inr'],-1200000)
        self.assertIsNone(f[1]['revenue_inr_cr'])
        self.assertIsNone(f[2]['revenue_yoy_pct'])
        self.assertEqual(f[3]['revenue_yoy_pct'],92)
        self.assertIsNone(f[4]['revenue_yoy_pct'])
        self.assertIsNone(f[4]['profit_margin_pct'])
        self.assertEqual(f[4]['confidence_badge'],'ESTIMATED')
        self.assertEqual(data['revenue_gaps'],['2021-22'])
        self.assertEqual(data['failure_tracks'][0]['title'],'DeskFlow discontinued')
        self.assertTrue(any(e['category']=='PIVOT' for e in data['timeline_events']))
        self.assertEqual(self.client.get('/api/company/U62010TG2019PTC900099').status_code,404)
        self.assertEqual(self.client.get('/api/company/invalid').status_code,422)

    def test_rejects_malformed_records(self):
        changes=[
            lambda d:d['company'].update(cin='invalid'),
            lambda d:d['financials'].append(copy.deepcopy(d['financials'][0])),
            lambda d:d['financials'][0].update(unit='dollars'),
            lambda d:d['financials'][0].update(fiscal_year='2020-22'),
            lambda d:d['financials'][0].update(filed_on='2021-02-30'),
            lambda d:d['financials'][0].update(filed_on='2020-12-31'),
            lambda d:d['financials'][1].update(revenue=0),
            lambda d:d['financials'][4].update(footnote_caveat=None),
            lambda d:d['financials'][0].update(revenue='42'),
            lambda d:d['timeline_events'][0].update(event_date='2019-13-12'),
            lambda d:d['company'].update(is_fictional=False),
        ]
        for change in changes:
            raw=copy.deepcopy(self.raw)
            change(raw)
            with self.assertRaises(ValidationError):
                Snapshot.model_validate(raw)

    def test_idempotent_and_atomic(self):
        ingest(self.paths,self.db)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute('SELECT count(*) FROM financials').fetchone()[0],15)
        valid=copy.deepcopy(self.raw)
        valid['company']['legal_name']='New name'
        invalid=copy.deepcopy(self.raw)
        invalid['company']['cin']='BAD'
        p=Path(self.temp.name)/'valid.json'
        q=Path(self.temp.name)/'invalid.json'
        p.write_text(json.dumps(valid)); q.write_text(json.dumps(invalid))
        with self.assertRaises(ValidationError):
            ingest([p,q],self.db)
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute('SELECT legal_name FROM companies WHERE cin=?',(self.raw['company']['cin'],)).fetchone()[0],self.raw['company']['legal_name'])

    def test_swagger(self):
        self.assertEqual(self.client.get('/docs').status_code,200)
        api=self.client.get('/openapi.json').json()
        self.assertIn('/api/company/{cin}',api['paths'])
        self.assertIn('/api/companies',api['paths'])

if __name__=='__main__':
    unittest.main()
