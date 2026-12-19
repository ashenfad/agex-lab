"""Role guidance for new maintenance trials. Archived rounds keep their prompts."""

from nontainer.recipes import Forge, compose

from .review import reviewer_guidance


def owner_primer(base, forge: Forge, *, override=None, release=None):
    """Start with the host's app context, including any publication status.

    Pass release guidance only when the host registered a request command.
    Use override="" for a control with the same tools and no maintenance duty.
    """
    duty = forge.maintainer_primer if override is None else override
    return compose(base, duty, release)


def reviewer_primer(forge: Forge, owner, assignment, *, override=None):
    """Combine the role with this lab's disposable runner and reporting scope."""
    duty = forge.reviewer_primer if override is None else override
    return compose(
        duty,
        f"Review only the project belonging to session {owner}.",
        reviewer_guidance(owner),
        assignment,
    )
