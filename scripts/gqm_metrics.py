"""GQM metrics from the repository history (SE431 M3). Owner: Muhammad Abdullah.

Goal G2 in the SQAP asks whether we follow our own SCM and TDD rules. These
numbers come only from git, so anyone can re-run them on a fresh clone:

    git fetch --all --tags
    python scripts/gqm_metrics.py                       # whole history of HEAD
    python scripts/gqm_metrics.py m2-baseline..HEAD     # one milestone

Metrics (one row each):
  M2.1  commits per member (merge commits excluded)
  M2.2  test-first ratio: merged branches with a feat/fix commit whose failing
        test came first, either earlier on the same branch or (for a repair) as an
        already merged test commit naming the same DEF id
  M2.3  self-merge ratio: pull requests merged by the person who wrote the branch
  M2.4  merges into develop/main that were not pull requests (direct merges)
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - runs git with fixed arguments
import sys
from collections import Counter
from dataclasses import dataclass

# GitHub shows the same person under two names: the web UI writes the profile
# name, the command line writes user.name. Map both to one member.
MEMBERS = {
    "Waleed Tariq": "Waleed Tariq",
    "itswaleedtariq": "Waleed Tariq",
    "Abdullah Ijaz": "Muhammad Abdullah",
    "abdullahijaz5961": "Muhammad Abdullah",
    "Muhammad Abdullah": "Muhammad Abdullah",
    "Rashid": "Abdullah Rashid",
    "Abdrash12": "Abdullah Rashid",
    "Abdullah Rashid": "Abdullah Rashid",
}
SEP = "\x1f"
DEF_ID = re.compile(r"DEF-\d+")


def git(*args: str) -> str:
    # git from PATH with fixed sub-commands; nothing here comes from a user.
    return subprocess.run(["git", *args], check=True, capture_output=True,  # noqa: S603, S607
                          text=True, encoding="utf-8").stdout


def member(name: str) -> str:
    return MEMBERS.get(name, name)


@dataclass
class Commit:
    sha: str
    parents: list[str]
    author: str
    subject: str


def commits(rev_range: str) -> list[Commit]:
    out = git("log", "--reverse", f"--format=%H{SEP}%P{SEP}%an{SEP}%s", rev_range)
    result = []
    for line in out.splitlines():
        sha, parents, author, subject = line.split(SEP, 3)
        result.append(Commit(sha, parents.split(), member(author), subject))
    return result


def branch_commits(merge: Commit) -> list[Commit]:
    """Commits brought in by a merge: on the second parent, not on the first."""
    return [c for c in commits(f"{merge.parents[0]}..{merge.parents[1]}") if len(c.parents) == 1]


def main(rev_range: str) -> None:
    history = commits(rev_range)
    merges = [c for c in history if len(c.parents) == 2]
    plain = [c for c in history if len(c.parents) == 1]

    by_member = Counter(c.author for c in plain)
    tested_ids: set[str] = set()  # DEF ids named by test commits merged so far
    tdd_total = tdd_first = 0
    self_merged = prs = 0
    for m in merges:
        own = branch_commits(m)
        if not own:
            continue
        kinds = [c.subject.split("(", 1)[0].split(":", 1)[0] for c in own]
        if any(k in ("feat", "fix") for k in kinds):
            tdd_total += 1
            first_code = next(i for i, k in enumerate(kinds) if k in ("feat", "fix"))
            code_ids = set(DEF_ID.findall(own[first_code].subject))
            if "test" in kinds[:first_code] or (code_ids and code_ids <= tested_ids):
                tdd_first += 1
        tested_ids |= {i for c in own if c.subject.startswith("test")
                       for i in DEF_ID.findall(c.subject)}
        if m.subject.startswith("Merge pull request"):
            prs += 1
            writer = Counter(c.author for c in own).most_common(1)[0][0]
            if m.author == writer:
                self_merged += 1
    direct = len(merges) - prs

    def pct(a: int, b: int) -> str:
        return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "n/a"

    print(f"# GQM repository metrics for `{rev_range}`\n")
    head = git("rev-parse", "--short", "HEAD").strip()
    print(f"Computed by `scripts/gqm_metrics.py` at commit `{head}`.\n")
    print("| Metric | Value |\n| --- | --- |")
    for name, count in sorted(by_member.items()):
        print(f"| M2.1 commits by {name} | {count} |")
    print(f"| M2.2 test-first ratio (branches with feat/fix) | {pct(tdd_first, tdd_total)} |")
    print(f"| M2.3 pull requests merged by their own author | {pct(self_merged, prs)} |")
    print(f"| M2.4 merges that were not pull requests | {direct} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "HEAD")
