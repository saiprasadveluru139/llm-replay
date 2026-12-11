"""llm-replay: record LLM API calls once, replay them deterministically in CI.

A cassette is a JSON file of recorded request/response interactions. Before
a cassette is written to disk, secrets and personal data are scrubbed out of
it, so cassettes are safe to commit. During replay, requests are matched
semantically: volatile fields (response ids, timestamps, token-usage noise)
are ignored, so a replay matches the request a test actually makes today.
"""

from .cassette import Cassette, RecordedInteraction
from .http_transport import (
    HttpTransportRequest,
    HttpTransportResponse,
    RecordingHttpTransport,
    ReplayingHttpTransport,
    UrllibHttpTransport,
)
from .recording import CassetteRecorder, CassetteReplayer, NoMatchingInteractionError
from .scrubbing import scrub_value

__version__ = "0.3.0"

__all__ = [
    "Cassette",
    "RecordedInteraction",
    "CassetteRecorder",
    "CassetteReplayer",
    "HttpTransportRequest",
    "HttpTransportResponse",
    "RecordingHttpTransport",
    "ReplayingHttpTransport",
    "UrllibHttpTransport",
    "NoMatchingInteractionError",
    "scrub_value",
    "__version__",
]
