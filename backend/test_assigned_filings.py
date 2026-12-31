import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from import_filings import DEMO_CIN, rebuild_assigned
from main import app
from ingest import ROOT

class AssignedFilingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/'assigned.db'
        self.source=ROOT/'raw'/'filings.json'
        self.original=self.source.read_bytes()
        rebuild_assigned(self.source,self.db)
        self.env=patch.dict('os.environ',{'TRAJECTORY_DB':str(self.db)})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client=TestClient(app)
        self.data=self.client.get('/api/company/'+DEMO_CIN).json()

    def test_identity_and_coverage(self):
        d=self.data
        self.assertEqual(d['company']['legal_name'],'Tarangini Packaging Private Limited')
        self.assertTrue(d['company']['cin_is_placeholder'])
        self.assertEqual(d['company']['current_status'],'UNKNOWN')
        self.assertEqual(d['raw_record_count'],19)
        self.assertEqual(d['unique_filing_count'],18)
        self.assertEqual(len(d['timeline_events']),18)
        self.assertEqual(len(d['financials']),9)
        self.assertEqual(d['revenue_gaps'],['2020-21'])
        self.assertEqual(self.original,self.source.read_bytes())

    def test_values_and_revisions(self):
        f={r['fiscal_year']:r for r in self.data['financials']}
        expected={'2016-17':(1840000,-310000),'2017-18':(9640000,410000),'2018-19':(21470000,1820000),
                  '2019-20':(19830000,-2260000),'2020-21':(None,None),'2021-22':(41290000,2980000),
                  '2022-23':(63800000,5400000),'2023-24':(891000,77000),'2024-25':(112460000,10230000)}
        self.assertEqual({k:(r['revenue_inr'],r['profit_inr']) for k,r in f.items()},expected)
        self.assertEqual(f['2021-22']['source_id'],'S1171')
        self.assertEqual(f['2023-24']['confidence_badge'],'FLAGGED')
        self.assertIsNone(f['2023-24']['revenue_yoy_pct'])
        self.assertIsNone(f['2024-25']['revenue_yoy_pct'])
        self.assertIsNone(f['2021-22']['revenue_yoy_pct'])
        self.assertEqual(f['2018-19']['filed_on'],'2019-10-29')
        self.assertEqual(len(f['2018-19']['raw_evidence']),2)

    def test_quality_record_traceability(self):
        issues={i['type']:i for i in self.data['data_issues']}
        self.assertEqual(set(issues),{'IDENTITY_MISSING','DATE_NORMALIZED','DUPLICATE_FILING','UNIT_NORMALIZATION','REVISED_ACCOUNTS','SUSPICIOUS_UNIT','LOAN_CHRONOLOGY','REVENUE_GAP'})
        self.assertEqual([r['record']['filed'] for r in issues['DUPLICATE_FILING']['raw_evidence']],['29/10/2019','2019-10-29'])
        self.assertEqual({r['source_id'] for r in issues['REVISED_ACCOUNTS']['raw_evidence']},{'S1166','S1171'})
        self.assertEqual({r['source_id'] for r in issues['LOAN_CHRONOLOGY']['raw_evidence']},{'S1102','S1190'})
        self.assertIn('cannot confirm',issues['LOAN_CHRONOLOGY']['handling'])
        self.assertEqual(self.data['failure_tracks'],[])

    def test_invalid_conflicting_duplicate_preserves_database(self):
        bad=json.loads(self.original)
        bad['filings'][7]['revenue']=999
        path=Path(self.tmp.name)/'bad.json'
        path.write_text(json.dumps(bad))
        with self.assertRaises(ValueError):
            rebuild_assigned(path,self.db)
        self.assertEqual(self.client.get('/api/company/'+DEMO_CIN).json(),self.data)

    def test_date_order_and_search(self):
        events=self.data['timeline_events']
        self.assertEqual([r['event_date'] for r in events], sorted(r['event_date'] for r in events))
        self.assertEqual(len(self.client.get('/api/companies?q=tarangini').json()['companies']),1)
        self.assertEqual(self.client.get('/api/company/U00000ZZ2016PTC999998').status_code,404)

if __name__=='__main__':
    unittest.main()
