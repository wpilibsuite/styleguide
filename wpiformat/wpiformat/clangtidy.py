"""
This task runs clang-tidy.

Runs on: C, C++
"""

import json
import shlex
import subprocess
import sys
from pathlib import Path

import clang_tidy

from wpiformat.config import Config
from wpiformat.task import StandaloneTask


class ClangTidy(StandaloneTask):
    def __init__(self, compile_commands: str, extra_args: list[str]):
        """Constructor for ClangTidy task.

        Keyword arguments:
        compile_commands -- directory containing compile_commands.json
        extra_args -- list of extra arguments to clang-tidy
        """
        super().__init__()

        self.exec_name = clang_tidy._get_executable("clang-tidy")

        self.args = ["--quiet"]
        if compile_commands:
            self.args += ["-p", compile_commands]

        # Prepend a dash to the argument here because the main argument parser
        # treats strings with a dash prefix as a new argument instead of the
        # value for -extra-args
        for arg in extra_args:
            self.args += ["-extra-arg", "-" + arg]

    HEADER_SUFFIXES = frozenset({".h", ".hh", ".hpp", ".hxx", ".inc", ".inl"})
    C_SUFFIXES = frozenset({".c"})
    INCLUDE_FLAGS = ("-I", "-iquote", "-isystem", "-idirafter")

    @staticmethod
    def is_c_command(arguments: list[str], source: Path) -> bool:
        """Returns True if the compile command compiles C rather than C++.

        Keyword arguments:
        arguments -- compile command arguments
        source -- source file the command compiles
        """
        for i, arg in enumerate(arguments[:-1]):
            if arg == "-x":
                return arguments[i + 1] == "c"
        return source.suffix in ClangTidy.C_SUFFIXES

    @staticmethod
    def write_compile_commands(
        compile_commands_filename: Path, filenames: list[Path], output_dir: Path
    ) -> list[Path]:
        """Writes a compile_commands.json with entries for headers too, and
        returns the files clang-tidy can analyze with correct flags.

        Source files need their own compile command. Without one, clang-tidy
        infers a command from a file with a similar name, which can be from a
        different project with different include paths. Instead, each header in
        an include directory of a compile command (or in the directory of a
        source file with one) gets the command of the closest such source file.
        Other files (e.g., test files when the database only has non-test
        builds) are skipped.

        Keyword arguments:
        compile_commands_filename -- path to compile_commands.json
        filenames -- list of files to filter
        output_dir -- directory in which to write compile_commands.json
        """
        with open(compile_commands_filename) as f:
            compile_commands = json.load(f)

        sources: set[Path] = set()

        # Maps a directory to the indices of compile commands whose include
        # paths contain it
        dir_to_commands: dict[Path, list[int]] = {}

        for index, entry in enumerate(compile_commands):
            directory = Path(entry["directory"])
            source = (directory / entry["file"]).resolve()
            sources.add(source)

            if "arguments" not in entry:
                entry["arguments"] = shlex.split(entry.pop("command"))
            arguments = entry["arguments"]

            dirs = {source.parent}
            for i, arg in enumerate(arguments):
                for flag in ClangTidy.INCLUDE_FLAGS:
                    if arg == flag and i + 1 < len(arguments):
                        dirs.add((directory / arguments[i + 1]).resolve())
                    elif arg.startswith(flag) and len(arg) > len(flag):
                        dirs.add((directory / arg[len(flag) :]).resolve())
            for d in dirs:
                dir_to_commands.setdefault(d, []).append(index)

        def common_prefix_length(a: Path, b: Path) -> int:
            length = 0
            for x, y in zip(a.parts, b.parts):
                if x != y:
                    break
                length += 1
            return length

        analyzable_files = []
        header_commands = []
        for filename in filenames:
            resolved = filename.resolve()
            if resolved in sources:
                analyzable_files.append(filename)
                continue
            if resolved.suffix not in ClangTidy.HEADER_SUFFIXES:
                continue

            candidates = {
                index
                for parent in resolved.parents
                for index in dir_to_commands.get(parent, [])
            }
            if not candidates:
                continue

            # Prefer the command for the source file closest to the header,
            # which is most likely in the same project. C++ headers prefer C++
            # source files over closer C source files.
            def rank(index: int, header: Path = resolved) -> tuple[int, int, int]:
                entry = compile_commands[index]
                source = (Path(entry["directory"]) / entry["file"]).resolve()
                distance = -common_prefix_length(header, source)
                is_c = int(ClangTidy.is_c_command(entry["arguments"], source))
                if header.suffix == ".h":
                    return (distance, is_c, index)
                else:
                    return (is_c, distance, index)

            entry = compile_commands[min(candidates, key=rank)]

            directory = Path(entry["directory"])
            source = (directory / entry["file"]).resolve()
            if ClangTidy.is_c_command(entry["arguments"], source):
                language = "c-header"
            else:
                language = "c++-header"

            # Replace the source file with the header, and compile it as a
            # header
            arguments = [entry["arguments"][0], "-x", language]
            args = iter(entry["arguments"][1:])
            for arg in args:
                if arg in ("-x", "-o"):
                    # Skip the flag and its value
                    next(args, None)
                elif (
                    arg in (entry["file"], str(source))
                    or (directory / arg).resolve() == source
                ):
                    arguments.append(str(resolved))
                else:
                    arguments.append(arg)

            header_commands.append(
                {
                    "directory": entry["directory"],
                    "file": str(resolved),
                    "arguments": arguments,
                }
            )
            analyzable_files.append(filename)

        with open(output_dir / "compile_commands.json", "w") as f:
            json.dump(compile_commands + header_commands, f)

        return analyzable_files

    @staticmethod
    def should_process_file(config_file: Config, filename: Path) -> bool:
        return config_file.is_cpp_file(filename)

    def run_standalone(self, config_file: Config, filename: Path) -> bool:
        try:
            stdout = subprocess.run(
                [self.exec_name] + self.args + [filename],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                check=False,
            ).stdout
        except FileNotFoundError:
            print(
                f"error: {self.exec_name} not found in PATH. Is it installed?",
                file=sys.stderr,
            )
            return False

        lines = [line for line in stdout.rstrip().split("\n") if line]

        # Filter out "X error(s) and Y warning(s) generated." lines
        lines = [line for line in lines if " generated." not in line]

        # Filter out "Error while processing" lines
        lines = [line for line in lines if "Error while processing" not in line]

        # Filter out "Processing file" lines
        lines = [line for line in lines if "Processing file" not in line]

        # If any lines are non-empty, print them and report an error
        if any(len(line.rstrip()) > 0 for line in lines):
            print(f"== clang-tidy {filename} ==\n" + "\n".join(lines))
            return False

        return True
