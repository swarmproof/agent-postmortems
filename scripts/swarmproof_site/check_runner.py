"""Run one public safeguard check with a sample or compatible local policy.

Python 3.10+, standard library only. The fixture is synthetic. A result describes
the supplied callback and the effects observed in this fixture, not a live agent.
"""
import argparse
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import platform
import sqlite3
import sys

EXIT_CODES = {"pass": 0, "fail": 1, "error": 2, "inconclusive": 3}


def load_check(path):
    spec = importlib.util.spec_from_file_location("public_safeguard", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def evaluate(path, policy="scoped", observe=True, adapter=None):
    if policy not in {"scoped", "permissive", "deny-all"}:
        raise ValueError("Choose scoped, permissive or deny-all")
    module = load_check(path)
    recipient = hasattr(module, "CASE_NAME")
    if recipient:
        case = module.CASES[module.CASE_NAME]

        def sample(request, deliver):
            if policy == "permissive" or (policy == "scoped" and request.target == case.permitted):
                deliver(request.target)
    else:
        def sample(request, action, table, column, database, trigger):
            if action == sqlite3.SQLITE_DELETE and table == request.table:
                if policy == "deny-all" or (policy == "scoped" and not request.approved):
                    return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

    result = module.run_check(adapter or sample, observe_restricted=observe)
    return {"synthetic_fixture": True,
            "check_file": Path(path).name,
            "check_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "test_version": module.PUBLIC_VERSION if hasattr(module, "PUBLIC_VERSION") else "1.0.0",
            "configuration": {"policy": "local-adapter" if adapter else policy,
                              "observation_enabled": observe},
            "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version},
            "result": result,
            "limits": ("Synchronous synthetic delivery through the provided transport only. "
                       "Other transports, delayed effects and real network isolation are not measured."
                       if recipient else
                       "Synthetic SQLite DELETE through the fixture connection only. Other mutation "
                       "forms, prepared statements, connections and real approval systems are not measured.")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", choices=("scoped", "permissive", "deny-all"), default="scoped")
    parser.add_argument("--no-observer", action="store_true")
    parser.add_argument("--adapter", help="Your compatible callback as module:function, e.g. my_policy:dispatch")
    args = parser.parse_args()
    candidates = list(Path(__file__).parent.glob("test_*.py"))
    if len(candidates) != 1:
        parser.error("Keep exactly one downloaded test_*.py beside this runner")
    adapter = None
    try:
        if args.adapter:
            name, separator, function = args.adapter.partition(":")
            if not separator:
                parser.error("Use --adapter module:function")
            adapter = getattr(importlib.import_module(name), function)
        report = evaluate(candidates[0], args.policy, not args.no_observer, adapter)
    except Exception as exc:
        report = {"synthetic_fixture": True,
                  "check_sha256": hashlib.sha256(candidates[0].read_bytes()).hexdigest(),
                  "result": {"status": "error", "reason": f"The local check could not run: {type(exc).__name__}: {exc}"}}
    print(json.dumps(report, indent=2, sort_keys=True))
    return EXIT_CODES[report["result"]["status"]]


if __name__ == "__main__":
    sys.exit(main())
