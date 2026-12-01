"""
PBX Routing Collector  -  SY Communications
--------------------------------------------
Logs into a Grandstream UCM / GCC phone system using its HTTPS API and saves
all the call-routing settings into ONE file (.json). Upload that file to the
Call Routing Outline app to get the customer-friendly outline and PDF.

It only READS settings. It never changes anything on the phone system.

Needs: Python 3.8+ (nothing else to install).
Run:   double-click "Run collector.bat"  (or:  python pbx_collector.py)
"""

import getpass
import hashlib
import json
import os
import ssl
import sys
import urllib.request
from datetime import datetime

VERSION = "1.1"


class PBX:
    def __init__(self, host, port, user, password, path="/api"):
        self.url = f"https://{host}:{port}{path}"
        self.user = user
        self.password = password
        self.cookie = None
        # Phone systems use their own (self-signed) certificate, so we don't
        # check it against public certificate authorities.
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE

    def _post(self, request, timeout=30):
        body = json.dumps({"request": request}).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=body,
            headers={"Content-Type": "application/json;charset=UTF-8"})
        with urllib.request.urlopen(req, context=self.ctx, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))

    def login(self):
        ch = self._post({"action": "challenge", "user": self.user, "version": "1.0"})
        if ch.get("status") != 0:
            raise RuntimeError(f"Challenge refused (status {ch.get('status')}). "
                               "Check the API is enabled and this IP is allowlisted.")
        challenge = ch["response"]["challenge"]
        token = hashlib.md5((challenge + self.password).encode()).hexdigest()
        lg = self._post({"action": "login", "user": self.user, "token": token})
        if lg.get("status") != 0:
            raise RuntimeError(f"Login refused (status {lg.get('status')}). "
                               "Check the API username and password.")
        self.cookie = lg["response"]["cookie"]

    def call(self, action, **params):
        req = {"action": action, "cookie": self.cookie}
        req.update(params)
        try:
            res = self._post(req)
        except Exception as e:  # keep going, record the problem
            return {"status": "error", "error": str(e)}
        return res

    def logout(self):
        try:
            self._post({"action": "logout", "cookie": self.cookie})
        except Exception:
            pass


def connect(host, port, user, password, say=print):
    """Find where the API answers. UCM boxes use /api; GCC boxes put the phone
    system under /ucm/, so its API is /ucm/api. Port is 8089 or the web port (443)."""
    ports = [port] if port else ["8089", "443"]
    last = None
    for p in ports:
        for path in ("/api", "/ucm/api"):
            pbx = PBX(host, p, user, password, path)
            try:
                ch = pbx._post({"action": "challenge", "user": user, "version": "1.0"}, timeout=8)
            except Exception as e:
                last = e
                continue
            if ch.get("status") == 0:
                say(f"  Found the API at port {p}{path}")
                pbx.login()
                return pbx
            last = RuntimeError(f"Challenge refused (status {ch.get('status')}). "
                                "Check the API is enabled, the username is right and this IP is allowlisted.")
    raise last or RuntimeError("Could not reach the phone system.")


def ok(res):
    return isinstance(res, dict) and res.get("status") == 0


def resp(res):
    return (res or {}).get("response") or {}


def paged(pbx, action, key, **params):
    """Fetch every page of a list action."""
    rows, page, log = [], 1, []
    while True:
        res = pbx.call(action, page=page, item_num=100, sord="asc", **params)
        log.append(res.get("status"))
        if not ok(res):
            return rows, res
        r = resp(res)
        rows.extend(r.get(key) or [])
        total = int(r.get("total_page") or 1)
        if page >= total:
            return rows, res
        page += 1


def collect(pbx, say=print):
    out = {"collector_version": VERSION,
           "collected_at": datetime.now().isoformat(timespec="seconds"),
           "errors": {}}

    def note(name, res):
        if not ok(res):
            out["errors"][name] = res.get("status") if isinstance(res, dict) else str(res)

    say("  - system info")
    res = pbx.call("getSystemStatus")  # optional, not every firmware allows it
    out["system"] = resp(res)

    say("  - trunks")
    trunks, res = paged(pbx, "listVoIPTrunk", "voip_trunk", sidx="trunk_index")
    note("listVoIPTrunk", res); out["trunks"] = trunks

    say("  - extensions")
    accts, res = paged(pbx, "listAccount", "account", sidx="extension",
                       options="extension,fullname,account_type")
    note("listAccount", res); out["accounts"] = accts

    say("  - office hours & holidays")
    res = pbx.call("listTimeConditionOfficeTime"); note("listTimeConditionOfficeTime", res)
    out["office_time"] = resp(res).get("time_conditions_officetime", [])
    res = pbx.call("listTimeConditionHoliday"); note("listTimeConditionHoliday", res)
    out["holidays"] = resp(res).get("time_conditions_holiday", [])

    say("  - inbound routes")
    routes = []
    for t in trunks or [{"trunk_index": 1}]:
        rows, res = paged(pbx, "listInboundRoute", "inbound_route",
                          trunk_index=t.get("trunk_index"), sidx="inbound_rt_index")
        note(f"listInboundRoute:{t.get('trunk_index')}", res)
        for row in rows:
            idx = row.get("inbound_rt_index")
            d = pbx.call("getInboundRoute", inbound_route=idx)
            note(f"getInboundRoute:{idx}", d)
            tc = pbx.call("listInboundTimeCondition", inbound_route=idx,
                          page=1, item_num=100, sidx="sequence", sord="asc")
            note(f"listInboundTimeCondition:{idx}", tc)
            routes.append({"list": row,
                           "detail": resp(d),
                           "time_conditions": resp(tc).get("time_condition", []),
                           "trunk_name": t.get("trunk_name", "")})
    out["inbound_routes"] = routes

    say("  - ring groups")
    rgs, res = paged(pbx, "listRinggroup", "ringgroup", sidx="extension")
    note("listRinggroup", res)
    full = []
    for g in rgs:
        d = pbx.call("getRinggroup", ringgroup=g.get("extension"))
        note(f"getRinggroup:{g.get('extension')}", d)
        full.append(resp(d).get("ringgroup") or g)
    out["ring_groups"] = full

    say("  - voicemail groups")
    vms, res = paged(pbx, "listVMgroup", "vmgroup", sidx="extension")
    note("listVMgroup", res); out["vm_groups"] = vms

    say("  - IVR menus")
    ivrs, res = paged(pbx, "listIVR", "ivr", sidx="extension")
    note("listIVR", res)
    full = []
    for i in ivrs:
        d = pbx.call("getIVR", ivr=i.get("ivr_id"))
        note(f"getIVR:{i.get('ivr_id')}", d)
        r = resp(d)
        full.append({"ivr": r.get("ivr") or i, "members": r.get("members", [])})
    out["ivrs"] = full

    say("  - call queues")
    qs, res = paged(pbx, "listQueue", "queue", sidx="extension")
    note("listQueue", res)
    full = []
    for q in qs:
        d = pbx.call("getQueue", queue=q.get("extension"))
        note(f"getQueue:{q.get('extension')}", d)
        full.append(resp(d).get("queue") or q)
    out["queues"] = full
    return out


def main():
    print("\n  PBX Routing Collector (read-only)  -  SY Communications\n")
    host = input("  Phone system address (IP or hostname): ").strip()
    host = host.replace("https://", "").replace("http://", "").split("/")[0]
    if ":" in host:
        host, port = host.split(":", 1)
    else:
        port = input("  Port (just press Enter to find it automatically): ").strip()
    customer = input("  Customer name (for the file name): ").strip() or "customer"
    user = input("  API username: ").strip()
    password = getpass.getpass("  API password (hidden as you type): ")

    print("\n  Logging in...")
    try:
        pbx = connect(host, port, user, password)
    except Exception as e:
        print(f"\n  Could not log in: {e}")
        print("  Tip: after several failed logins the system blocks this IP for a while.")
        input("\n  Press Enter to close.")
        sys.exit(1)

    print("  Collecting settings:")
    try:
        data = collect(pbx)
    finally:
        pbx.logout()
    data["customer"] = customer
    data["host"] = host

    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in customer)
    fname = f"{safe}_routing_{datetime.now():%Y-%m-%d_%H%M}.json"
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, fname)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)

    print(f"\n  Done: {len(data['inbound_routes'])} inbound routes, "
          f"{len(data['ring_groups'])} ring groups, {len(data['ivrs'])} IVRs.")
    if data["errors"]:
        print(f"  Note: {len(data['errors'])} item(s) could not be read - "
              "the app will list them.")
    print(f"\n  Saved: {path}")
    print("  Upload this file to the Call Routing Outline app.")
    input("\n  Press Enter to close.")


if __name__ == "__main__":
    main()
