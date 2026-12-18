# -*- coding: utf-8 -*-
"""Create an AI-teacher reviewed, high-precision real-catalog kind benchmark.

Only rows with explicit semantic evidence are admitted.  This is intentionally
not a random sample: it measures difficult, evidence-bearing real wording while
leaving ambiguous production rows for later review.  Split is by whole folder.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, re, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT))
from lib import catalog, config

def teacher_kind(row):
    n=str(row.get('name') or ''); low=n.lower(); ext=str(row.get('ext') or Path(n).suffix).lower()
    # Ordered semantic decisions. Subject words never imply a document kind.
    if re.search(r'(实验报告册?|实验指导|实验讲义|实验预习|实验记录|实验数据|实验原始记录|实验操作|实验绪论|绪论与误差处理)', n): return '实验资料'
    if ext in ('.py','.c','.cpp','.cc','.java','.r','.m','.ipynb') or re.search(r'(源代码|源码|程序代码|代码实现|可执行程序|自动化脚本|训练脚本)',n): return '实验代码'
    if re.search(r'(真题|试卷|试题|(?<!思)考题|样卷|样题|押题|模拟题|全真模拟|[AB]卷|CET\s*[46]|题\+解|题\+解析|期中.*(考试|测试)|期末.*(考试|试卷|测试卷)|期末测试|答案.*版|(考试|选拔|测试).*参考答案)',n,re.I): return '试卷与解析'
    if re.search(r'(习题|作业|课后题|练习题|练习册|题集|例题|上机题|编程题|课后答案)',n): return '习题作业'
    if ext in ('.ppt','.pptx') or re.search(r'(课件|幻灯片|电子教案|教学PPT|课程讲义|授课PPT)',n,re.I): return '课件资源'
    if re.search(r'(课堂笔记|学习笔记|上课笔记|复习笔记|笔记|知识点|重点整理|重点归纳|考点整理|复习提纲|复习总结|公式汇总|速查|思维导图|记忆口诀)',n): return '上课笔记'
    if re.search(r'(安装指南|配置指南|使用指南|操作指南|办事指南|指南|安装教程|使用教程|配置说明|操作说明|常见问题|FAQ|使用手册|操作手册)',n,re.I): return '指南说明'
    if re.search(r'(合同|协议书|补充协议|意向书|NDA)',n,re.I): return '合同与协议'
    if re.search(r'(报销单|发票|收据|对账单|付款申请|工资表|费用结算)',n): return '财务与票据'
    if re.search(r'(采购单|询价单|报价单|进货单|入库单|出库单|招标文件|投标文件)',n): return '采购与供应'
    if re.search(r'(会议纪要|会议记录|例会纪要)',n): return '会议纪要'
    if re.search(r'(申请表|登记表|审批表|填报模板|表格模板|范本)',n): return '模板与表单'
    if re.search(r'(书单|推荐书目|阅读书单|推荐读物)',n): return '书单与推荐'
    if re.search(r'(规章制度|管理制度|管理办法|员工手册|实施细则|岗位职责|工作规范)',n): return '人事与制度'
    return ''

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default=str(ROOT/'training/classification/v1'));a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for x in catalog.items(catalog.load()):
        k=teacher_kind(x)
        if k: rows.append({'id':x['id'],'folder':x.get('folder',''),'name':x['name'],'kind':k,'family':'real|'+k,
                           'provenance':'ai_teacher_explicit_evidence_v1'})
    # Whole-folder split prevents duplicate/version-like names crossing the split.
    buckets=collections.defaultdict(list)
    for r in rows:
        h=int(hashlib.sha1(r['folder'].encode('utf-8')).hexdigest(),16)
        r['split']='train' if h%5<3 else 'test'; buckets[(r['split'],r['kind'])].append(r)
    # Cap each kind/split at 45 train and 20 test, evenly across folders.
    def take(arr,cap):
        by=collections.defaultdict(list)
        for r in arr:by[r['folder']].append(r)
        got=[];depth=0
        while len(got)<cap:
            moved=False
            for f in sorted(by):
                if depth<len(by[f]):got.append(by[f][depth]);moved=True
                if len(got)==cap:break
            if not moved:break
            depth+=1
        return got
    train=[];test=[]
    for kind in sorted({r['kind'] for r in rows}):
        train+=take(buckets[('train',kind)],45);test+=take(buckets[('test',kind)],20)
    # Active-learning round: obvious real errors found by the first trained
    # model, in folders outside the frozen test split.  Labels were adjudicated
    # by the teacher from file name/folder evidence.
    hard_train=[
        ('通选-大二-模电','模拟电子技术PPT.zip','课件资源'),
        ('通选-大二-模电','模拟电子技术基础 复习随记（发布版）.pdf','上课笔记'),
        ('电子课本','新编基础物理实验.pdf','实验资料'),
        ('高等数学上','高数上专题汇总2023.pdf','上课笔记'),
        ('生命科学基础','生命科学基础1-第6章-10-酶联受体.pdf','上课笔记'),
    ]
    test_sigs={(r['folder'],r['name']) for r in test};test_folders={r['folder'] for r in test};train_sigs={(r['folder'],r['name']) for r in train}
    for folder,name,kind in hard_train:
        if folder in test_folders or (folder,name) in test_sigs:raise SystemExit(f'hard example leaks into test: {folder}/{name}')
        if (folder,name) not in train_sigs:
            train.append({'id':'','folder':folder,'name':name,'kind':kind,'family':'real|active-learning|'+kind,
                          'provenance':'ai_teacher_active_learning_v1'})
    # Audit-only overlap guard.
    train_folders={r['folder'] for r in train};test_folders={r['folder'] for r in test}
    if train_folders & test_folders: raise SystemExit('folder split overlap')
    for split,arr in [('train',train),('test',test)]:
        for i,r in enumerate(arr):r['id']=f'real-kind-{split}-{i+1:04d}-{r["id"]}'
        with (out/f'real_kind_{split}.jsonl').open('w',encoding='utf-8',newline='\n') as f:
            for r in arr:f.write(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n')
    manifest={'schema_version':1,'teacher':'Codex explicit-evidence review v1','total_candidates':len(rows),
              'train':len(train),'test':len(test),'train_by_kind':dict(collections.Counter(r['kind'] for r in train)),
              'test_by_kind':dict(collections.Counter(r['kind'] for r in test)),
              'split_policy':'whole QQ folder hash; not a random sample; only explicit evidence admitted',
              'limitations':'AI-teacher labels are not gold production accuracy; rare/ambiguous rows excluded'}
    (out/'real_kind_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(manifest,ensure_ascii=False))

if __name__=='__main__':raise SystemExit(main())
