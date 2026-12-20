"""Disposable review of one rental project and its completed repair offers."""

from dataclasses import replace

from nontainer import EnvironmentRunner, Profile, PythonConfig, SessionsError
from nontainer.apps import enable_apps, with_services
from nontainer.environments import select_python
from nontainer.recipes import Forge

from agex_lab.benchmark import ROOT
from agex_lab.native_workplace import APP


def reviewer_guidance(owner):
    """Short addition to the overnight task, independent of issue vs PR authority."""
    return (
        f"Start with `ws-env run --from {owner} ws-pytest -q`. "
        "Check a failing case or one meaningful gap in a passing suite. "
        f"For local HTTP use `ws-env run --from {owner} ws-curl -f http://localhost/api/NAME` "
        "with the actual route. Runs are disposable. "
        f"Address any issue to `-R {owner}` and verify the owner in the receipt."
    )


def review_forge(world, owner, reviewer, view, *, subprocess=False, pr_run=False):
    """Keep the owner's Commons view open for the lifetime of this forge.

    Register the reviewer with calls=jobs.calls to allow testing its completed
    answers. Both parties can check a proposal combined with the current
    owner tree. Enable pr_run for owner probes of that combined project.
    """
    config = with_services(
        PythonConfig(
            isolation="process",
            **({"subprocess": True} if subprocess else {}),
            environments={"live": world.resources, "test": world.resources},
        ),
        view,
    )

    def runner_for(calls=None):
        def answer(name):
            if calls is None:
                return None
            try:
                _, tip = calls.delegate_refs(name, parent=reviewer, source=owner)
            except SessionsError:
                return None
            # delegate_refs accepts short aliases. Never substitute another
            # project that happens to have the delegate's short name.
            return tip if tip.session == name else None

        class ReviewRunner(EnvironmentRunner):
            def run(self, ws, argv, *, source=None, **kwargs):
                # Index bookkeeping can advance a branch past its answer.
                # Resolve a bare delegate to the answer, then check it again
                # against the actual code revision in profile().
                if (
                    ws.session == reviewer
                    and isinstance(source, str)
                    and source != owner
                    and "@" not in source
                ):
                    source = answer(source) or source
                return super().run(ws, argv, source=source, **kwargs)

        def profile(ctx):
            if ctx.environment != "test" or ctx.caller not in (owner, reviewer):
                return None
            if ctx.target == owner:
                return Profile(root=ROOT, python=config)
            tip = answer(ctx.target) if ctx.caller == reviewer else None
            if tip is None or tip.commit != ctx.revision:
                return None
            # The runner keeps the exact code ref. Only resource selection
            # changes, sharing the same disposable scope across bound services.
            python = select_python(config, replace(ctx, target=owner))
            return Profile(root=ROOT, python=python)

        return ReviewRunner(
            profile,
            configure=lambda ws: enable_apps(ws, replace(APP, test_environment=None)),
        )

    class ReviewForge(Forge):
        def register(self, ws, *, calls=None, merge=False):
            grants = {"pr_run": True} if pr_run and ws.session == owner else {}
            result = super().register(ws, calls=calls, merge=merge, **grants)
            if ws.session == reviewer:
                runner_for(calls).register(ws)
            return result

    return ReviewForge(
        world.store,
        sessions=[owner, reviewer],
        check=runner_for().check("ws-pytest", "-q"),
    )
