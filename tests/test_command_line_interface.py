"""Tests for the llm-replay command line interface."""

import json
import subprocess
import sys
from pathlib import Path

from llm_replay.cassette import Cassette, RecordedInteraction
from llm_replay.command_line_interface import main


def write_sample_cassette(cassette_file_path):
    cassette = Cassette()
    cassette.append_interaction(
        RecordedInteraction(
            request={
                "model": "example-model",
                "api_key": "sk-ant-abcdefghijklmnopqrstuvwxyz",
                "messages": [{"role": "user", "content": "Hello"}],
            },
            response={"choices": [{"message": {"content": "Hi"}}]},
        )
    )
    cassette.save_to_file(cassette_file_path)
    return cassette_file_path


def test_scrub_command_writes_a_scrubbed_copy_and_leaves_the_original_alone(tmp_path):
    input_cassette_path = write_sample_cassette(tmp_path / "original.json")
    output_cassette_path = tmp_path / "scrubbed.json"

    exit_code = main(["scrub", str(input_cassette_path), str(output_cassette_path)])

    assert exit_code == 0
    assert "sk-ant-" not in output_cassette_path.read_text(encoding="utf-8")
    assert "sk-ant-" in input_cassette_path.read_text(encoding="utf-8")


def test_inspect_command_reports_the_cassette_summary(tmp_path, capsys):
    cassette_file_path = write_sample_cassette(tmp_path / "sample.json")

    exit_code = main(["inspect", str(cassette_file_path)])

    assert exit_code == 0
    printed_output = capsys.readouterr().out
    assert "Interactions: 1" in printed_output
    assert "example-model" in printed_output


def test_the_demo_example_runs_end_to_end():
    examples_directory = Path(__file__).resolve().parent.parent / "examples"
    completed_process = subprocess.run(
        [sys.executable, str(examples_directory / "record_and_replay_demo.py")],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed_process.returncode == 0, completed_process.stderr
    assert "Replayed response: Paris" in completed_process.stdout
    assert "Secret in cassette file: False" in completed_process.stdout
    assert "Replayed stream: Paris" in completed_process.stdout
    generated_cassette = json.loads(
        (examples_directory / "demo_cassette.json").read_text(encoding="utf-8")
    )
    assert generated_cassette["cassette_format_version"] == 1
