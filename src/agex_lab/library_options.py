"""Compatibility for the historical Commons experiments."""

from inspect import signature


def experimental_sdk():
    """The original lab SDK offered ordinary imports as an opt-in."""
    from nontainer.commons import Commons

    return "implicit_imports" in signature(Commons).parameters


def notice_options(enabled=True):
    """Only older SDKs need a separate opt-in for library notices."""
    from nontainer.commons import Commons

    return {"notices": enabled} if "notices" in signature(Commons).parameters else {}


def calendar_options():
    if experimental_sdk():
        return {"managed": True, "implicit_imports": True}
    return {}


def installed_module(name):
    """Rounds 17 and 18 originally used a projected libs/ directory."""
    return "libs." + name if experimental_sdk() else name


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
