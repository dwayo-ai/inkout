"""Detector registry. Third parties can ship country packs through the
``inkout.detectors`` entry point group without forking."""

from __future__ import annotations

import warnings

from inkout.detectors.base import Detector, RegexDetector
from inkout.detectors.eu import EU_DETECTORS
from inkout.detectors.global_ import GLOBAL_DETECTOR

# Import the new SE detector
from inkout.detectors.se import SE_DETECTORS

# Extend the EU_DETECTORS list with the SE detector
EU_DETECTORS = EU_DETECTORS + SE_DETECTORS