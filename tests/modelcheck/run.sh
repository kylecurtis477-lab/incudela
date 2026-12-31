#!/bin/bash
# Phase 3 item 5: built-in model checking in cuditor verify --model-check
cd "$(dirname "$0")/../.." || exit 1
T=$(mktemp -d); fail=0
ok() { echo "PASS $1"; }; no() { echo "FAIL $1"; fail=1; }

# 1. Built-in corrected kernel-locks and tcp-state models pass
./cuditor verify --model-check > $T/builtin.json && python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
assert r["cud_verify"] == 1 and r["model_check"] == 1 and r["ok"] is True
assert len(r["models"]) == 2
assert r["models"][0]["model"] == "builtin:kernel-locks" and r["models"][0]["status"] == "ok" and r["models"][0]["states_explored"] > 100
assert r["models"][1]["model"] == "builtin:tcp-state" and r["models"][1]["status"] == "ok" and r["models"][1]["states_explored"] == 7
' $T/builtin.json && ok modelcheck-builtin || { no modelcheck-builtin; cat $T/builtin.json; }

# 2. Broken lock order fails with deadlock counterexample trace
./cuditor verify --model-check tests/modelcheck/broken_lock_order.mc > $T/dl.json && no modelcheck-broken-lock-order || python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
m = r["models"][0]
assert r["ok"] is False and m["status"] == "fail"
assert "deadlock" in m["violation"]
assert len(m["trace"]) >= 3 and any("DEADLOCK" in s for s in m["trace"])
' $T/dl.json && ok modelcheck-broken-lock-order || { no modelcheck-broken-lock-order; cat $T/dl.json; }

# 3. Broken mutual exclusion fails with counterexample trace
./cuditor verify --model-check tests/modelcheck/broken_mutex.mc > $T/mx.json && no modelcheck-broken-mutex || python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
m = r["models"][0]
assert r["ok"] is False and m["status"] == "fail"
assert "mutual exclusion" in m["violation"] and len(m["trace"]) >= 4
' $T/mx.json && ok modelcheck-broken-mutex || { no modelcheck-broken-mutex; cat $T/mx.json; }

# 4. Corrected lock model passes
./cuditor verify --model-check tests/modelcheck/good_locks.mc > $T/gl.json && python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
assert r["ok"] is True and r["models"][0]["status"] == "ok"
' $T/gl.json && ok modelcheck-good-locks || { no modelcheck-good-locks; cat $T/gl.json; }

# 5. Invalid TCP transition (TS_TW -> TS_EST) fails with counterexample trace
./cuditor verify --model-check tests/modelcheck/broken_tcp_transition.mc > $T/bt.json && no modelcheck-broken-tcp-transition || python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
m = r["models"][0]
assert r["ok"] is False and m["status"] == "fail"
assert "invalid TCP transition" in m["violation"]
assert len(m["trace"]) == 4 and "TS_TW --recv_syn--> TS_EST" in m["trace"][-1]
' $T/bt.json && ok modelcheck-broken-tcp-transition || { no modelcheck-broken-tcp-transition; cat $T/bt.json; }

# 6. Invalid TCP payload transfer before TS_EST fails with counterexample trace
./cuditor verify --model-check tests/modelcheck/broken_tcp_data.mc > $T/bd.json && no modelcheck-broken-tcp-data || python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
m = r["models"][0]
assert r["ok"] is False and m["status"] == "fail"
assert "TS_SYN --send_data--> TS_SYN" in m["violation"] and len(m["trace"]) == 2
' $T/bd.json && ok modelcheck-broken-tcp-data || { no modelcheck-broken-tcp-data; cat $T/bd.json; }

# 7. TCP TCB leak (cannot return to CLOSED) fails with counterexample trace
./cuditor verify --model-check tests/modelcheck/broken_tcp_leak.mc > $T/bl.json && no modelcheck-broken-tcp-leak || python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
m = r["models"][0]
assert r["ok"] is False and m["status"] == "fail"
assert "TCB leak" in m["violation"] and len(m["trace"]) == 4
' $T/bl.json && ok modelcheck-broken-tcp-leak || { no modelcheck-broken-tcp-leak; cat $T/bl.json; }

# 8. Corrected TCP model passes
./cuditor verify --model-check tests/modelcheck/good_tcp.mc > $T/gt.json && python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
assert r["ok"] is True and r["models"][0]["status"] == "ok" and r["models"][0]["states_explored"] == 7
' $T/gt.json && ok modelcheck-good-tcp || { no modelcheck-good-tcp; cat $T/gt.json; }

# 9. cud_verify.cud matches cud_verify.sh on --model-check
build/cud_verify --model-check > $T/v1; r1=$?
tools/cud_verify.sh --model-check > $T/v2; r2=$?
[ $r1 = $r2 ] && cmp -s $T/v1 $T/v2 && ok modelcheck-verify-matches-sh || no modelcheck-verify-matches-sh

# 10. Unknown op fails cleanly instead of silently becoming a no-op
./cuditor verify --model-check tests/modelcheck/broken_unknown_op.mc > $T/uo.json && no modelcheck-unknown-op || python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
m = r["models"][0]
assert r["ok"] is False and m["status"] == "fail" and "unknown thread op" in m["violation"]
' $T/uo.json && ok modelcheck-unknown-op || { no modelcheck-unknown-op; cat $T/uo.json; }

# 11. Critical section leak fails with violation
./cuditor verify --model-check tests/modelcheck/broken_cs_leak.mc > $T/cl.json && no modelcheck-cs-leak || python3 -c '
import json, sys
r = json.load(open(sys.argv[1]))
m = r["models"][0]
assert r["ok"] is False and m["status"] == "fail" and "critical section leak" in m["violation"]
' $T/cl.json && ok modelcheck-cs-leak || { no modelcheck-cs-leak; cat $T/cl.json; }

rm -rf $T; exit $fail
