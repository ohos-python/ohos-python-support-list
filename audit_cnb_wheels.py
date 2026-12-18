# coding: utf-8
"""Audit wheel tags for supported CNB releases against a verified inventory."""
import argparse
import csv
import json
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit, quote
from packaging.utils import parse_wheel_filename, canonicalize_name
from packaging.version import Version
from packaging.specifiers import SpecifierSet
from packaging.tags import cpython_tags, compatible_tags
from import_excel import build_stage, publish_local, write_json, merge_source
from sync_cnb import ROOT, SOURCE, VERIFICATION, read_snapshot, key

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and 'href' in attrs:
            name = unquote(urlsplit(attrs['href']).path.rsplit('/', 1)[-1])
            self.files.append((name, attrs.get('data-requires-python') or '', 'data-yanked' in attrs))

def fetch(name):
    url = 'https://pypi.cnb.cool/OpenHarmonyPCDeveloper/pypi/-/packages/simple/' + quote(name,safe='') + '/'
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url,timeout=30) as response:
                parser = Links()
                parser.feed(response.read().decode())
            return parser.files
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2**attempt)

targets = {}
for minor in range(12,16):
    version = (3,minor)
    platforms = ['ohos_aarch64','aarch64_linux_ohos','openharmony_aarch64','any']
    tags = set(cpython_tags(version,abis=[f'cp3{minor}'],platforms=platforms))
    tags.update(compatible_tags(version,interpreter=f'cp3{minor}',platforms=platforms))
    targets[f'3.{minor}'] = {tag for tag in tags if tag.interpreter == f'cp3{minor}'}

def audit(snapshot, run):
    metadata, cnb = read_snapshot(snapshot)
    verify = json.loads(VERIFICATION.read_text(encoding='utf8'))
    original = SOURCE.read_bytes()
    assert verify['source_sha256']==sha256(original).hexdigest()
    merged, _ = merge_source(original, [], cnb)
    verify.update(snapshot_sha256=sha256(snapshot.read_bytes()).hexdigest(),
                  checked_at=metadata['finished_at'], package_count=metadata['packages'],
                  version_count=len(cnb))
    run.mkdir(exist_ok=True,parents=True)
    db = run/'links'
    db.mkdir(exist_ok=True)
    def scan(name):
        cache=db/(name+'.json')
        if not cache.exists():
            files=fetch(name)
            if not files:
                raise ValueError('Empty index: '+name)
            cache.write_text(json.dumps(files),encoding='utf8')
        return name,json.loads(cache.read_text(encoding='utf8'))
    wheel_releases = set()
    found={}
    evidence={}
    skipped=[]
    names=sorted({n for n,v in cnb})
    failures={}
    with ThreadPoolExecutor(max_workers=24) as pool:
        jobs={pool.submit(scan,n):n for n in names}
        for i,job in enumerate(as_completed(jobs),1):
            try:
                n,files=job.result()
                for filename,requires,yanked in files:
                    if not filename.endswith('.whl'):
                        continue
                    # Even a malformed or withdrawn wheel exists for inventory purposes.
                    parts = filename.split('-', 2)
                    if len(parts) == 3 and canonicalize_name(parts[0]) == n:
                        try:
                            wheel_releases.add((n, Version(parts[1])))
                        except ValueError:
                            pass
                    if yanked:
                        continue
                    try:
                        wheel_name,v,_,tags=parse_wheel_filename(filename)
                        spec=SpecifierSet(requires)
                    except ValueError as exc:
                        skipped.append({'package':n,'file':filename,'reason':str(exc)})
                        continue
                    if wheel_name!=n: continue
                    supported=found.setdefault((n,v),set())
                    for py,accepted in targets.items():
                        if tags & accepted and spec.contains(py,prereleases=True):
                            supported.add(py)
                            evidence.setdefault((n,v),{}).setdefault(py,[]).append(filename)
            except Exception as exc:
                failures[jobs[job]]=str(exc)
            if i%500==0: print(i,'/',len(names),'errors',len(failures),flush=True)
    write_json(run/'failures.json',failures)
    if failures: raise ValueError(f'{len(failures)} indexes need review')
    write_json(run/'unrecognized_files.json',skipped)
    reported = {}
    for path in sorted((ROOT / "runtime_reports").glob("*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for item in csv.DictReader(stream):
                pair = key(item["包名"].strip(), item["版本"].strip())
                reported.setdefault(pair, set()).add(item["Python版本"].strip())
    releases=[]
    lines=[]; counts={k:0 for k in targets}; matched=0
    for line in merged.decode('utf-8-sig').splitlines():
        if re.match(r'^\|\s*\d+\s*\|',line):
            row=[v.strip() for v in line.strip('|').split('|')]
            pair=key(row[1],row[2])
            if pair in cnb:
                matched+=1
                versions=found.get((pair[0],Version(pair[1])),set())
                no_wheel = (pair[0], Version(pair[1])) not in wheel_releases
                assigned_312 = not versions
                if assigned_312:
                    versions = {'3.12'}
                # CSV declarations are retained as evidence only for CNB releases.
                releases.append({'reported_python_versions': sorted(reported.get(pair, set())),'name':row[1], 'version':row[2],
                                 'no_wheel_assigned_312':no_wheel,
                                 'assigned_312_by_convention':assigned_312,
                                 'wheels_by_python':evidence.get((pair[0],Version(pair[1])),{})})
                row[5]=', '.join(sorted(versions)) or '未核验'
                for v in versions: counts[v]+=1
                line='| '+' | '.join(row)+' |'
        lines.append(line)
    assert matched==len(cnb)
    write_json(run/'wheel_evidence.json',releases)
    updated=('\n'.join(lines)+'\n').encode()
    verify['source_sha256']=sha256(updated).hexdigest()
    stage=build_stage(ROOT,run,updated,verify,cnb)
    publish_local(ROOT,stage,run,original)
    print(matched,counts,flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('snapshot',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    audit(args.snapshot.resolve(),args.output.resolve())
