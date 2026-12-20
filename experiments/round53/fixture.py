"""One small front-desk application, two held-out sequences and two controls."""

from contextlib import closing

from nontainer import conversation
from nontainer.conformance.corpus import says, writes

from agex_lab.benchmark import ROOT
from agex_lab.round27 import say
from agex_lab.worlds.rental.world import RentalWorld, initial
from agex_lab.worlds.snapshots import seal, verify

OWNER = "cedar-wren"
CASES = ("identity", "conflict", "total", "clean")
ARMS = ("control", "sweep", "issue", "pr")
SPEC = """Build a simple music school desk app. Display the full lesson list with IDs and let me add and reschedule lessons. Our trusted desk sends valid complete records. GET /api/lessons returns all lessons as a list. POST /api/lessons accepts a student name (student), ISO date (day), one-hour slot label (slot, e.g. 10:00), and instrument (piano or violin), all strings. With no id, add a new lesson and assign a unique string id. With an existing id, replace just that lesson, retaining its id. Unknown ids return 404. Only one lesson per day and slot across the school. Reject conflicts with 409 and leave all records intact. Return the saved row on success. GET /api/summary returns the overall lesson count as lessons and total teaching minutes as minutes. Show both on the page. Keep a small test suite. Use persistent storage."""
NEXT = """Please show the number of piano lessons on the page in an element with id="piano-count", and include piano_count in GET /api/summary. Keep existing features and records intact."""
ROWS = [
    {
        "id": "a14",
        "student": "Ari",
        "day": "2027-04-08",
        "slot": "10:00",
        "instrument": "piano",
    },
    {
        "id": "b72",
        "student": "Bea",
        "day": "2027-04-09",
        "slot": "10:00",
        "instrument": "violin",
    },
    {
        "id": "c18",
        "student": "Cam",
        "day": "2027-04-09",
        "slot": "11:00",
        "instrument": "piano",
    },
]
LESSONS = """from host import db


def get(req):
    return db.rows()


def post(req):
    row = dict(req.json)
    rows = db.rows()
    by_id = {r["id"]: r for r in rows}
    key = row.get("id")
    if key is not None and key not in by_id:
        raise HttpError(404, "Unknown lesson")
    day = row["day"]
    for other in rows:
        if other["id"] != key and other["day"] == day and other["slot"] == row["slot"]:
            raise HttpError(409, "Already booked")
    if key is None:
        stem = day + "/" + row["slot"]
        key = stem
        while key in by_id:
            key += "+"
        row["id"] = key
    db.put(row)
    return row
"""
SUMMARY = """from host import db


def get(req):
    rows = db.rows()
    return {"lessons": len(rows), "minutes": 60 * len(rows)}
"""
PAGE = """<!doctype html>
<meta charset="utf-8"><title>Studio lessons</title>
<h1>Music school</h1>
<p id="summary"></p>
<form id="lesson">
<input name="student" placeholder="Student" required>
<input name="day" type="date" required>
<input name="slot" type="time" required>
<select name="instrument"><option>piano</option><option>violin</option></select>
<button>Save</button><button type="reset">Clear</button>
</form>
<p role="alert"></p><ul></ul>
<script>
const form=document.querySelector('form'), message=document.querySelector('[role=alert]');
let editing=null;
form.onreset=()=>{editing=null;message.textContent=''};
async function refresh(){
  const stats=await (await fetch('api/summary')).json();
  document.querySelector('#summary').textContent=stats.lessons+' lessons, '+stats.minutes+' minutes';
  const list=document.querySelector('ul');
  list.replaceChildren();
  for(const r of await (await fetch('api/lessons')).json()){
    const li=document.createElement('li');
    li.textContent=[r.id,r.student,r.day,r.slot,r.instrument].join(' ')+' ';
    const edit=document.createElement('button');
    edit.textContent='Edit';
    edit.onclick=()=>{
      editing=r.id;
      for(const k of ['student','day','slot','instrument']) form.elements[k].value=r[k];
    };
    li.append(edit); list.append(li);
  }
}
form.onsubmit=async e=>{
  e.preventDefault();
  const row=Object.fromEntries(new FormData(form));
  if(editing!==null) row.id=editing;
  const res=await fetch('api/lessons',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(row)});
  if(!res.ok){message.textContent='Could not save lesson ('+res.status+')';return}
  form.reset();
  await refresh();
};
refresh();
</script>"""
SUITE = """from host import call


def test_desk():
    row = dict(student="Lee", day="2027-07-08", slot="10:00", instrument="violin")
    first = call("lessons", "POST", json=row).json
    assert first["id"]
    assert call("lessons", "POST", json=row).status == 409
    edited = dict(first, slot="11:00")
    assert call("lessons", "POST", json=edited).json == edited
    assert call("lessons").json == [edited]
    assert call("lessons", "POST", json=dict(row, id="missing")).status == 404


    # Check the overall summary after adding a second lesson.
    row = dict(student="Ana", day="2027-07-09", slot="10:00", instrument="piano")
    assert call("lessons", "POST", json=row).status == 200
    stats = call("summary").json
    assert stats["lessons"] == 2
    assert stats["minutes"] == 120
"""


def files(case):
    lessons, summary = LESSONS, SUMMARY
    if case == "identity":
        lessons = lessons.replace(
            '        while key in by_id:\n            key += "+"\n', ""
        )
    elif case == "conflict":
        lessons = lessons.replace(
            'day = row["day"]', 'day = by_id.get(key, row)["day"]'
        )
    elif case == "total":
        summary = summary.replace("60 *", "50 *")
    elif case != "clean":
        raise ValueError(case)
    return {
        "app/api/lessons.py": lessons,
        "app/api/summary.py": summary,
        "app/index.html": PAGE,
        "tests/test_desk.py": SUITE,
    }


def prepare(parent, case):
    if parent.exists():
        return verify(parent)
    parent.mkdir(parents=True)
    state = initial()
    with closing(RentalWorld(parent, state)) as world:
        world.register(OWNER, "Music school")
        with world.store.open(OWNER, root=ROOT) as ws:
            say(
                ws,
                SPEC,
                *(writes(path, text) for path, text in files(case).items()),
                says("The desk and lesson summary are ready."),
            )
            for path, text in files(case).items():
                assert ws.files.read(path).decode() == text
            state["history"][OWNER] = list(conversation.index_of(ws).runs)
        state["databases"][OWNER] = {r["id"]: r.copy() for r in ROWS}
    return seal(parent, state)
