# Contributing to llm-replay

Thanks for your interest. This project is new and small; contributions of
every size are welcome.

## Development setup

```bash
git clone https://github.com/saiprasadveluru139/llm-replay.git
cd llm-replay
pip install -e ".[dev]"
python -m pytest
```

The test suite covers the scrubber, the cassette format, semantic matching,
the recorder/replayer, and the command line interface, including an
end-to-end run of the bundled demo. All tests must pass before a change is
merged.

## Trying your change end to end

```bash
python examples/record_and_replay_demo.py
llm-replay inspect examples/demo_cassette.json
```

The demo records against a local fake provider (no API key, no network),
saves a cassette, and replays it. Its output shows the recorded secret does
not appear in the cassette file.

## Ground rules

- **Names are written out in full.** Class names, field names, functions,
  and variables use complete descriptive words a new reader understands
  without a glossary — no cryptic abbreviations or single-letter names in
  public code.
- **The cassette format is a public contract.** Cassettes are committed to
  other people's repositories. Any format change needs a format-version
  bump, a note in the changelog, and a test that the old version is either
  still readable or rejected with a clear error.
- **Scrubbing is not optional.** Any new path that writes request or
  response data anywhere must pass it through the scrubber first, with a
  test proving a planted secret does not survive.
- **No new runtime dependencies** without a discussion first; the tool's
  promise is that it installs anywhere Python 3.11+ runs.

## Reporting bugs

Use the bug report template. If you can, include a minimal cassette that
reproduces the problem — check it for anything you do not want public
first, even though it should already have been scrubbed.
