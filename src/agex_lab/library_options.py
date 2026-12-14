"""Select the library capability on the consolidated and experimental SDKs."""

from inspect import signature


def library_options(*, implicit=False):
    from nontainer.commons import Commons

    if "libraries" in signature(Commons).parameters:
        return {"libraries": True}
    return {"managed": True, "implicit_imports": True} if implicit else {}


def installed_module(name):
    """Rounds 17 and 18 originally used a projected libs/ directory."""
    return name if library_options() else "libs." + name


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


def library_primer():
    """Use the same instructions as a workspace with library support enabled."""
    from contextlib import closing

    from nontainer import Store
    from nontainer.commons import Commons

    if not library_options():
        return Commons.primer
    with (
        Store(memory=True) as store,
        closing(Commons(store, sessions=[], viewer="current", libraries=True)) as view,
    ):
        return view.primer
