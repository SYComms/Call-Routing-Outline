"""Builds the customer-facing outline as HTML (on screen) and as an A4 PDF."""
from html import escape as e
from pathlib import Path

BRANDS = {
    "SY Communications": {"short": "SY Comms", "email": "support@sycomms.co.uk", "phone": "01743 667419"},
    "SY Plus": {"short": "SY Plus", "email": "hello@syplus.co.uk", "phone": "0333 360 8280"},
    "South Wales Telecoms": {"short": "SW Telecoms", "email": "support@southwalestelecoms.co.uk", "phone": "01792 004407"},
}

FONT_DIR = Path(__file__).parent / "fonts"

CSS = """
:root{--bg:#fff;--ink:#10201c;--mute:#53635e;--line:#dfe6e3;--card:#f4f7f5;
--green:#00463c;--lime:#e6f5c8;--coral:#ff6f59;--teal:#00695a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 Inter,system-ui,sans-serif}
h1,h2,h3{font-family:"Inter Display",Inter,sans-serif;margin:0}
.band{padding:36px 5vw}
.hero{background:var(--green);color:#fff}
.brand{display:flex;justify-content:space-between;gap:12px;color:var(--lime);font-size:13px;margin-bottom:34px}
.brand b{color:#fff;font:700 15px "Inter Display",Inter,sans-serif}
.hero h1{font-size:40px;line-height:1.05;font-weight:700}
.hero p{color:var(--lime);max-width:62ch;margin:12px 0 24px;font-size:16px}
.mrow{display:flex;gap:14px;align-items:center;background:rgba(255,255,255,.07);border-radius:12px;padding:13px 16px;margin-bottom:10px;color:#fff;text-decoration:none}
.mrow>div{flex:1}.mrow>div:first-child{flex:0 0 170px}
.mname{font:700 17px "Inter Display",Inter,sans-serif}.mnum{font-size:13px;color:var(--lime)}
.stop{display:flex;align-items:center;gap:10px;font-size:14.5px}
.stop small{display:block;color:var(--lime);font-size:12.5px}
.dot{flex:none;display:inline-block;width:14px;height:14px;border-radius:50%;border:3px solid var(--lime);background:var(--green)}
.dot.c{border-color:var(--coral)}
.legend{display:flex;gap:22px;margin-top:14px;font-size:13.5px;color:var(--lime)}
.legend span{display:flex;align-items:center;gap:8px;white-space:nowrap}
.howto{display:flex;gap:18px;margin-top:30px;padding-top:22px;border-top:1px solid rgba(230,245,200,.25);color:var(--lime);font-size:13px}
.howto>div{flex:1}.howto b{display:block;color:#fff;font:600 14.5px "Inter Display",Inter,sans-serif;margin-bottom:4px}
.route{border-bottom:1px solid var(--line)}
.rhead{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:18px}
.rhead h2{font-size:30px;line-height:1.1}
.num{display:inline-block;background:var(--card);border-radius:999px;padding:5px 12px;font-size:13.5px;font-weight:600;margin-left:6px;white-space:nowrap}
.hours{display:flex;gap:10px;margin-bottom:22px}
.h{flex:1;background:var(--card);border-radius:10px;padding:10px 14px}
.h b{display:block;font-size:12.5px;color:var(--mute);font-weight:500}
.h span{font:600 17px "Inter Display",Inter,sans-serif}
.h.closed span{color:var(--coral)}
.flows{display:flex;gap:28px;align-items:flex-start}
.flow{flex:1}.flow.wide{flex:1.35}
.flow h3{font-size:17px;display:flex;align-items:center;gap:10px;margin-bottom:12px}
.flow h3 .dot{border-color:var(--teal);background:#fff}.flow.closed h3 .dot{border-color:var(--coral)}
.steps{list-style:none;margin:0;padding:0 0 0 7px;border-left:3px solid var(--teal)}
.flow.closed .steps{border-color:var(--coral)}
.steps li{position:relative;padding:0 0 13px 22px}
.steps li:before{content:"";position:absolute;left:-10px;top:5px;width:11px;height:11px;border-radius:50%;background:#fff;border:3px solid var(--teal)}
.flow.closed .steps li:before{border-color:var(--coral)}
.steps li:last-child{padding-bottom:0}
.sname{font-weight:600;font-size:16px}
.sys{display:block;color:var(--mute);font-size:12px;font-weight:400}
.sdesc{color:var(--mute);font-size:13.5px;margin:1px 0 5px}
.people{display:flex;flex-wrap:wrap}
.p{width:50%;font-size:12.5px;padding:1px 10px 1px 0;display:flex}
.p i{font-style:normal;color:var(--mute);flex:0 0 3.2em}
.flow.closed .p{width:100%}
.wait{display:block;margin-top:5px;font-size:13px;font-weight:600;color:var(--teal)}
.flow.closed .wait{color:var(--coral)}
.loop{background:var(--card);border-radius:8px;padding:8px 12px;font-size:13px;color:var(--mute)}
.opt{margin:3px 0 7px;page-break-inside:avoid}
.oline{display:flex;font-size:14px}.oline b{flex:0 0 2em;font-family:"Inter Display",Inter,sans-serif}
.osub{margin:2px 0 0 2em;padding-left:10px;border-left:2px solid var(--line);font-size:12.5px;color:var(--mute)}
.ostep{margin:2px 0}.otitle{color:var(--ink);font-weight:600}
.opeople{font-size:12px}.owait{font-size:12px;font-weight:600;color:var(--teal)}
.flow.closed .owait{color:var(--coral)}
.osub .menu{margin-top:3px}
.foot{color:var(--mute);font-size:13px}
@media(max-width:700px){.flows,.hours,.howto{flex-direction:column}.mrow{flex-wrap:wrap}.mrow>div:first-child{flex:1 0 100%}}
"""

PRINT_CSS = """
@page{size:A4;margin:0}
.band{padding:13mm 14mm}
.hero{min-height:297mm;height:297mm;overflow:hidden;display:flex;flex-direction:column;padding-top:15mm}
.hero .spacer{flex:1}
.route{page-break-inside:avoid;padding-top:10mm;padding-bottom:10mm;border-bottom:0}
.route+.route{border-top:1px solid var(--line)}
.steps li{page-break-inside:avoid}
.route.tall{page-break-inside:auto;page-break-before:always}
.hero .brand{margin-bottom:18px}.hero p{margin:8px 0 16px}
.hero .mrow{padding:9px 14px;margin-bottom:7px}
.hero .howto{margin-top:16px;padding-top:14px}
.hero.many{height:auto;min-height:297mm;overflow:visible}
.hero.many .mrow{page-break-inside:avoid}
.flows.stack{display:block}.flows.stack .flow{margin-bottom:8mm}
.flows.stack .flow.closed{page-break-inside:auto}
footer{page-break-inside:avoid}
"""


def font_faces():
    faces = [("Inter", "Inter-Regular.otf", 400), ("Inter", "Inter-Medium.otf", 500),
             ("Inter", "Inter-SemiBold.otf", 600), ("Inter Display", "InterDisplay-SemiBold.otf", 600),
             ("Inter Display", "InterDisplay-Bold.otf", 700)]
    return "".join(f'@font-face{{font-family:"{f}";src:url("{(FONT_DIR / n).as_uri()}");font-weight:{w}}}'
                   for f, n, w in faces)


def hours_summary(r):
    """Every open period for the cover, one per line, e.g. 'Mon – Wed 09:30 – 15:30'."""
    return "<br>".join(e(x).replace("Every day Open 24 hours", "Open 24 hours, every day") for x in r.get("cover_hours", [])) or "—"


def step_html(s):
    h = f'<li><div class="sname">{e(s["title"])}'
    if s.get("sys"):
        h += f' <span class="sys">{e(s["sys"])}</span>'
    h += f'</div><div class="sdesc">{e(s.get("desc", ""))}</div>'
    if s.get("people"):
        h += '<div class="people">' + "".join(
            f'<span class="p"><i>{e(str(x))}</i>{e(n)}</span>' for x, n in s["people"]) + "</div>"
    if s.get("wait"):
        h += f'<span class="wait">{e(s["wait"])} ↓</span>' if "moves on" in s["wait"] else f'<span class="wait">{e(s["wait"])}</span>'
    if s.get("menu"):
        h += '<div class="menu">' + "".join(option_html(o) for o in s["menu"]) + "</div>"
    return h + "</li>"


def option_html(o):
    h = f'<div class="opt"><div class="oline"><b>{e(o["key"])}</b><span>{e(o["label"])}</span></div>'
    if o.get("steps"):
        h += '<div class="osub">'
        for s in o["steps"]:
            t = s["title"]
            if t == o["label"]:
                sysn = s.get("sys", "")
                t = ("Voicemail" if sysn.startswith("Voicemail") else "Rings" if sysn.startswith("Ring group")
                     else "Recorded message" if sysn.startswith("Recorded") else "Menu" if sysn.startswith("IVR")
                     else "Queue" if sysn.startswith("Call queue") else t)
            h += f'<div class="ostep"><span class="otitle">→ {e(t)}:</span>'
            if s.get("desc"):
                h += f' <span class="odesc">{e(s["desc"])}</span>'
            if s.get("people"):
                h += '<div class="opeople">' + ", ".join(e(n) for _, n in s["people"]) + "</div>"
            if s.get("wait"):
                h += f'<div class="owait">{e(s["wait"])}</div>'
            if s.get("menu"):
                h += '<div class="menu">' + "".join(option_html(x) for x in s["menu"]) + "</div>"
            h += "</div>"
        if o.get("loop"):
            h += f'<div class="ostep odesc">→ back to {e(o["loop"])} (keeps cycling until answered)</div>'
        h += "</div>"
    return h + "</div>"


def weight(steps):
    """Rough number of printed lines, to decide if a route is too tall to show side by side."""
    n = 0
    for s in steps:
        n += 3 + (len(s.get("people", [])) + 1) // 2
        for o in s.get("menu", []):
            n += 1 + weight(o.get("steps", [])) * 0.8
    return n


def flow_html(f, wide):
    body = "".join(step_html(s) for s in f["steps"])
    if f["loop"]:
        body += (f'<li><div class="loop">Back to {e(f["loop"])} — the call keeps moving between these '
                 f'groups until someone answers or the caller hangs up.</div></li>')
    cls = "flow" + (" closed" if f["closed"] else "") + (" wide" if wide else "")
    return f'<div class="{cls}"><h3><i class="dot"></i>{e(f["label"])}</h3><ol class="steps">{body}</ol></div>'


def build_html(routes, customer, brand, collected_on, for_print=False):
    b = BRANDS.get(brand, BRANDS["SY Communications"])
    n = len(routes)
    mrows = "".join(
        f'<a class="mrow" href="#r{i}"><div><div class="mname">{e(r["name"])}</div>'
        f'<div class="mnum">{"<br>".join(e(x) for x in r["numbers"])}</div></div>'
        + (f'<div class="stop"><i class="dot"></i><div>{e(r["open_first"])}<small>{hours_summary(r)}</small></div></div>'
           f'<div class="stop"><i class="dot c"></i><div>{e(r["closed_first"])}<small>outside those hours</small></div></div></a>'
           if r["flows"][-1]["closed"] else
           f'<div class="stop"><i class="dot"></i><div>{e(r["open_first"])}<small>at all times</small></div></div><div></div></a>')
        for i, r in enumerate(routes))
    sections = ""
    for i, r in enumerate(routes):
        tiles = "".join(f'<div class="h{" closed" if t in ("Closed",) else ""}"><b>{e(d)}</b><span>{e(t)}</span></div>'
                        for d, t in r["hours"])
        nums = "".join(f'<span class="num">{e(x)}</span>' for x in r["numbers"])
        flows = "".join(flow_html(f, j == 0 and len(r["flows"]) > 1) for j, f in enumerate(r["flows"]))
        tall = max((weight(f["steps"]) for f in r["flows"]), default=0) > 24
        sections += (f'<section class="band route{" tall" if tall else ""}" id="r{i}"><div class="rhead"><h2>{e(r["name"])}</h2><div>{nums}</div></div>'
                     f'<div class="hours">{tiles}</div><div class="flows{" stack" if tall else ""}">{flows}</div></section>')
    word = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}.get(n, str(n))
    intro = (f"{e(customer)} — {word} incoming number{'s' if n != 1 else ''}, their opening hours, and exactly who rings, "
             "for how long, and where the call goes next if nobody picks up.")
    howto = (f'<div class="spacer"></div><div class="howto"><div><b>Opening hours</b>Each number checks the day and time first. '
             'Inside opening hours it rings your team; outside them it follows the closed route.</div>'
             '<div><b>Ring groups</b>The listed phones ring for the time shown. If nobody answers, the call moves to the next step.</div>'
             f'<div><b>Need a change?</b>{e(b["short"])} support<br>{e(b["email"])}<br>{e(b["phone"])}</div></div>')
    css = CSS + (font_faces() + PRINT_CSS if for_print else "")
    head = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap">'
            '<style>@font-face{font-family:"Inter Display";src:local("Inter");}</style>') if not for_print else ""
    return f"""<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{e(customer)} call routing</title>{head}
<style>{css}</style></head><body>
<header class="band hero{" many" if len(routes) > 6 else ""}"><div class="brand"><b>{e(brand)}</b><span>Call routing outline · {e(collected_on)}</span></div>
<h1>How your calls are answered</h1><p>{intro}</p><nav>{mrows}</nav>
<div class="legend"><span><i class="dot"></i>During opening hours</span><span><i class="dot c"></i>When closed</span></div>{howto}</header>
<main>{sections}</main>
<footer class="band foot">Taken from your phone system on {e(collected_on)}. Ring times are how long each group rings before the call moves on.
To change opening hours, who rings or where calls go, contact {e(b["short"])} support: {e(b["email"])} · {e(b["phone"])}.</footer>
</body></html>"""


def build_pdf(routes, customer, brand, collected_on):
    from weasyprint import HTML
    html = build_html(routes, customer, brand, collected_on, for_print=True)
    return HTML(string=html, base_url=str(FONT_DIR)).write_pdf()
