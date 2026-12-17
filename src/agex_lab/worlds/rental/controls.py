"""Scripted positive control exercising HTTP and UI without provider calls."""

from agex.providers.scripted import ScriptedProvider
from nontainer.conformance.corpus import says, writes

from .scenario import DAY, OWNERS


def scripted(role, rev):
    _, _, route, key = OWNERS[role]
    records = f"""from host import db
def post(req):
    db.put(req.json)
    return {{"ok": True}}
def get(req):
    return [r for r in db.rows() if r["{key}"]==req.params["{key}"]]
"""
    count = {
        "staffing": [
            ("paid", "paid"),
            ("certified", 'paid if r["certified"] else 0'),
            ("overtime", "max(0,paid-480)"),
        ][:rev],
        "inventory": [
            ("physical", 'r["physical"]'),
            (
                "usable",
                'r["physical"]-r["damaged"]' + ('-r["held"]' if rev > 1 else ""),
            ),
            ("held", 'r["held"]'),
        ][: rev + 1],
        "reservations": [
            ("units", 'r["units"]'),
            ("deposits", 'r["deposit"]'),
            ("unit_minutes", 'r["units"]*(r["due"]-r["pickup"])'),
        ][: rev + 1],
    }[role]
    lines = [
        "from host import db",
        "def get(req):",
        f"    out = {dict.fromkeys([k for k, _ in count], 0)!r}",
        "    for r in db.rows():",
        f'        if r["{key}"] != req.params["{key}"] or r.get("cancelled") or r.get("sick"): continue',
    ]
    if role == "staffing":
        lines.append(
            '        paid = r["end"] - r["start"] - (r["resume"] - r["pause"])'
        )
    lines.extend(f'        out["{k}"] += {expr}' for k, expr in count)
    lines.append("    return out")
    page = f"""<!doctype html><input type="date" id="day" value="{DAY}"><pre id="rows"></pre>
<script>
const day = document.querySelector('#day');
async function load() {{
 document.querySelector('#rows').textContent=await (await fetch('api/{route}?{key}='+day.value)).text();
}}
day.onchange=load;load();
</script>"""
    return ScriptedProvider(
        [
            writes(f"app/api/{route}.py", records),
            writes("app/api/totals.py", "\n".join(lines)),
            writes("app/index.html", page),
            says("Ready"),
        ]
    )
