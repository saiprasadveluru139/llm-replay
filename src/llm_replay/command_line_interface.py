"""Command line interface for llm-replay.

Commands:

- ``llm-replay scrub <input_cassette> <output_cassette>`` — write a scrubbed
  copy of an existing cassette (for cassettes recorded by other tools, or
  before this scrubber existed). The input file is never modified.
- ``llm-replay inspect <cassette>`` — print a short summary of a cassette:
  how many interactions it holds and which models they used.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .cassette import STREAMED_CHUNKS_FIELD_NAME, Cassette
from .scrubbing import scrub_value


def build_argument_parser() -> argparse.ArgumentParser:
    argument_parser = argparse.ArgumentParser(
        prog="llm-replay",
        description="Record LLM API calls into secret-scrubbed cassettes and replay them in CI.",
    )
    subcommand_parsers = argument_parser.add_subparsers(dest="command_name", required=True)

    scrub_parser = subcommand_parsers.add_parser(
        "scrub", help="Write a scrubbed copy of an existing cassette."
    )
    scrub_parser.add_argument("input_cassette_file_path")
    scrub_parser.add_argument("output_cassette_file_path")
    scrub_parser.add_argument(
        "--redact",
        action="append",
        default=[],
        metavar="FIELD_NAME",
        help="Additional field name to redact (repeatable).",
    )

    inspect_parser = subcommand_parsers.add_parser(
        "inspect", help="Print a short summary of a cassette."
    )
    inspect_parser.add_argument("cassette_file_path")
    return argument_parser


def run_scrub_command(arguments: argparse.Namespace) -> int:
    serialised_cassette = json.loads(
        Path(arguments.input_cassette_file_path).read_text(encoding="utf-8")
    )
    scrubbed_cassette = scrub_value(
        serialised_cassette, additional_sensitive_field_names=arguments.redact
    )
    Path(arguments.output_cassette_file_path).write_text(
        json.dumps(scrubbed_cassette, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Scrubbed cassette written to {arguments.output_cassette_file_path}")
    return 0


def run_inspect_command(arguments: argparse.Namespace) -> int:
    cassette = Cassette.load_from_file(arguments.cassette_file_path)
    model_names = sorted(
        {
            str(interaction.request.get("model", "unknown"))
            for interaction in cassette.interactions
        }
    )
    streamed_interaction_count = sum(
        1
        for interaction in cassette.interactions
        if STREAMED_CHUNKS_FIELD_NAME in interaction.response
    )
    print(f"Interactions: {len(cassette.interactions)}")
    print(f"Streamed interactions: {streamed_interaction_count}")
    print(f"Models: {', '.join(model_names) if model_names else '(none)'}")
    return 0


def main(argv: list | None = None) -> int:
    arguments = build_argument_parser().parse_args(argv)
    if arguments.command_name == "scrub":
        return run_scrub_command(arguments)
    if arguments.command_name == "inspect":
        return run_inspect_command(arguments)
    return 2


if __name__ == "__main__":
    sys.exit(main())
