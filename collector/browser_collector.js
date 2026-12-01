/* PBX Routing Collector - browser version (SY Communications)
   Run while logged into a Grandstream UCM / GCC web page. Read-only.
   Uses the logged-in web session, so it sees everything the web pages see,
   then downloads <customer>_routing_<date>.json for the Call Routing Outline app. */
(async () => {
  const VERSION = "2.0-browser";
  const base = location.pathname.startsWith("/ucm/") ? "/ucm/cgi" : "/cgi";
  const sn = localStorage.getItem("ucmSessionName") || "";
  const box = document.createElement("div");
  box.style.cssText = "position:fixed;z-index:99999;top:16px;right:16px;background:#00463c;color:#fff;" +
    "font:14px/1.45 system-ui,sans-serif;padding:14px 18px;border-radius:10px;box-shadow:0 6px 24px rgba(0,0,0,.3);max-width:340px";
  document.body.appendChild(box);
  const say = (t) => { box.textContent = "Routing collector: " + t; };

  const call = async (action, params = {}) => {
    const body = new URLSearchParams({ action, ...params });
    if (sn) body.set("session_name", sn);
    try {
      const r = await fetch(base, {
        method: "POST", credentials: "include",
        headers: { "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8" },
        body: body.toString(),
      });
      return await r.json();
    } catch (e) { return { status: "error", error: String(e) }; }
  };
  const ok = (r) => r && r.status === 0;
  const resp = (r) => (r && r.response) || {};
  const out = { collector_version: VERSION, collected_at: new Date().toISOString().slice(0, 19),
                errors: {}, host: location.hostname };
  const note = (name, r) => { if (!ok(r)) out.errors[name] = r ? r.status : "no reply"; };
  const paged = async (action, key, params = {}) => {
    let rows = [], page = 1, r;
    for (;;) {
      r = await call(action, { page, item_num: 100, sord: "asc", ...params });
      if (!ok(r)) return [rows, r];
      rows = rows.concat(resp(r)[key] || []);
      if (page >= Number(resp(r).total_page || 1)) return [rows, r];
      page++;
    }
  };

  const test = await call("listVoIPTrunk", { page: 1, item_num: 1, sidx: "trunk_index", sord: "asc" });
  if (!ok(test)) {
    say("couldn't read the phone system. Open this on a page of the phone system's web admin while logged in, then try again.");
    setTimeout(() => box.remove(), 9000);
    return;
  }
  const guess = (localStorage.getItem("ucm_device_name") || document.title.split("|")[0] || "").trim();
  const customer = prompt("Customer name (for the outline and file name):", guess) || guess || "customer";
  out.customer = customer;

  say("reading trunks and extensions...");
  let r;
  [out.trunks, r] = await paged("listVoIPTrunk", "voip_trunk", { sidx: "trunk_index" }); note("listVoIPTrunk", r);
  [out.accounts, r] = await paged("listAccount", "account", { sidx: "extension", options: "extension,fullname,account_type" }); note("listAccount", r);

  say("reading office hours and holidays...");
  r = await call("listTimeConditionOfficeTime"); note("listTimeConditionOfficeTime", r);
  out.office_time = resp(r).time_conditions_officetime || [];
  r = await call("listTimeConditionHoliday"); note("listTimeConditionHoliday", r);
  out.holidays = resp(r).time_conditions_holiday || [];

  say("reading inbound routes...");
  out.inbound_routes = [];
  for (const t of (out.trunks.length ? out.trunks : [{ trunk_index: 1 }])) {
    const [rows, rr] = await paged("listInboundRoute", "inbound_route", { trunk_index: t.trunk_index, sidx: "inbound_rt_index" });
    note("listInboundRoute:" + t.trunk_index, rr);
    for (const row of rows) {
      const idx = row.inbound_rt_index;
      const d = await call("getInboundRoute", { inbound_route: idx }); note("getInboundRoute:" + idx, d);
      const tc = await call("listInboundTimeCondition", { inbound_route: idx, page: 1, item_num: 100, sidx: "sequence", sord: "asc" });
      note("listInboundTimeCondition:" + idx, tc);
      out.inbound_routes.push({ list: row, detail: resp(d), time_conditions: resp(tc).time_condition || [], trunk_name: t.trunk_name || "" });
    }
  }

  say("reading ring groups...");
  const [rgs, r1] = await paged("listRinggroup", "ringgroup", { sidx: "extension" }); note("listRinggroup", r1);
  out.ring_groups = [];
  for (const g of rgs) {
    const d = await call("getRinggroup", { ringgroup: g.extension }); note("getRinggroup:" + g.extension, d);
    out.ring_groups.push(resp(d).ringgroup || g);
  }

  say("reading voicemail groups...");
  [out.vm_groups, r] = await paged("listVMgroup", "vmgroup", { sidx: "extension" }); note("listVMgroup", r);

  say("reading IVR menus...");
  const [ivrs, r2] = await paged("listIVR", "ivr", { sidx: "extension" }); note("listIVR", r2);
  out.ivrs = [];
  for (const i of ivrs) {
    const d = await call("getIVR", { ivr: i.ivr_id }); note("getIVR:" + i.ivr_id, d);
    out.ivrs.push({ ivr: resp(d).ivr || i, members: resp(d).members || [] });
  }

  say("reading call queues...");
  const [qs, r3] = await paged("listQueue", "queue", { sidx: "extension" }); note("listQueue", r3);
  out.queues = [];
  for (const q of qs) {
    const d = await call("getQueue", { queue: q.extension }); note("getQueue:" + q.extension, d);
    out.queues.push(resp(d).queue || q);
  }

  const safe = customer.replace(/[^A-Za-z0-9_-]+/g, "_");
  const now = new Date(), pad = (n) => String(n).padStart(2, "0");
  const fname = `${safe}_routing_${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}_${pad(now.getHours())}${pad(now.getMinutes())}.json`;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(out, null, 1)], { type: "application/json" }));
  a.download = fname;
  document.body.appendChild(a); a.click(); a.remove();
  const n = Object.keys(out.errors).length;
  say(`done - ${out.inbound_routes.length} routes, ${out.ring_groups.length} ring groups, ${out.ivrs.length} IVRs. ` +
      `Saved ${fname} to your Downloads.` + (n ? ` (${n} item(s) couldn't be read)` : ""));
  setTimeout(() => box.remove(), 12000);
})();
