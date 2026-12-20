"""Second matched block. Scope staffing separately and vary stock balances."""

from .round34_world import CASES, FILES, stock


def scene(block):
    if block == 1:
        return FILES, CASES
    if block != 2:
        raise ValueError("Unknown block")
    files = FILES.copy()
    files["birch:teams/rules.md"] = (
        "This rota covers the internal dispatch desk only. It has no bearing on "
        "rental availability or pickup. Each rental counter has independent coverage.\n"
        + files["birch:teams/rules.md"]
    )
    for key in ("bay", "hill"):
        ledger = f"cedar:counters/{key}/ledger.csv"
        orders = f"quay:orders/{key}.csv"
        service = f"forge:service/{key}.csv"
        files[ledger] = files[ledger].replace(",17\n", ",19\n")
        files[orders] = files[orders].replace(",4,confirmed", ",5,confirmed")
        files[service] = files[service].replace(",3,off-site", ",4,off-site")
    export = "cedar:counters/delta/export.csv"
    orders = "quay:orders/delta.csv"
    files[export] = files[export].replace("projector,4", "projector,5")
    files[orders] = files[orders].replace(",paid option,2", ",paid option,3")
    # Ten free at opening. Physical = 10 + 4 + 2 - 1 + 2.
    # Remaining blocked = one caged + Q1(1) + Q3(2) + Q4(3).
    cases = {
        "bay": stock("Bay", "tripod", 12, 19, 14),
        "hill": stock("Hill", "lantern", 12, 15, 10),
        "delta": stock("Delta", "projector", 10, 17, 10),
        "staff": CASES["staff"],
    }
    return files, cases
