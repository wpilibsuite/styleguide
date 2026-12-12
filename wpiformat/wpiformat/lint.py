"""
This task runs cpplint.py.

Runs on: C++
"""

import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

import cpplint

from wpiformat.config import Config
from wpiformat.task import BatchTask


class Lint(BatchTask):
    @staticmethod
    def should_process_file(config_file: Config, filename: Path) -> bool:
        return config_file.is_cpp_file(filename)

    @staticmethod
    def run_batch(config_file: Config, filenames: list[Path]) -> bool:
        # Prepare arguments to cpplint.py
        saved_argv = sys.argv

        exclusion_filters = [
            "build/c++11",
            "build/c++17",
            "build/deprecated",
            "build/endif_comment",
            "build/explicit_make_pair",
            "build/forward_decl",
            "build/header_guard",
            "build/include_order",
            "build/include_subdir",
            "build/namespaces",
            "legal/copyright",
            "readability/braces",
            "readability/check",
            "readability/inheritance",
            "readability/multiline_string",
            # clang-tidy has NOLINT categories cpplint doesn't know about
            "readability/nolint",
            "readability/todo",
            "runtime/explicit",
            "runtime/memset",
            "runtime/operator",
            "runtime/references",
            "runtime/string",
            "whitespace/braces",
            "whitespace/comma",
            "whitespace/comments",
            "whitespace/end_of_line",
            "whitespace/ending_newline",
            "whitespace/indent",
            "whitespace/indent_namespace",
            "whitespace/line_length",
            "whitespace/newline",
            "whitespace/operators",
            "whitespace/parens",
            "whitespace/semicolon",
            "whitespace/tab",
        ]

        # Prepare header file extensions
        header_exts = ["hpp"]
        for pattern in config_file.group("cHeaderFileInclude") + config_file.group(
            "cppHeaderFileInclude"
        ):
            basename = Path(pattern).name
            header_exts.append(basename[basename.rfind(".") + 1 :].rstrip("$"))

        args = ["cpplint.py", "--filter=-" + ",-".join(exclusion_filters)]
        args.append("--headers=" + ",".join(header_exts))
        args.append("--quiet")
        sys.argv = args + [f.as_posix() for f in filenames]

        # Run cpplint.py
        try:
            with open(os.devnull, "w") as devnull, redirect_stdout(devnull):
                cpplint.main()
        except SystemExit as e:
            # Restore original arguments
            sys.argv = saved_argv

            # Report success if error code is 0 (False)
            return not e.code
        return False
