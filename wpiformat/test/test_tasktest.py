"""This class is for writing unit tests for tasks."""

import io
import os
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

from wpiformat.config import Config
from wpiformat.task import BatchTask, Task


class OpenTemporaryDirectory:
    def __init__(self):
        self.prev_dir = os.getcwd()

    def __enter__(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        os.chdir(self.temp_dir.name)
        return self.temp_dir

    def __exit__(self, type, value, traceback):
        os.chdir(self.prev_dir)


def run_and_check_file(
    task: Task,
    filename: Path,
    input_contents: str,
    expected_output_contents: str,
    expected_success: bool,
):
    """
    Runs the task on the input file contents, then compares the resulting output
    against the expected output file contents.

    Keyword Arguments:
    task -- Task instance to test
    filename -- filename
    input_contents -- input file contents
    expected_output_contents -- expected output file contents
    expected_success -- whether run is expected to succeed
    """
    input_contents = input_contents.replace("\n", os.linesep)
    expected_output_contents = expected_output_contents.replace("\n", os.linesep)

    config_file = Config(Path.cwd(), Path(".wpiformat"))

    if task.should_process_file(config_file, filename):
        output, success = task.run_pipeline(config_file, filename, input_contents)
    else:
        output = input_contents
        success = True

    assert output == expected_output_contents
    assert success == expected_success


def run_and_check_stdout(
    task: Task,
    filename: Path,
    input_contents: str,
    expected_output_contents: str,
    expected_success: bool,
):
    """
    Runs the task on the input file contents, then compares the resulting
    output against the expected stdout contents.

    Keyword Arguments:
    task -- Task instance to test
    filename -- filename
    input_contents -- input file contents
    expected_output_contents -- expected output file contents
    expected_success -- whether run is expected to succeed
    """
    config_file = Config(Path.cwd(), Path(".wpiformat"))

    if task.should_process_file(config_file, filename):
        with redirect_stdout(io.StringIO()) as f:
            _output, success = task.run_pipeline(config_file, filename, input_contents)
        output = f.getvalue()
    else:
        output = input_contents
        success = True

    assert output == expected_output_contents
    assert success == expected_success


def run_and_check_batch(
    task: BatchTask,
    filename: Path,
    input_contents: str,
    expected_success: bool,
):
    """
    Writes the input file contents to the file, then runs the batch task on it.

    Keyword Arguments:
    task -- BatchTask instance to test
    filename -- filename
    input_contents -- input file contents
    expected_success -- whether run is expected to succeed
    """
    filename.write_text(input_contents)

    config_file = Config(Path.cwd(), Path(".wpiformat"))

    if task.should_process_file(config_file, filename):
        success = task.run_batch(config_file, [filename])
    else:
        success = True

    assert success == expected_success
