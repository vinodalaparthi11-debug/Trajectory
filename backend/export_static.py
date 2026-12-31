"""Export the same read-only API data to files for GitHub Pages."""
import json
from pathlib import Path
from main import companies, company_detail

def export(destination: Path):
    destination.mkdir(parents=True, exist_ok=True)
    listing = companies(q='')
    expected = {'companies.json'}
    (destination/'companies.json').write_text(json.dumps(listing, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    for c in listing['companies']:
        name=c['cin']+'.json'
        expected.add(name)
        (destination/name).write_text(json.dumps(company_detail(c['cin']), ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    for old in destination.glob('*.json'):
        if old.name not in expected and len(old.stem)==21:
            old.unlink()
    print(f'Exported {len(listing["companies"])} companies to {destination}')

if __name__=='__main__':
    export(Path(__file__).resolve().parent.parent/'frontend'/'public'/'data')
