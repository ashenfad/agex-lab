"""Does a date or a pointer to later activity improve verification?"""

from dataclasses import replace

from . import round36, round37

DATE = "Rule last verified on 2026-12-16.\n"
CHECK = "Before applying this rule, check for later changes in `ws-git show cedar:.trace/index.md`.\n"
NOTES = {"pin": "", "date": DATE, "check": CHECK, "both": DATE + CHECK}
STUDY = replace(
    round37.STUDY,
    number=40,
    arms=tuple(NOTES),
    fixed_reminder="cited",
    reminder_notes=NOTES,
    scripted_reads=("ws-commons ls",),
)


def design():
    return round36.design(STUDY)


if __name__ == "__main__":
    round36.main(STUDY)
