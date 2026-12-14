"""Compatibility for the historical Commons experiments."""

from inspect import signature


def calendar_options():
    """Round 19 introduced ordinary imports and managed files as opt-ins."""
    from nontainer.commons import Commons

    if "implicit_imports" in signature(Commons).parameters:
        return {"managed": True, "implicit_imports": True}
    return {}


def installed_module(name):
    """Rounds 17 and 18 originally used a projected libs/ directory."""
    return "libs." + name if calendar_options() else name


def seed_files(ws, tree):
    """Restore offline inputs, including pins and pre-existing local modifications.

    The experiment host can seed a complete historic tree. Agent commands
    still go through the managed filesystem for the whole trial.
    """
    for path, body in tree.items():
        if path == "ws-libs.toml" or path.startswith("vendor/"):
            ws.provider.fs.write(f"{ws.root}/{path}", body)
        else:
            ws.files.write(path, body)
