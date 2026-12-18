# -*- coding: utf-8 -*-
"""Stdlib-only regression gate for the exported classifier and hybrid classifier."""
from __future__ import annotations
import copy, hashlib, json, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from lib import catalog, classify, config  # noqa: E402
from lib.document_classifier import DocumentClassifier  # noqa: E402

fail=[]; passed=0
def check(name,ok,detail=""):
    global passed
    if ok: passed+=1; print(f"PASS {name} {detail}")
    else: fail.append(name); print(f"FAIL {name} {detail}")

def rows(name):return [json.loads(x) for x in (ROOT/'training/classification/v1'/name).read_text(encoding='utf-8').splitlines() if x.strip()]

def main():
    mp=ROOT/'models/document_classifier_v1.json.gz';ms=config.CFG['classification']['document_classifier']
    check('model hash matches pinned config',hashlib.sha256(mp.read_bytes()).hexdigest()==ms['sha256'])
    check('high-precision threshold is 0.50',abs(float(ms['kind_threshold'])-.5)<1e-9)
    m=DocumentClassifier.load(mp)
    for task,target,floor,auto_floor in [('kind',rows('test.jsonl'),.90,.98),('domain',rows('test.jsonl'),.77,.90)]:
        ok=acc=n=0
        for r in target:
            p=m.predict_task(r,task);same=p['label']==r[task];ok+=same;n+=1
            if not p['needs_review']:acc+=same
        accepted=[m.predict_task(r,task) for r in target];accepted=[(r,p) for r,p in zip(target,accepted) if not p['needs_review']]
        check(f'{task} frozen synthetic accuracy',ok/n>=floor,f'{ok}/{n}={ok/n:.3f}')
        check(f'{task} accepted precision',len(accepted)>0 and sum(r[task]==p['label'] for r,p in accepted)/len(accepted)>=auto_floor,f'{sum(r[task]==p["label"] for r,p in accepted)}/{len(accepted)}')
    real=rows('real_kind_test.jsonl');ok=accepted=good=0
    for r in real:
        p=m.predict_task(r,'kind');ok+=p['label']==r['kind']
        if not p['needs_review']:accepted+=1;good+=p['label']==r['kind']
    check('real-catalog heldout accuracy',ok/len(real)>=.92,f'{ok}/{len(real)}={ok/len(real):.3f}')
    check('real-catalog accepted precision',accepted>=50 and good/accepted>=.98,f'{good}/{accepted}={(good/max(1,accepted)):.3f}')
    cfg=config.CFG
    def one(folder,name):return classify.classify_extended({'folder':folder,'name':name},cfg)
    cases=[('大物实验','大物实验讲义.pdf','实验资料','hybrid-model-v1'),('通选-大二-模电','模拟电子技术PPT.zip','课件资源','hybrid-model-v1'),('工程热力学','工热-习题2.pdf','习题作业','hybrid-model-v1'),('机械，工程制图','工图习题册答案.pdf','习题作业','hybrid-model-v1'),('', '2024年Q3销售业绩报表.pptx','其他资料','rules-fallback')]
    for folder,name,want,engine in cases:
        p=one(folder,name);check(f'hybrid: {name[:16]}',p['kind']==want and p['engine']==engine,f'{p["kind"]}/{p["engine"]}/{p["confidence"]}')
    p=one('大物实验','大物实验讲义.pdf');check('replaced rule kind does not remain a stale tag','实验代码' not in p['tags'] and '实验资料' in p['tags'],str(p['tags']))
    cat=catalog.load();v=catalog.verify_integrity(cat)
    check('catalog integrity after model reclassify',v['ok'] and v['total']==1626,str(v))
    for dim in ('subject','kind','source'):
        t=catalog.verify_tree_consistency(cat,dim);check(f'tree consistency: {dim}',t['ok'],str(t))
    hybrid=sum(x.get('engine')=='hybrid-model-v1' for x in catalog.items(cat));fallback=sum(x.get('engine')=='rules-fallback' for x in catalog.items(cat))
    check('hybrid and fallback are explicit in catalog',hybrid>0 and fallback>0,f'hybrid={hybrid} fallback={fallback}')
    print(f'\n{passed} passed, {len(fail)} failed')
    return 1 if fail else 0

if __name__=='__main__':raise SystemExit(main())
