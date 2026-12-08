import subprocess
from pathlib import Path

from wpiformat.lint import Lint

from .test_tasktest import OpenTemporaryDirectory, run_and_check_batch


def test_lint():
    with OpenTemporaryDirectory():
        subprocess.check_call(["git", "init", "-q"])

        test_cpp = Path("./Test.cpp").resolve()

        # Clean file
        run_and_check_batch(
            Lint(),
            test_cpp,
            """int main() {
  return 0;
}
""",
            True,
        )

        # C-style cast is a cpplint error
        run_and_check_batch(
            Lint(),
            test_cpp,
            """int f(double x) {
  return (int)x;
}
""",
            False,
        )

        # Known cpplint category suppresses the error
        run_and_check_batch(
            Lint(),
            test_cpp,
            """int f(double x) {
  return (int)x;  // NOLINT(readability/casting)
}
""",
            True,
        )

        # Unknown NOLINT categories (e.g., from clang-tidy) are ignored
        run_and_check_batch(
            Lint(),
            test_cpp,
            """int main() {
  return 0;  // NOLINT(clang-diagnostic-unused)
}
""",
            True,
        )
        run_and_check_batch(
            Lint(),
            test_cpp,
            """int main() {
  // NOLINTNEXTLINE(some-future-check)
  return 0;
}
""",
            True,
        )

        # Known category still suppresses its error when mixed with unknown ones
        run_and_check_batch(
            Lint(),
            test_cpp,
            """int f(double x) {
  return (int)x;  // NOLINT(readability/casting, clang-diagnostic-foo)
}
""",
            True,
        )
