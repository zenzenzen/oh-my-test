"""Public package surface for oh-my-test.

Implementation branches fill this module in phase by phase. The version is
available immediately so the Phase 0 CLI gate can prove packaging is wired.
"""

from .core import (
    artifact_notice,
    badge,
    critical_error_summary,
    frame,
    http_failure,
    kv_block,
    payload_block,
    phase_header,
    rule,
    section,
    tracelog,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "artifact_notice",
    "badge",
    "critical_error_summary",
    "frame",
    "http_failure",
    "kv_block",
    "payload_block",
    "phase_header",
    "rule",
    "section",
    "tracelog",
]
