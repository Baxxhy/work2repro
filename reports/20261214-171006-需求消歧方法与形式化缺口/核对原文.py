"""复核源文件和单条规格对应关系。只输出需求哈希、未使用符号与行号。"""
from pathlib import Path
import csv
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'输入'
EXPECTED='86c8b78c344b7c47d9d107ecf76f5ef2bbc98ec4b649e6c02d9313fa03445739'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_rows(path):
    with path.open(encoding='utf-8-sig') as handle:
        return list(csv.DictReader(handle))


def symbols(tree):
    if isinstance(tree,str):
        return {tree}
    if isinstance(tree,list):
        return set().union(*(symbols(child) for child in tree[1:]))
    return set()


def validate_prior():
    all_inputs=load_rows(DATA/'来源校验-12-14.csv')
    paths={r['文件']:ROOT.parent/r['原档案']/r['文件'] for r in all_inputs}
    for r in all_inputs:
        assert sha(paths[r['文件']].read_bytes())==r['sha256']
    sources=load_rows(paths['配对核验.csv'])
    labels={r['id']:r for r in load_rows(paths['逐题核验.csv'])}
    controls=json.loads(paths['ablation.json'].read_text())['rows']
    assert paths['公式摘录.json'].read_bytes()==(DATA/'候选公式-12-14.json').read_bytes()
    items=[]
    for r in sources:
        ref=labels[r['key']]
        assert ref['repo']==r['project'] and (ref['h_sound']=='True')==(r['a_sound']=='1')
        if ref['test_sha256']:
            assert ref['test_sha256']==r['a_sha256']
        else:
            assert r['a_sound']=='1'
        item={k:r[k] for k in 'key id project tier applied candidates difference baseline trial note a_sound b_sound a_gold b_gold'.split()}
        item.update(direct_group=ref['group'],direct_note=ref['note'],
                    test_hash_checked=bool(ref['test_sha256']),controls=controls.get(r['key']))
        items.append(item)
    assert items==json.loads((DATA/'对齐记录-12-14.json').read_text())
    print('前档逐项复核', len(items), '条，直出失败测试哈希相符', sum(r['test_hash_checked'] for r in items))


def main(path):
    validate_prior()
    assert sha(path.read_bytes())==EXPECTED
    cases={}
    for i,line in enumerate(path.open(encoding='utf-8'),1):
        obj=json.loads(line)
        spec=obj['spec']
        key=obj['instance_id']+'_'+spec['spec_id']
        assert key not in cases
        cases[key]=(i,spec['text'])
    assert len(cases)==291
    formulas=json.loads((DATA/'候选公式-12-14.json').read_text())
    rows=json.loads((DATA/'对齐记录-12-14.json').read_text())
    out=[]
    for row in rows:
        key=row['key']
        n,text=cases[key]
        if key not in formulas:
            continue
        p=formulas[key]
        vs={v['name']:v['role'] for v in p['variables']}
        trees=[p['domain'],p['common']]+p['options']
        before=set(vs)-set().union(*(symbols(t) for t in trees))
        after=before-set().union(*(symbols(v['constraint']) for v in p['facts']))
        out.append(dict(旧配对行=row['id'],规格ID=key,源文件行号=n,原文哈希=sha(text.encode()),
                        事实前未出现=' '.join(sorted(before)),加事实后未出现=' '.join(sorted(after)),
                        未出现符号角色=' '.join(vs[a] for a in sorted(after))))
    with (ROOT/'原文定位与变量使用-12-14.csv').open('w', encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(out[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print('公开全文档记录',len(cases),'与直出对齐',len(rows),'分歧定位',len(out))
    print('已声明符号未被语法引用，加入事实前后',*[sum(bool(r[field]) for r in out)
                                      for field in ('事实前未出现','加事实后未出现')])
    print('S38 行号',cases['pydantic__pydantic.e1dcaf9e.test_pipeline.c9b08962.lv1_S38'][0])


if __name__=='__main__':
    main(Path(sys.argv[1]))
