from __future__ import annotations

import sys
from pathlib import Path
import unittest


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    suite = unittest.defaultTestLoader.discover("tests", pattern="test_*.py")
    count = suite.countTestCases()
    if count == 0:
        raise SystemExit("no tests discovered")
    print(f"PORTKIT_TEST_COUNT={count}")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())

