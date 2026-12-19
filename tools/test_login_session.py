# -*- coding: utf-8 -*-
"""Deterministic policy tests for the QR/login state machine (no network, no restart)."""
from __future__ import annotations
import sys
import tempfile
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT))
from lib.login_session import LoginFSM, QrLedger  # noqa: E402
from lib import qqlogin  # noqa: E402

passed=0;failed=[]
def check(name,ok,detail=""):
    global passed
    if ok: passed+=1; print(f"PASS {name} {detail}")
    else: failed.append(name); print(f"FAIL {name} {detail}")

def sample(**kw):
    x={"installed":True,"running":True,"raw_phase":"waiting_qrcode","qr_accepted":False,
       "onebot_online":False,"webui_is_login":False,"account_conflict":False,
       "has_qr":True,"qr_key":"qr-A","qr_age_s":0,"qr_generation":1}
    x.update(kw);return x

def main():
    # Age is owned by first observation/content identity, never by re-rendering.
    led=QrLedger();a=led.observe("old-hash",1000,age_hint=300)
    b=led.observe("old-hash",1010,age_hint=0)
    check("old QR is not made fresh by re-rendering",a["age_s"]==300 and b["age_s"]==310 and not b["changed"],str((a,b)))
    c=led.observe("new-hash",1020,age_hint=300)
    check("new QR content gets a new lease",c["changed"] and c["age_s"]==0 and c["generation"]==2,str(c))

    # The exact incident sequence: scan -> confirm -> logging -> core login.
    f=LoginFSM(qr_ttl=90,core_grace_s=25)
    s=f.observe(sample(),0);check("fresh QR ready",s.stage=="qr_ready" and s.qr_visible and not s.refresh_allowed,str(s))
    s=f.observe(sample(raw_phase="qrcode_scanned",qr_accepted=True,qr_age_s=30),30)
    check("scanned hides QR and blocks refresh",s.stage=="scanned" and not s.qr_visible and not s.refresh_allowed,str(s))
    s=f.observe(sample(raw_phase="confirming",qr_accepted=True,qr_age_s=31),31);check("confirming is protected",s.stage=="confirming" and not s.refresh_allowed,s.stage)
    s=f.observe(sample(raw_phase="logging_in",qr_accepted=True,qr_age_s=32),32);check("logging_in is protected",s.stage=="logging_in" and not s.refresh_allowed,s.stage)
    s=f.observe(sample(raw_phase="logging_in",qr_accepted=True,webui_is_login=True,qr_age_s=33),33)
    check("core login waits for OneBot instead of recovering",s.stage=="onebot_starting" and s.core_grace_remaining_s>=24 and not s.auto_recovery_used,str(s))
    s=f.observe(sample(raw_phase="logging_in",webui_is_login=True,qr_age_s=55),55)
    check("OneBot boot inside grace never triggers recovery",s.stage=="onebot_starting" and s.reason=="" and not s.auto_recovery_used,str(s))
    s=f.observe(sample(raw_phase="logging_in",webui_is_login=True,qr_age_s=59),59)
    check("grace expiry requests one controlled recovery",s.stage=="onebot_starting" and s.reason=="interface_stuck" and not s.auto_recovery_used,str(s))
    f.note_recovery(59)
    s=f.observe(sample(raw_phase="logging_in",webui_is_login=True,recovering=True,qr_age_s=59),59)
    check("recovery stage is visible",s.stage=="starting" and s.reason=="recovering",str(s))
    s=f.observe(sample(onebot_online=True,webui_is_login=True,qr_age_s=60),60)
    check("OneBot ready finishes exactly once",s.stage=="ready" and not s.qr_visible,str(s))

    # Expiry and failed refresh.
    g=LoginFSM(qr_ttl=90,core_grace_s=25);g.observe(sample(),100)
    e=g.observe(sample(qr_age_s=91),191)
    check("expired QR is hidden and refresh becomes eligible",e.stage=="qr_expired" and not e.qr_visible and e.refresh_allowed,str(e))
    g.refresh_failed=True;e2=g.observe(sample(qr_age_s=100),200)
    check("two failed refreshes stop automatic loop",e2.stage=="attention" and e2.reason=="refresh_failed" and e2.refresh_allowed,str(e2))
    e3=g.observe(sample(qr_key="qr-B",qr_age_s=0,qr_generation=2),201)
    check("new generation resets retry/recovery state",e3.stage=="qr_ready" and not g.refresh_failed and not g.auto_recovery_used,str(e3))

    # A raw status flap must not flash a QR again; a persistent rollback gets
    # an explicit explanation and waits for the user to request a fresh code.
    rb=LoginFSM();rb.observe(sample(raw_phase="qrcode_scanned",qr_accepted=True),10)
    flap=rb.observe(sample(raw_phase="waiting_qrcode",qr_accepted=False,qr_age_s=11),11)
    check("brief raw QR rollback is debounced as protected",flap.stage=="logging_in" and flap.reason=="checking" and not flap.qr_visible,str(flap))
    again=rb.observe(sample(),15)
    check("persistent rollback explains failure instead of re-showing QR",again.stage=="attention" and again.reason=="login_rolled_back" and not again.qr_visible,str(again))
    fresh=rb.observe(sample(qr_key="qr-B",qr_generation=2,qr_age_s=0),16)
    check("explicit fresh code starts a new visible attempt",fresh.stage=="qr_ready" and fresh.qr_visible and rb.reason=="",str(fresh))

    # Controller executes only the one action authorized by the snapshot.
    test_tmp=tempfile.TemporaryDirectory()
    qqlogin._events_path=lambda: Path(test_tmp.name)/"events.jsonl"
    qqlogin._session_path=lambda: Path(test_tmp.name)/"login_session.json"
    qqlogin._LEDGER=QrLedger();qqlogin._FSM=LoginFSM(qr_ttl=90,core_grace_s=25)
    qqlogin._ACTION.update(recovering=False,starting=False,last_refresh_try=0,refresh_failures=0,last_error="",action="")
    calls=[]
    def st_recover(now):return {"session":{"stage":"onebot_starting","reason":"interface_stuck","auto_recovery_used":False}}
    r=qqlogin.controller_tick(now=1000,status_func=st_recover,recover_func=lambda:(calls.append("recover") or {"ok":True,"onebot_online":True}))
    check("controller invokes one recovery",r["action"]=="recover_interface" and calls==["recover"] and qqlogin._FSM.auto_recovery_used,str(r))
    calls.clear();r2=qqlogin.controller_tick(now=1001,status_func=st_recover,recover_func=lambda:(calls.append("recover") or {"ok":True}))
    check("controller never repeats recovery for same attempt",r2["action"]=="" and not calls,str(r2))
    qqlogin._FSM=LoginFSM();qqlogin._FSM.stage="scanned";qqlogin._LEDGER=QrLedger()
    blocked=qqlogin.refresh_qrcode()
    check("manual refresh API cannot abort scanned login",blocked.get("protected") is True and blocked.get("ok") is False,str(blocked))
    r=qqlogin.controller_tick(now=2000,status_func=lambda now:{"session":{"stage":"qr_expired","reason":"ttl"}},
                              refresh_func=lambda:(calls.append("refresh") or {"ok":True}))
    check("expired QR authorizes refresh",r["action"]=="refresh_qr" and calls==["refresh"],str((r,calls,qqlogin._ACTION)))
    old_events=qqlogin._events_path
    with tempfile.TemporaryDirectory() as td:
        ep=Path(td)/"events.jsonl";qqlogin._events_path=lambda:ep;qqlogin._EVENTS.clear()
        qqlogin._append_event({"ts":1,"stage":"a","message":"one"});qqlogin._append_event({"ts":2,"stage":"b","message":"two"})
        lines=[x for x in ep.read_text(encoding="utf-8").splitlines() if x]
    qqlogin._events_path=old_events
    check("login event trail appends instead of overwriting",len(lines)==2 and '\"stage\":\"a\"' in lines[0] and '\"stage\":\"b\"' in lines[1],str(lines))
    old_cache=qqlogin._cache_qr;old_render=qqlogin._render_text
    qqlogin._cache_qr=lambda:("old-cache-image","cache-key",120);qqlogin._render_text=lambda text:"rendered:"+text
    gap=qqlogin._qr_pick_live({},True);new=qqlogin._qr_pick_live({"qrcodeurl":"fresh"},True)
    qqlogin._cache_qr=old_cache;qqlogin._render_text=old_render
    check("online refresh gap never falls back to old cache as a new QR",gap==("","","",0) and new[0]=="rendered:fresh",str((gap,new)))
    # Desktop QQ conflict may still come with a qrcodeurl. It is terminal even
    # while the raw QR looks fresh, and must never drive another refresh.
    cf=LoginFSM();cs=cf.observe(sample(account_conflict=True,qr_key="conflict-qr",qr_age_s=0),3000)
    check("account conflict wins even when raw QR is present",cs.stage=="attention" and cs.reason=="account_conflict" and not cs.qr_visible and not cs.refresh_allowed,str(cs))
    qqlogin._FSM=cf;qqlogin._LEDGER=QrLedger();blocked_conflict=qqlogin.refresh_qrcode()
    check("conflict blocks refresh loop",blocked_conflict.get("conflict") is True and blocked_conflict.get("ok") is False,str(blocked_conflict))
    transient_f=LoginFSM(core_grace_s=28);now0=time.time()
    transient_f.observe(sample(raw_phase="ready",webui_is_login=True,qr_age_s=3),now0-5)
    qqlogin._FSM=transient_f;qqlogin._ACTION["recovering"]=False
    early=qqlogin.recover("",auto=False)
    check("stale frontend cannot restart during OneBot grace",early.get("transient") is True and early.get("ok") is False and 1<=early.get("retry_after_s",0)<=23,str(early))
    qqlogin._ACTION["recovering"]=True;busy=qqlogin.recover("",auto=False);qqlogin._ACTION["recovering"]=False
    check("concurrent recovery is refused",busy.get("busy") is True and busy.get("ok") is False,str(busy))
    print(f"\n{passed} passed, {len(failed)} failed")
    return 1 if failed else 0

if __name__=="__main__":raise SystemExit(main())
