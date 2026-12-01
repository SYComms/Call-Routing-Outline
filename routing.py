"""Turns a collector export (.json) into a customer-friendly routing model."""

DAYS = [("mon", "Monday"), ("tue", "Tuesday"), ("wed", "Wednesday"), ("thu", "Thursday"),
        ("fri", "Friday"), ("sat", "Saturday"), ("sun", "Sunday")]
DEST_FIELDS = ["account", "voicemail", "conference", "vmgroup", "ivr", "ringgroup", "queue",
               "paginggroup", "fax", "disa", "directory", "external_number", "callback",
               "announcement", "multimedia_conference"]
TIMETYPE = {1: "Office hours", 2: "Outside office hours", 3: "Holidays",
            4: "Outside holidays", 5: "Outside office hours or holidays", 8: "Office hours and not a holiday"}


def tidy(name):
    return " ".join(str(name or "").replace("_", " ").split())


def hhmm(h, m):
    try:
        return f"{int(h):02d}:{int(m):02d}"
    except (TypeError, ValueError):
        return ""


def fmt_number(pattern):
    """'_01244313900' -> '01244 313900' (UK spacing; wildcard patterns are kept as they are)."""
    p = str(pattern or "").lstrip("_")
    if not (p.isdigit() and len(p) == 11 and p.startswith("0")):
        return p
    if p.startswith("02"):
        return f"{p[:3]} {p[3:7]} {p[7:]}"
    if p.startswith("011") or (p.startswith("01") and p[3] == "1"):
        return f"{p[:4]} {p[4:7]} {p[7:]}"
    if p.startswith(("03", "08", "09")):
        return f"{p[:4]} {p[4:7]} {p[7:]}"
    return f"{p[:5]} {p[5:]}"


def day_list(week_day):
    w = str(week_day or "*")
    if w in ("*", ""):
        return [d for d, _ in DAYS]
    return [d for d in w.replace(",", "&").split("&") if d]


def day_label(days):
    order = [d for d, _ in DAYS]
    days = sorted(set(days), key=order.index)
    if not days:
        return ""
    if len(days) == 7:
        return "Every day"
    idx = [order.index(d) for d in days]
    short = {d: n[:3] for d, n in DAYS}
    if idx == list(range(idx[0], idx[-1] + 1)) and len(days) > 2:
        return f"{short[days[0]]} – {short[days[-1]]}"
    if len(days) == 1:
        return dict(DAYS)[days[0]]
    return ", ".join(short[d] for d in days)


class Model:
    def __init__(self, data, overrides=None, ivr_modes=None):
        self.d = data
        self.over = overrides or {}
        # ivr system name -> {"mode": "Auto" | "Menu with options" | "Recorded message", "text": "..."}
        self.ivr_modes = ivr_modes or {}
        self.rg = {str(g.get("extension")): g for g in data.get("ring_groups", [])}
        self.vm = {str(g.get("extension")): g for g in data.get("vm_groups", [])}
        self.ivr = {}
        for i in data.get("ivrs", []):
            self.ivr[str(i["ivr"].get("extension"))] = i
            if i["ivr"].get("ivr_id"):
                self.ivr[str(i["ivr"]["ivr_id"])] = i
        self.q = {str(q.get("extension")): q for q in data.get("queues", [])}
        self.acc = {str(a.get("extension")): a for a in data.get("accounts", [])}
        self.issues = []
        self.days_unknown = False
        self.used = set()  # (kind, system name) of everything the outline mentions

    # ---------- names ----------
    def name(self, sysname, kind):
        self.used.add((kind, sysname))
        return self.over.get(f"{kind}|{sysname}") or tidy(sysname)

    def person(self, ext):
        a = self.acc.get(str(ext))
        return (a or {}).get("fullname") or f"Extension {ext}"

    def label_of(self, typ, val):
        val = str(val or "")
        if typ == "ringgroup" and val in self.rg:
            return self.name(self.rg[val].get("ringgroup_name"), "Ring group")
        if typ == "vmgroup" and val in self.vm:
            return self.name(self.vm[val].get("vmgroup_name"), "Voicemail group")
        if typ == "ivr" and val in self.ivr:
            return self.name(self.ivr[val]["ivr"].get("ivr_name"), "Menu (IVR)")
        if typ == "queue" and val in self.q:
            return self.name(self.q[val].get("queue_name"), "Queue")
        if typ == "account":
            return self.person(val)
        if typ == "voicemail":
            return "Voicemail – " + (self.name(self.rg[val].get("ringgroup_name"), "Ring group") if val in self.rg else self.person(val))
        if typ == "external_number":
            return f"Forward to {val}"
        if typ in ("hangup", "member_hangup"):
            return "Call ends"
        if typ == "prompt":
            return f"Plays the '{tidy(val)}' message, then the call ends"
        if typ == "ivr" and val not in self.ivr:
            return f"Menu {val}"
        return tidy(typ).capitalize() + (f" {val}" if val else "")

    @staticmethod
    def is_message_only(i):
        """An IVR used just to play a greeting: no key leads anywhere, and no answer / a wrong key ends the call.
        (Dial-by-extension is often left switched on by default, so it doesn't count as a real option.)"""
        for m in i.get("members", []):
            ev = m.get("keypress_event", "")
            if ev not in ("member_hangup", "member_prompt", ""):
                return False
        return True

    def ivr_table(self):
        """Every IVR this outline mentions, with what Auto would show."""
        seen, rows = set(), []
        for i in self.ivr.values():
            n = i["ivr"].get("ivr_name")
            if n in seen or ("Menu (IVR)", n) not in self.used:
                continue
            seen.add(n)
            rows.append((n, "Recorded message" if self.is_message_only(i) else "Menu with options"))
        return rows

    # ---------- destinations ----------
    @staticmethod
    def dest_of(obj, type_key="destination_type"):
        t = obj.get(type_key) or ""
        v = obj.get(t, "") if t in DEST_FIELDS else ""
        return t, str(v or "")

    def follow(self, typ, val):
        """Returns (steps, loop_label). Each step is a dict for the renderer."""
        steps, seen = [], []
        while typ:
            key = (typ, val)
            if key in seen:
                return steps, self.label_of(typ, val)
            seen.append(key)
            if typ == "ringgroup" and val in self.rg:
                g = self.rg[val]
                members = [m for m in str(g.get("members") or "").split(",") if m]
                strat = g.get("strategy", "")
                t = g.get("ringtime") or 0
                if strat == "ORDER" and len(members) > 1:
                    how, wait = "Each phone rings in turn", f"Rings each phone for {t} seconds, then moves on"
                elif strat == "ORDER":
                    how, wait = ("Rings " + self.person(members[0]) + "'s phone") if members else "No phones set", f"Rings for {t} seconds, then moves on"
                else:
                    how = "All phones ring together" if len(members) > 2 else ("Both phones ring together" if len(members) == 2 else "Rings one phone")
                    wait = f"Rings for {t} seconds, then moves on"
                if not members:
                    how = "No phones are in this group"
                if int(t or 0) <= 3 and g.get("enable_destination") != "yes" and g.get("hasvoicemail") == "yes":
                    email = g.get("email") or ""
                    steps.append({"kind": "end", "title": self.name(g.get("ringgroup_name"), "Ring group"),
                                  "sys": f"Ring group {val} · {g.get('ringgroup_name')}",
                                  "desc": "Goes straight to voicemail. Caller leaves a message"
                                          + (", which is emailed to " + " and ".join(email.split()) if email else "")})
                    return steps, None
                step = {"kind": "group", "title": self.name(g.get("ringgroup_name"), "Ring group"),
                        "sys": f"Ring group {val} · {g.get('ringgroup_name')}", "desc": how,
                        "people": [(m, self.person(m)) for m in members], "wait": wait}
                steps.append(step)
                if g.get("enable_destination") == "yes":
                    typ = g.get("destination_type") or ""
                    val = str(g.get("vm_extension") if typ == "voicemail" else g.get(typ, "") or "")
                    continue
                if g.get("hasvoicemail") == "yes":
                    typ, val = "voicemail", val
                    continue
                steps[-1]["wait"] = f"Rings for {t} seconds, then the call ends"
                return steps, None
            if typ == "voicemail":
                g = self.rg.get(val)
                own = bool(steps) and steps[-1].get("sys", "").startswith(f"Ring group {val} ")
                email = (g or {}).get("email") or ""
                desc = "Caller leaves a message"
                if email:
                    desc += ", which is emailed to " + " and ".join(email.split())
                title = "Voicemail" if own else self.label_of("voicemail", val)
                sysn = f"Voicemail box {val}" + (f" · {g.get('ringgroup_name')}" if g and not own else "")
                steps.append({"kind": "end", "title": title, "sys": sysn, "desc": desc})
                return steps, None
            if typ == "vmgroup":
                g = self.vm.get(val, {})
                email = g.get("email") or ""
                desc = "Caller leaves a message" + (", which is emailed to " + " and ".join(email.split()) if email
                                                    else ". No email address is set, so it is only kept on the phone system")
                if not email:
                    self.issues.append(f"Voicemail group {g.get('vmgroup_name', val)} ({val}) has no email address. "
                                       "Messages are only kept on the phone system.")
                steps.append({"kind": "end", "title": self.label_of(typ, val),
                              "sys": f"Voicemail group {val} · {g.get('vmgroup_name', '?')}", "desc": desc})
                return steps, None
            if typ == "ivr" and val in self.ivr:
                i = self.ivr[val]
                iname = i["ivr"].get("ivr_name")
                choice = self.ivr_modes.get(iname, {})
                mode = choice.get("mode") or "Auto"
                if mode == "Recorded message" or (mode == "Auto" and self.is_message_only(i)):
                    text = str(choice.get("text") or "").strip()
                    desc = (f'Caller hears: "{text.rstrip()}" Then the call ends.' if text
                            else "Caller hears a recorded message, then the call ends.")
                    steps.append({"kind": "end", "title": self.name(iname, "Menu (IVR)"),
                                  "sys": f"Recorded message (IVR {i['ivr'].get('extension')} · {iname})", "desc": desc})
                    return steps, None
                menu = []
                self._depth = getattr(self, "_depth", 0) + 1
                try:
                    for m in sorted(i["members"], key=lambda m: ("0123456789*#it".find(str(m.get("keypress"))) % 99)):
                        ev = m.get("keypress_event", "")
                        t2 = ev.replace("member_", "")
                        tv = str(m.get(ev, "") or "")
                        target = self.label_of(t2, tv)
                        k = m.get("keypress")
                        if k == "t":
                            menu.append({"key": "—", "label": f"No choice made: {target[0].lower() + target[1:]}"})
                        elif k == "i":
                            if t2 != "hangup":
                                menu.append({"key": "✕", "label": f"Wrong key: {target[0].lower() + target[1:]}"})
                        else:
                            item = {"key": k, "label": target}
                            # follow the option through, like a route (two menus deep at most)
                            if t2 in ("vmgroup", "ringgroup", "queue", "account", "voicemail", "external_number") or \
                                    (t2 == "ivr" and tv in self.ivr and tv != val and self._depth < 3):
                                sub, loop = self.follow(t2, tv)
                                item["steps"], item["loop"] = sub, loop
                            menu.append(item)
                finally:
                    self._depth -= 1
                steps.append({"kind": "ivr", "title": self.name(i["ivr"].get("ivr_name"), "Menu (IVR)"),
                              "sys": f"IVR {val} · {i['ivr'].get('ivr_name')}",
                              "desc": "Caller hears a recorded menu and chooses an option.", "menu": menu})
                return steps, None
            if typ == "queue" and val in self.q:
                q = self.q[val]
                members = [m for m in str(q.get("members") or "").split(",") if m]
                steps.append({"kind": "group", "title": self.name(q.get("queue_name"), "Queue"),
                              "sys": f"Call queue {val} · {q.get('queue_name')}",
                              "desc": "Callers wait in a queue for the next free person",
                              "people": [(m, self.person(m)) for m in members],
                              "wait": f"Maximum wait {q.get('queue_timeout') or '—'} seconds"})
                return steps, None
            if typ == "account":
                steps.append({"kind": "end", "title": self.person(val), "sys": f"Extension {val}",
                              "desc": "Rings this person's phone"})
                return steps, None
            if typ == "external_number":
                steps.append({"kind": "end", "title": f"Forwarded to {val}", "sys": "External number",
                              "desc": "The call is passed to an outside number"})
                return steps, None
            if typ in ("hangup", ""):
                steps.append({"kind": "end", "title": "Call ends", "sys": "", "desc": "The caller is disconnected"})
                return steps, None
            steps.append({"kind": "end", "title": self.label_of(typ, val), "sys": f"{typ} {val}".strip(),
                          "desc": "Not found in the export" if val else ""})
            self.issues.append(f"A destination ({typ} {val}) could not be found in the export.")
            return steps, None
        return steps, None

    # ---------- inbound routes ----------
    def expand_tc(self, tc):
        """List of (days, start, end, extra) blocks for one time condition."""
        tt = int(tc.get("timetype") or 0)
        extra = ""
        if str(tc.get("month", "*")) not in ("*", "") or str(tc.get("day", "*")) not in ("*", ""):
            extra = f" (only {tc.get('day')} {tc.get('month')})".replace("*", "")
        if tt == 6 or (tt == 0 and tc.get("start_hour") not in (None, "")):
            if "week_day" not in tc:
                self.days_unknown = True
                return [(["?"], hhmm(tc.get("start_hour"), tc.get("start_min")),
                         hhmm(tc.get("end_hour"), tc.get("end_min")), "")]
            return [(day_list(tc.get("week_day")), hhmm(tc.get("start_hour"), tc.get("start_min")),
                     hhmm(tc.get("end_hour"), tc.get("end_min")), extra)]
        if tt in (1, 8):
            return [(day_list(o.get("week_day")), hhmm(o.get("start_hour"), o.get("start_min")),
                     hhmm(o.get("end_hour"), o.get("end_min")), "") for o in self.d.get("office_time", [])]
        return []

    def routes(self, only=None):
        """only: set of route system names to include (for one tenant on a shared system)."""
        out = []
        for r in self.d.get("inbound_routes", []):
            lst, det = r.get("list", {}), r.get("detail", {})
            info = det.get("inbound_routes") or {}
            name = info.get("inbound_rt_name") or lst.get("inbound_rt_name") or "Route"
            if only is not None and name not in only:
                continue
            if info.get("enable_inbound_muti_mode") == "yes" or info.get("en_multi_mode") == "yes":
                self.issues.append(f"{tidy(name)} uses switchable inbound modes (changed with a feature code). "
                                   "The outline shows the normal mode only.")
            nums = [fmt_number(x.get("did_pattern_match")) for x in (det.get("did_pattern_match") or [])]
            if not nums:
                nums = [fmt_number(x.get("did_pattern_match") if isinstance(x, dict) else x)
                        for x in (lst.get("did_pattern_match_list") or [])]
            tcs = r.get("time_conditions") or [m for m in (lst.get("members") or []) if str(m.get("tc", "0")) != "0"]
            default = self.dest_of(info) if info else next(
                (self.dest_of(m) for m in (lst.get("members") or []) if str(m.get("tc", "0")) == "0"), ("", ""))
            # opening hours per day
            hours = {d: [] for d, _ in DAYS}
            hours["?"] = []
            by_dest, special = {}, []
            for tc in tcs:
                dest = self.dest_of(tc)
                blocks = self.expand_tc(tc)
                tt = int(tc.get("timetype") or 0)
                if not blocks:
                    special.append((TIMETYPE.get(tt, f"Time rule {tt}"), dest))
                    continue
                for days, a, b, extra in blocks:
                    for d in days:
                        hours[d].append(f"{a} – {b}{extra}")
                    by_dest.setdefault(dest, []).append((days, a, b))
            for d in hours:
                hours[d] = ["Open 24 hours" if h in ("00:00 – 23:59", "00:00 – 00:00") else h for h in hours[d]]
            by_time = {}
            for d, _ in DAYS:
                if hours[d]:
                    by_time.setdefault(" · ".join(hours[d]), []).append(d)
            cover_hours = [f"{day_label(ds) if len(ds) > 1 else dict(DAYS)[ds[0]]} {t}" for t, ds in by_time.items()]
            if hours["?"]:
                cover_hours = [" · ".join(hours["?"])]
            # compress identical days into rows like the original outline
            rows = []
            for d, n in DAYS:
                v = " · ".join(hours[d]) or "Closed"
                if rows and rows[-1][2] == v and rows[-1][1] == DAYS[[x for x, _ in DAYS].index(d) - 1][0]:
                    rows[-1] = (rows[-1][0] + [d], d, v)
                else:
                    rows.append(([d], d, v))
            hour_tiles = [(day_label(r_[0]) if len(r_[0]) > 1 else dict(DAYS)[r_[0][0]], r_[2]) for r_ in rows]
            if hours["?"]:
                hour_tiles = [("Opening times (days not in this export)", " · ".join(hours["?"]))]
            flows = []
            many = len(by_dest) > 1
            for dest, blocks in by_dest.items():
                lab = "During opening hours"
                if many:
                    lab = "; ".join(f"{day_label(b[0]) if b[0] != ['?'] else ''} {b[1]}–{b[2]}".strip() for b in blocks)
                steps, loop = self.follow(*dest)
                flows.append({"label": lab, "closed": False, "steps": steps, "loop": loop})
            for lab, dest in special:
                steps, loop = self.follow(*dest)
                flows.append({"label": lab, "closed": False, "steps": steps, "loop": loop})
            steps, loop = self.follow(*default)
            flows.append({"label": "When closed" if (by_dest or special) else "All the time",
                          "closed": bool(by_dest or special), "steps": steps, "loop": loop})
            out.append({"name": self.name(name, "Number"), "sys": name, "numbers": nums,
                        "hours": hour_tiles if (by_dest or special) else [("Every day", "Open 24 hours")],
                        "flows": flows, "cover_hours": cover_hours if (by_dest or special) else ["Open 24 hours, every day"],
                        "open_first": flows[0]["steps"][0]["title"] if flows and flows[0]["steps"] else "—",
                        "closed_first": flows[-1]["steps"][0]["title"] if flows[-1]["steps"] else "—",
                        "weekday": next((t for l, t in hour_tiles if "Mon" in l or l == "Monday" or l == "Every day"), "")})
        return out

    # ---------- things worth checking (for SY Comms, not the customer) ----------
    def checks(self, routes):
        notes = list(self.issues)
        seen_loops = set()
        for r in routes:
            for f in r["flows"]:
                if f["loop"]:
                    names = tuple(sorted({s["title"] for s in f["steps"] if s["kind"] == "group"}))
                    if names not in seen_loops:
                        seen_loops.add(names)
                        notes.append(f"Loop: {' → '.join(s['title'] for s in f['steps'] if s['kind']=='group')} → back to "
                                     f"{f['loop']}. Calls never reach voicemail (seen on {r['name']}).")
                if f["closed"]:
                    for s in f["steps"]:
                        if s["kind"] == "group" and s.get("people"):
                            who = ", ".join(p for _, p in s["people"][:4])
                            notes.append(f"{r['name']}: out of hours, calls still ring {who} ({s['title']}).")
                for s in f["steps"]:
                    if s["kind"] == "group" and not s.get("people"):
                        notes.append(f"{s['title']} has no phones in it.")
                    if s["kind"] == "ivr":
                        if any(o["key"] == "—" and "ends" in o["label"] for o in s.get("menu", [])):
                            notes.append(f"{s['title']}: callers who don't press a key are cut off.")
        for r in routes:
            if r.get("cover_hours") == ["Every day Open 24 hours"] and r["flows"][-1]["closed"]:
                notes.append(f"{r['name']} is set 00:00–23:59 every day, so its closed route "
                             f"({r['closed_first']}) only takes calls in the last minute of each day.")
        if not self.d.get("holidays") and "listTimeConditionHoliday" not in (self.d.get("errors") or {}):
            notes.append("No holiday/bank-holiday closures are set up. Every route only follows its weekly hours.")
        errs = self.d.get("errors") or {}
        if errs:
            denied = [k.split(":")[0] for k, v in errs.items() if str(v) == "-47"]
            if denied:
                notes.append("The phone system refused some reads (no permission): " + ", ".join(sorted(set(denied)))
                             + ". The API login can't see these. Use the browser collector for a complete outline.")
            for k, v in errs.items():
                if str(v) != "-47":
                    notes.append(f"Could not read {k} (status {v}).")
        if self.days_unknown:
            notes.append("Opening days were not in this export, only the times. The browser collector includes the days.")
        if self.d.get("inbound_routes") and not self.d.get("ring_groups"):
            notes.append("No ring groups in this export, so who rings and the ring times are missing.")
        out = []
        for n in notes:
            if n not in out:
                out.append(n)
        return out

    def group_names(self):
        rows = []
        for r in self.d.get("inbound_routes", []):
            n = ((r.get("detail") or {}).get("inbound_routes") or {}).get("inbound_rt_name") or r.get("list", {}).get("inbound_rt_name")
            rows.append(("Number", n))
        rows += [("Ring group", g.get("ringgroup_name")) for g in self.rg.values()]
        rows += [("Voicemail group", g.get("vmgroup_name")) for g in self.vm.values()]
        rows += [("Menu (IVR)", i["ivr"].get("ivr_name")) for i in self.ivr.values()]
        rows += [("Queue", q.get("queue_name")) for q in self.q.values()]
        return [(t, n) for t, n in rows if n]
