#!/usr/bin/env python3
# Copyright 2026 itsmygithubacct. GPL-3, like the launcher it reads.
"""Print the shell functions of Kilix's launcher that "kilix pty" needs.

Each function is taken whole, from its "name() {" line to the "}" that ends it
at the start of a line. A name that is not there is an error, so a change in
the launcher shows up as a failed build and not as a broken command.
"""
import re
import sys

NAMES = ("_kilix_pty_cli", "_kilix_pty_usage", "_kilix_pty_seconds", "_kilix_pty_valid_id",
         "_kilix_pty_call", "_kilix_pty_py", "_kilix_pty_kitten", "_kilix_pty_pane_session",
         "_kilix_pty_reaped_count", "_kilix_pty_broker_path", "_kilix_default_pty_broker_runtime",
         "_kilix_resolve_pty_broker_runtime", "_kilix_validate_pty_broker_runtime",
         "_kilix_ensure_private_directory", "kilix_stat_mode", "kilix_stat_uid",
         "kilix_unix_socket_path_max")


def main(path):
    text = open(path, encoding="utf-8").read()
    print("# From Kilix's launcher (GPL-3), for kilix pty.")
    for name in NAMES:
        found = re.search(rf"^{re.escape(name)}\(\) \{{\n.*?^\}}\n", text, re.S | re.M)
        if not found:
            sys.exit(f"pty-functions: {name} is not in {path}")
        print(found.group(0))
    used = set(re.findall(r"\b(_?kilix_[a-z_]+)\b", "".join(
        re.search(rf"^{re.escape(n)}\(\) \{{\n.*?^\}}\n", text, re.S | re.M).group(0) for n in NAMES)))
    defined = set(re.findall(r"^(_?kilix_[a-z_]+)\(\) \{", text, re.M))
    if missing := (used & defined) - set(NAMES):
        sys.exit(f"pty-functions: also needed: {' '.join(sorted(missing))}")


if __name__ == "__main__":
    main(sys.argv[1])
