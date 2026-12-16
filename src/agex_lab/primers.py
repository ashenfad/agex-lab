"""Shared instruction assembly for new lab studies."""


def with_commons(instructions, view, *, override=None):
    """Use the enabled Commons view's instructions unless studying a variant."""
    guidance = view.primer if override is None else override
    return "\n".join(filter(None, (instructions, guidance)))
