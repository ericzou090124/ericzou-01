# -*- coding: utf-8 -*-
"""Regression: a switched QQ account must use its own OneBot token."""
from __future__ import annotations
import io,json,sys,tempfile,urllib.error,urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from lib import qq  # noqa: E402

class Reply:
    def __init__(self,data):self.data=data
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def read(self):return json.dumps(self.data).encode()

class Opener:
    def __init__(self,accepted):self.accepted=accepted;self.tokens=[]
    def open(self,req,timeout=0):
        token=req.headers.get("Authorization","").removeprefix("Bearer ");self.tokens.append(token)
        if token!=self.accepted:
            raise urllib.error.HTTPError(req.full_url,403,"token verify failed",{},io.BytesIO(b'{"message":"token verify failed!"}'))
        return Reply({"status":"ok","retcode":0,"data":{"user_id":3803328585}})

def main():
    old_glob=qq.CONFIG_GLOB;old_opener=qq.OPENER;old_active=dict(qq._ACTIVE);old_base,old_token=qq.BASE,qq.TOKEN
    passed=0;failed=[]
    def check(name,ok,detail=""):
        nonlocal passed
        if ok:passed+=1;print(f"PASS {name} {detail}")
        else:failed.append(name);print(f"FAIL {name} {detail}")
    try:
        with tempfile.TemporaryDirectory() as td:
            for name,token in [("onebot11_111111111.json","old-token"),("onebot11_3803328585.json","new-token")]:
                cfg={"network":{"httpServers":[{"enable":True,"port":3000,"token":token}]}}
                (Path(td)/name).write_text(json.dumps(cfg),encoding="utf-8")
            qq.CONFIG_GLOB=str(Path(td)/"onebot11_*.json");qq._ACTIVE.clear()
            cand=qq._endpoint_candidates();check("all enabled account endpoints discovered",[x[1] for x in cand]==["old-token","new-token"],str(len(cand)))
            op=Opener("new-token");qq.OPENER=op;info=qq.call("/get_login_info",{},timeout=1,retries=0)
            check("403 from stale token falls through to active account token",info.get("user_id")==3803328585 and op.tokens==["old-token","new-token"],str(op.tokens))
            check("active endpoint cache updates",qq._ACTIVE.get("token")=="new-token",str(bool(qq._ACTIVE.get("token"))))
            op2=Opener("old-token");qq.OPENER=op2;qq.call("/get_login_info",{},timeout=1,retries=0)
            check("switching back to old account also works",op2.tokens==["new-token","old-token"],str(op2.tokens))
    finally:
        qq.CONFIG_GLOB=old_glob;qq.OPENER=old_opener;qq._ACTIVE.clear();qq._ACTIVE.update(old_active);qq.BASE,qq.TOKEN=old_base,old_token
    print(f"\n{passed} passed, {len(failed)} failed");return 1 if failed else 0

if __name__=="__main__":raise SystemExit(main())
