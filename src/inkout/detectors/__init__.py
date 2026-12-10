"""Detector registry. Third parties can ship country packs through the
``inkout.detectors`` entry point group without forking."""

from __future__ import annotations

import warnings

from inkout.detectors.base import Detector, RegexDetector
from inkout.detectors.eu import EU_DETECTORS
from inkout.detectors.global_ import GLOBAL_DETECTORS
from inkout.detectors.india import IN_DETECTORS
from inkout.detectors.us import US_DETECTORS

__all__ = ["Detector", "RegexDetector", "builtin_detectors", "load_plugins"]

REGIONS = ("US", "EU", "IN", "UK")


def builtin_detectors() -> list[Detector]:
    return [*GLOBAL_DETECTORS, *US_DETECTORS, *IN_DETECTORS, *EU_DETECTORS]


def load_plugins() -> list[Detector]:
    """Detectors from installed packages that register ``inkout.detectors`` entry points.

    An entry point may be a ``Detector`` instance, a ``Detector`` subclass, or a callable
    returning a list of detectors.
    """
    from importlib import metadata  # imported here: it costs ~20 ms and most users have no plugins

    found: list[Detector] = []
    for ep in metadata.entry_points(group="inkout.detectors"):
        try:
            obj = ep.load()
            produced = obj() if callable(obj) else obj
            items = produced if isinstance(produced, list | tuple) else [produced]
            found.extend(d for d in items if isinstance(d, Detector))
        except Exception as exc:  # a broken plugin must not break redaction
            warnings.warn(f"inkout: could not load detector plugin {ep.name!r}: {exc}", stacklevel=2)
    return found
