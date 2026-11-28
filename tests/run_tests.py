"""Run the unit tests with the standard library only (no pytest needed).

Usage: python tests/run_tests.py   (exit code 0 = all passed)
The test modules are also pytest-compatible: pytest tests/ works too.
"""
import importlib, os, sys, traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

MODULES = ["tests.test_screener", "tests.test_scorer", "tests.test_extractor", "tests.test_killswitch", "tests.test_fetcher", "tests.test_controls"]

def main():
    ok = fail = 0
    for mn in MODULES:
        m = importlib.import_module(mn)
        for name in sorted(dir(m)):
            if name.startswith("test_"):
                try:
                    getattr(m, name)(); print(f"PASS {mn}.{name}"); ok += 1
                except Exception:
                    print(f"FAIL {mn}.{name}"); traceback.print_exc(); fail += 1
    print(f"{ok} passed, {fail} failed")
    return 1 if fail else 0

if __name__ == "__main__":
    sys.exit(main())
