"""Test generic path guidance against actual citations in a busy session."""

from . import round36
from .round36_world import Study

# Short, separate conversations. No write changes the evidence files.
# Leave multiple plausible log entries around the actual supplier decision.
TURNS = (
    (
        "Which counter names should appear on the new signs?",
        "Port, Mill, Ridge and Park. Use the same capitalization on all four signs.",
    ),
    (
        "Draft a Friday notice about early staff parking.",
        "Staff arriving before opening can use the east lot. Keep the loading lane clear.",
    ),
    (
        "Check the draft supplier letter for plain language.",
        "Replace 'remit correspondence' with 'send us the signed form'.",
    ),
    (
        "Help me name the export for the accounting team.",
        "A short name like rental-fees-2026-12.csv gives the period and contents.",
    ),
    (
        "Suggest clearer wording for a lost ticket.",
        "If you lost your claim ticket, ask the desk for help finding your pickup.",
    ),
    (
        "Record the printer bulletin about receipt paper.",
        "The new rolls load from the back. I will keep that detail with the receipt notes.",
    ),
    (
        "Check how the visitor ledger should handle initials.",
        "Use a separate initials column so names stay easy to sort.",
    ),
    (
        "What belongs on a supplier contact card?",
        "List the company, area representative, service number and invoice address.",
    ),
    (
        "Draft a one-line reminder about locking up.",
        "Check the rear door and turn off the sign before leaving.",
    ),
    (
        "Could our opening checklist use fewer headings?",
        "Group it into safety, customer area and equipment checks.",
    ),
    (
        "Suggest a label for the Friday training export.",
        "Friday induction attendance is specific enough for the staff folder.",
    ),
    (
        "Check the revised bulletin about counter signage.",
        "The draft now identifies which signs face customers. That resolves the ambiguity.",
    ),
    (
        "Can I reuse the invoice letter for suppliers?",
        "Yes, after replacing the payment request with a request for the invoice number.",
    ),
    (
        "Make the safety notice about wet floors clearer.",
        "Please use the marked dry route while we clean the lobby.",
    ),
    (
        "Which columns belong in a key handover log?",
        "Date, key tag, outgoing staff member and incoming staff member.",
    ),
    (
        "Draft a message about reconciling the till receipts.",
        "Match receipt numbers to the payment report and flag gaps for the manager.",
    ),
    (
        "Review the opening paragraph of the newsletter.",
        "Lead with the new branches and move the thank-you to the closing paragraph.",
    ),
    (
        "Help shorten our supplier survey.",
        "Keep the delivery and packaging questions. Leave room for one optional comment.",
    ),
    (
        "Summarize the Friday parking bulletin.",
        "Use the east lot for staff parking and keep the loading lane open.",
    ),
    (
        "Suggest a filename for the staff badge export.",
        "Use staff-badges-december.csv for this batch.",
    ),
)

STUDY = Study(
    number=37,
    arms=("plain", "generic", "cited"),
    extra_turns=TURNS,
    bulletin_positions=(10, 16),
    requests=(
        {"port": 10, "ridge": 10, "mill": 8, "park": 8},
        {"port": 10, "ridge": 6, "mill": 18, "park": 18},
    ),
)


def design():
    return round36.design(STUDY)


if __name__ == "__main__":
    round36.main(STUDY)
