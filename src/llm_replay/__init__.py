"""llm-replay: record LLM API calls once, replay them deterministically in CI.

A cassette is a JSON file of recorded request/response interactions. Before
a cassette is written to disk, secrets and personal data are scrubbed out of
it, so cassettes are safe to commit. During replay, requests are matched
semantically: volatile fields (response ids, timestamps, token-usage noise)
are ignored, so a replay matches the request a test actually makes today.
"""

__version__ = "0.1.0"
