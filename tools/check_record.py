"""Check what lands in the version-control record against CLAUDE.md.

Commit messages, pull request titles and bodies, issues and their comments, branch
names and commit authors. The repository owner is the sole named author, so the
record carries no attribution to a tool or an agent and no identity but the owner's.

    python tools/check_record.py [--branch NAME] [--authors FILE] [--body FILE ...]
                                 [TEXT_FILE ...]

A body -- a pull request, issue or comment -- is also held to one paragraph per line.
GitHub reflows Markdown, so a hard wrap there buys nothing and breaks every edit that
changes a line's length. Commit messages keep git's conventional wrapping.

Exits 1 and names each offense, or exits 0 silently. Spelling is checked separately,
by codespell, because a dictionary does that job better than a list kept here.

Whether a body reads as an engineering document rather than a conversation summary
is not checked. That needs a reader.
"""

import argparse
import re
import sys
from pathlib import Path

# The names are assembled from fragments: this file is prose too, and CLAUDE.md
# forbids them in code and comments as well as in the record.
AGENT_NAMES = ("clau" + "de", "anthro" + "pic")

# The project instructions file is named for the agent and is the one place the
# name is a path rather than a credit.
INSTRUCTIONS_FILE = re.compile(re.escape("CLAU" + "DE.md"), re.IGNORECASE)

MARKERS = (
    (re.compile(r"^\s*co-authored-by:", re.IGNORECASE | re.MULTILINE),
     "a co-author trailer; the owner is the sole named author"),
    (re.compile(r"^\s*[\w-]*session:\s*\S", re.IGNORECASE | re.MULTILINE),
     "a session trailer"),
    (re.compile(r"\bgenerated (with|by)\b", re.IGNORECASE),
     "a generated-by line"),
    (re.compile("\U0001F916"), "the robot emoji"),
    (re.compile(r"\b(" + "|".join(AGENT_NAMES) + r")\b", re.IGNORECASE),
     "an agent or vendor name"),
)

OWNER = "Nicholas Carsner"
# The second address is the one GitHub writes on merges and web edits.
OWNER_EMAILS = ("nicholascarsner@gmail.com",
                "36820197+ncarsner@users.noreply.github.com")


def offenses(text):
    """Each marker found in the text, as (line number, reason)."""
    text = INSTRUCTIONS_FILE.sub("", text)
    found = []
    for pattern, reason in MARKERS:
        for match in pattern.finditer(text):
            found.append((text.count("\n", 0, match.start()) + 1, reason))
    return sorted(found)


# A line that opens a block of its own rather than continuing a paragraph.
BLOCK_START = re.compile(r"^\s*([-*+] |\d+[.)] |#|\||>|<|```|~~~|$)")


def wrapped_lines(text):
    """Line numbers where a paragraph or list item carries on from the line above.

    Markdown joins such a line onto its predecessor, so it can only be a hard wrap.
    Fenced code is skipped, and so is a line after one ending in a hard break.
    """
    found = []
    fenced = False
    previous = ""
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            previous = ""
            continue
        if fenced:
            continue
        opens_paragraph = previous.strip() and not previous.lstrip().startswith(("#", "|"))
        hard_break = previous.endswith(("  ", "\\"))
        if opens_paragraph and not hard_break and not BLOCK_START.match(line):
            found.append(number)
        previous = line
    return found


def branch_offense(name):
    """A reason the branch name is not allowed, or None."""
    lowered = name.lower()
    if any(agent in lowered for agent in AGENT_NAMES):
        return "branch name carries an agent or vendor name"
    return None


def author_offense(line):
    """A reason a 'Name <email>' author line is not the owner, or None."""
    match = re.fullmatch(r"(.*) <(.*)>", line.strip())
    if not match:
        return f"unreadable author line {line.strip()!r}"
    name, email = match.groups()
    if name != OWNER or email not in OWNER_EMAILS:
        return f"author {line.strip()!r} is not {OWNER} <{OWNER_EMAILS[0]}>"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--branch", help="the head branch name")
    parser.add_argument("--authors", type=Path,
                        help="a file of 'Name <email>' lines, one per commit")
    parser.add_argument("--body", type=Path, action="append", default=[],
                        help="a pull request, issue or comment body; also unwrapped")
    parser.add_argument("texts", nargs="*", type=Path,
                        help="files holding commit messages, titles or bodies")
    args = parser.parse_args(argv)

    problems = []
    for path in args.texts + args.body:
        for line, reason in offenses(path.read_text(encoding="utf-8")):
            problems.append(f"{path}:{line}: {reason}")
    for path in args.body:
        for line in wrapped_lines(path.read_text(encoding="utf-8")):
            problems.append(f"{path}:{line}: a hard wrap; write each paragraph on one line")
    if args.branch and (reason := branch_offense(args.branch)):
        problems.append(f"{args.branch}: {reason}")
    if args.authors:
        for line in args.authors.read_text(encoding="utf-8").splitlines():
            if line.strip() and (reason := author_offense(line)):
                problems.append(reason)

    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
