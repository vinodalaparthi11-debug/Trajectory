"""Generate repeatable demo fixtures. All companies, filings and quotations are invented."""
from pathlib import Path
import json

DATA = Path(__file__).parent / 'data'
DATA.mkdir(exist_ok=True)

def company(cin, name, brand, domain, rows, events):
    return dict(company=dict(cin=cin, legal_name=name, brand_name=brand, domain=domain,
                            current_status='ACTIVE', is_fictional=True), financials=rows, timeline_events=events)

def fin(prefix, fy, revenue, profit, unit='rupees', badge='MCA_VERIFIED', caveat=None):
    if badge == 'MISSING':
        return dict(fiscal_year=fy, unit=unit, revenue=None, profit=None, confidence_badge=badge,
                    footnote_caveat=caveat, source_id=None, source_quote=None, filed_on=None)
    end = int(fy[:4]) + 1
    return dict(fiscal_year=fy, unit=unit, revenue=revenue, profit=profit, confidence_badge=badge,
                footnote_caveat=caveat, source_id=f'{prefix}-F{end}', filed_on=f'{end}-10-20',
                source_quote=f'Fictional {badge.lower()} record: revenue {revenue} {unit}; profit {profit if profit is not None else "not disclosed"} {unit}.')

def event(prefix, i, date, category, title, summary, quote):
    return dict(event_date=date, category=category, title=title, summary=summary,
                source_id=f'{prefix}-E{i:02}', source_quote=quote)

samples = {
 'neelrekha.json': company('U62010TG2019PTC900001','Neelrekha Systems Private Limited','Neelrekha','neelrekha.example',[
     fin('NR','2020-21',42,-12,'lakhs'),
     fin('NR','2021-22',None,None,badge='MISSING',caveat='No accounts record available in the fictional source set.'),
     fin('NR','2022-23',1.25,-0.18,'crores'),
     fin('NR','2023-24',2.4,0.28,'crores',caveat='Revenue includes ₹30 lakh of one-time migration services; recurring revenue is not separately disclosed.'),
     fin('NR','2024-25',3.1,None,'crores','ESTIMATED','Fictional management estimate; not an audited filing. Profit not disclosed.')], [
     event('NR',1,'2019-08-12','INCORPORATION','Company incorporated','Founded in Hyderabad to build workflow software.','The company was incorporated on 12 August 2019 to develop workflow software.'),
     event('NR',2,'2020-11-06','LAUNCH','DeskFlow launched','Launched an office scheduling product.','DeskFlow was launched for office scheduling.'),
     event('NR',3,'2022-06-30','FAILED_PRODUCT','DeskFlow discontinued','The original product was closed after weak adoption.','DeskFlow was discontinued owing to limited customer adoption.'),
     event('NR',4,'2022-09-15','PIVOT','Shift to logistics software','Focused on logistics workflow automation.','The company shifted its product focus to logistics workflow automation.')]),
 'dhruvavistara.json': company('U62010KA2020PTC900002','Dhruva Vistara Analytics Private Limited','Dhruva Vistara','dhruvavistara.example',[
     fin('DV','2020-21',1200000,-850000),fin('DV','2021-22',34,-5,'lakhs'),
     fin('DV','2022-23',None,None,badge='MISSING',caveat='No accounts record supplied.'),
     fin('DV','2023-24',85,8,'lakhs',caveat='Includes a one-time analytics implementation project.'),
     fin('DV','2024-25',1.2,0.11,'crores','ESTIMATED','Fictional management projection; not audited.')], [
     event('DV',1,'2020-05-20','INCORPORATION','Company incorporated','Started an analytics business.','The company was incorporated on 20 May 2020.'),
     event('DV',2,'2021-05-04','LAUNCH','RetailLens launched','Launched a retail analytics platform.','RetailLens was launched for independent retailers.'),
     event('DV',3,'2023-02-10','FAILED_PRODUCT','RetailLens closed','The company discontinued the platform.','RetailLens was discontinued after renewal rates remained low.'),
     event('DV',4,'2023-07-22','PIVOT','Enterprise analytics services','Moved towards enterprise analytics projects.','The company refocused on enterprise analytics implementation.')]),
 'varnabyte.json': company('U62010MH2020PTC900003','Varnabyte Cloud Private Limited','Varnabyte','varnabyte.example',[
     fin('VB','2020-21',15,-8,'lakhs'),fin('VB','2021-22',22,-4,'lakhs'),
     fin('VB','2022-23',0.48,0.03,'crores'),
     fin('VB','2023-24',None,None,badge='MISSING',caveat='Fictional records omit this financial year.'),
     fin('VB','2024-25',1.05,0.15,'crores',caveat='Includes setup fees; subscription-only revenue not disclosed.')], [
     event('VB',1,'2020-04-30','INCORPORATION','Company incorporated','Founded as a cloud tools startup.','The company was incorporated on 30 April 2020.'),
     event('VB',2,'2021-08-14','LAUNCH','CloudMeter launched','Launched a cloud cost dashboard.','CloudMeter launched as a cloud cost monitoring dashboard.'),
     event('VB',3,'2022-12-05','FAILED_PRODUCT','CloudMeter retired','The standalone dashboard was retired.','The company retired CloudMeter after a strategic review.'),
     event('VB',4,'2023-01-18','PIVOT','Managed cloud automation','Repositioned around managed cloud automation.','The business repositioned its offering towards managed cloud automation.')])
}
for name, obj in samples.items():
    (DATA / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
