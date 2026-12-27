#!/usr/bin/env python3
"""Merge upstream Mole changes into Void and prepare a review branch.

The merge keeps Void's version wherever both sides changed the same lines,
keeps files that Void deleted deleted, skips new upstream files that belong
to tooling Void removed, and renames new upstream mole naming to Void naming.

Run from a clean checkout of main:

    python3 scripts/sync_upstream.py

The script leaves the merge commit on automation/upstream-sync (or the
--work-branch value). It does not push. The upstream-sync workflow runs this
on macos-latest, tests the result, then pushes the branch and opens a PR.
"""

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_UPSTREAM_URL = "https://github.com/tw93/Mole.git"
DEFAULT_UPSTREAM_REF = "main"
DEFAULT_WORK_BRANCH = "automation/upstream-sync"

# New upstream files that would restore tooling, docs or translations Void
# removed. Existing paths are not matched: they stay under the merge rules.
SKIP_NEW_PATTERNS = (
    r"^\.agents/",
    r"^\.claude/",
    r"^\.claude-plugin/",
    r"^\.cursor/",
    r"^\.githooks/",
    r"^\.github/",
    r"^docs/",
    r"^plugins/",
    r"^skills/",
    r"^README_.*\.md$",
    r"^(AGENTS\.md|CONTRIBUTING\.md|CONTRIBUTORS\.svg|SECURITY\.md|SECURITY_AUDIT\.md|SYNC\.md|TRADEMARK\.md|flake\.lock|gemini-extension\.json|llms\.txt)$",
    r".*\.nix$",
    r"^scripts/(audit_.*|check_guidance_budget\.py|check_source_bans\.py|release_.*|risk_tier\.py|test_nix_package\.py)$",
    r"^tests/(audit_.*|test_audit_.*|release_.*|scripts\.bats|format_on_edit_hook\.bats|.*ledger.*|.*risk_tier.*|.*guidance_budget.*|.*skill_commands.*|.*destructive_sink.*|.*source_bans.*|.*nix.*)$",
)
SKIP_NEW_RES = tuple(re.compile(pattern) for pattern in SKIP_NEW_PATTERNS)

# Text files converted from upstream mole naming to Void naming after merge.
REBRAND_ROOTS = ("lib", "bin", "cmd", "internal", "scripts", "tests")
REBRAND_FILES = ("install.sh", "void", "vo", "Makefile")
# This script documents and matches the upstream Mole names on purpose.
REBRAND_SKIP = {Path("scripts/sync_upstream.py")}

# Files Void rewrote for itself. Upstream changes to them are always skipped.
KEEP_OURS_FILES = ("README.md", "scripts/check.sh")

REBRAND_RES = (
    # Upstream's short command name and its `mo.*` paths are `vo` in Void.
    # The word guards leave names such as "more" and "MO_DEBUG" alone.
    (re.compile(r"(?<![A-Za-z0-9_])mo(?![A-Za-z0-9_])"), "vo"),
    (re.compile(r"(?<![A-Za-z])MOLE(?![a-z])"), "VOID"),
    (re.compile(r"(?<![A-Za-z])Mole(?![a-z])"), "Void"),
    (re.compile(r"(?<![A-Za-z])mole(?![a-z])"), "void"),
    (re.compile(r"(?<![A-Za-z0-9_])MO_"), "VO_"),
)

GO_PATH_RE = re.compile(r"^(cmd/|internal/|go\.mod$|go\.sum$)")

# Files that get the naming-normalizing merge driver during the 3-way merge.
MERGE_DRIVER_PATTERNS = (
    "lib/**",
    "bin/**",
    "cmd/**",
    "internal/**",
    "scripts/**",
    "tests/**",
    "install.sh",
    "void",
    "vo",
    "Makefile",
)
ATTRIBUTES_START = "# >>> void upstream sync merge driver >>>"
ATTRIBUTES_END = "# <<< void upstream sync merge driver <<<"


class SyncError(RuntimeError):
    pass


def git(*args, check=True):
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if check and result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise SyncError("git %s failed: %s" % (" ".join(args), detail))
    return result


def git_out(*args):
    return git(*args).stdout.strip()


def nul_paths(*args):
    output = git(*args).stdout
    return [path for path in output.split("\0") if path]


def unmerged_paths():
    return nul_paths("diff", "--name-only", "--diff-filter=U", "-z")


def tracked_in_head(path):
    return git("cat-file", "-e", "HEAD:%s" % path, check=False).returncode == 0


def write_outputs(**values):
    output_path = os.environ.get("GITHUB_OUTPUT")
    if not output_path:
        return
    with open(output_path, "a", encoding="utf-8") as handle:
        for key, value in values.items():
            handle.write("%s=%s\n" % (key, value))


def rebrand_text(text):
    for pattern, replacement in REBRAND_RES:
        text = pattern.sub(replacement, text)
    return text


def rebrand_tree():
    changed = []
    staged = nul_paths("diff", "--cached", "--name-only", "-z", "HEAD")
    roots = tuple(name + "/" for name in REBRAND_ROOTS)
    for rel_str in sorted(staged):
        if not (rel_str in REBRAND_FILES or rel_str.startswith(roots)):
            continue
        rel = Path(rel_str)
        if rel in REBRAND_SKIP:
            continue
        full = ROOT / rel
        if not full.is_file() or full.is_symlink():
            continue
        data = full.read_bytes()
        if b"\0" in data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        updated = rebrand_text(text)
        if updated != text:
            full.write_text(updated, encoding="utf-8")
            changed.append(rel)
    return changed


def display_path(repo_path):
    """Undo git's shell quoting of a merge driver %P path."""
    try:
        parts = shlex.split(repo_path)
    except ValueError:
        return repo_path
    return parts[0] if len(parts) == 1 else repo_path


def driver_conflicts_path():
    """File where the merge driver records files it kept whole on a conflict."""
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "void-sync-driver-conflicts"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    path = Path(result.stdout.strip())
    return path if path.is_absolute() else ROOT / path


def merge_driver(ours_path, base_path, theirs_path, _marker, repo_path):
    """git merge driver: rebrand base and upstream, then merge, keeping ours on conflicts."""
    ours = Path(ours_path)
    try:
        ours_bytes = ours.read_bytes()
        base_bytes = Path(base_path).read_bytes()
        theirs_bytes = Path(theirs_path).read_bytes()
    except OSError:
        return 0
    if b"\0" in ours_bytes or b"\0" in base_bytes or b"\0" in theirs_bytes:
        return 0  # Binary file: keep Void's copy.
    try:
        base_text = rebrand_text(base_bytes.decode("utf-8"))
        theirs_text = rebrand_text(theirs_bytes.decode("utf-8"))
    except UnicodeDecodeError:
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        base_file = Path(tmp) / "base"
        theirs_file = Path(tmp) / "theirs"
        base_file.write_bytes(base_text.encode("utf-8"))
        theirs_file.write_bytes(theirs_text.encode("utf-8"))
        result = subprocess.run(
            ["git", "merge-file", "-p", str(ours), str(base_file), str(theirs_file)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    if result.returncode != 0:
        print("warning: merge-file failed for %s; keeping Void's copy" % repo_path, file=sys.stderr)
        name = display_path(repo_path)
        if name not in KEEP_OURS_FILES:
            with open(driver_conflicts_path(), "a", encoding="utf-8") as handle:
                handle.write(name + "\n")
        return 0
    ours.write_bytes(result.stdout)
    return 0


def install_merge_attributes():
    attr_path = Path(git_out("rev-parse", "--git-path", "info/attributes"))
    if not attr_path.is_absolute():
        attr_path = ROOT / attr_path
    original = attr_path.read_bytes() if attr_path.exists() else None
    text = original.decode("utf-8", "replace") if original is not None else ""
    cleaned = re.sub(
        r"\n?" + re.escape(ATTRIBUTES_START) + r".*?" + re.escape(ATTRIBUTES_END) + r"\n?",
        "\n",
        text,
        flags=re.S,
    ).strip("\n")
    lines = [ATTRIBUTES_START]
    lines.extend("%s merge=void-naming" % pattern for pattern in MERGE_DRIVER_PATTERNS)
    lines.append(ATTRIBUTES_END)
    block = "\n".join(lines) + "\n"
    attr_path.parent.mkdir(parents=True, exist_ok=True)
    attr_path.write_text((cleaned + "\n" if cleaned else "") + block, encoding="utf-8")
    return attr_path, original


def restore_merge_attributes(state):
    attr_path, original = state
    if original is None:
        try:
            attr_path.unlink()
        except FileNotFoundError:
            pass
    else:
        attr_path.write_bytes(original)


def keep_owned_files():
    kept = []
    for path in KEEP_OURS_FILES:
        if git("diff", "--cached", "--quiet", "HEAD", "--", path, check=False).returncode != 0:
            git("checkout", "HEAD", "--", path)
            kept.append(path)
    return kept


def resolve_remaining_conflicts():
    paths = unmerged_paths()
    for path in paths:
        if tracked_in_head(path):
            # Added or modified by Void: keep Void's copy.
            git("checkout", "HEAD", "--", path)
        else:
            # Deleted by Void: keep it deleted, even if upstream changed it.
            git("rm", "-q", "-f", "--ignore-unmatch", "--", path)
    if unmerged_paths():
        raise SyncError("unmerged paths remain after conflict resolution")
    return paths


def remove_skipped_new_files():
    added = nul_paths("diff", "--cached", "--name-only", "--diff-filter=A", "--no-renames", "-z", "HEAD")
    removed = []
    for path in added:
        if any(pattern.search(path) for pattern in SKIP_NEW_RES):
            git("rm", "-q", "-f", "--ignore-unmatch", "--", path)
            removed.append(path)
    return removed


def refresh_prebuilt_if_needed():
    changed = nul_paths("diff", "--cached", "--name-only", "-z", "HEAD")
    go_touched = any(
        GO_PATH_RE.match(path) and not path.endswith("_test.go")
        for path in changed
    )
    if not go_touched:
        return False
    if shutil.which("go") is None:
        print("warning: Go is not installed; skipped refreshing prebuilt helpers.")
        return False
    if shutil.which("make") is None:
        print("warning: make is not installed; skipped refreshing prebuilt helpers.")
        return False
    result = subprocess.run(
        ["make", "prebuilt-arm64"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if result.returncode != 0:
        raise SyncError("make prebuilt-arm64 failed:\n%s" % result.stdout.strip())
    git("add", "--", "prebuilt/darwin-arm64/analyze-go", "prebuilt/darwin-arm64/status-go")
    return True


def abort_merge(base_sha, original):
    if git("rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0:
        if git("merge", "--abort", check=False).returncode != 0:
            git("reset", "-q", "--hard", base_sha)
    if original == "HEAD":
        git("checkout", "-q", "--detach", base_sha, check=False)
    elif original:
        git("checkout", "-q", original, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--upstream-url", default=DEFAULT_UPSTREAM_URL)
    parser.add_argument("--upstream-ref", default=DEFAULT_UPSTREAM_REF)
    parser.add_argument("--work-branch", default=DEFAULT_WORK_BRANCH)
    parser.add_argument("--merge-driver", nargs=5, metavar=("OURS", "BASE", "THEIRS", "MARKER", "PATH"))
    args = parser.parse_args()

    if args.merge_driver:
        return merge_driver(*args.merge_driver)

    if git("rev-parse", "--is-inside-work-tree", check=False).returncode != 0:
        raise SyncError("run this script from a clone of the Void repository")
    if git("status", "--porcelain").stdout.strip():
        raise SyncError("the working tree must be clean before syncing upstream")

    original = git_out("rev-parse", "--abbrev-ref", "HEAD")
    base_sha = git_out("rev-parse", "HEAD")

    fetch = git("fetch", "--no-tags", args.upstream_url, args.upstream_ref, check=False)
    if fetch.returncode != 0:
        raise SyncError("could not fetch upstream: %s" % (fetch.stderr or fetch.stdout).strip())
    upstream_sha = git_out("rev-parse", "FETCH_HEAD")

    if git("merge-base", "--is-ancestor", upstream_sha, base_sha, check=False).returncode == 0:
        print("Upstream %s is already merged; nothing to do." % upstream_sha[:7])
        write_outputs(
            changed="false",
            branch=args.work_branch,
            upstream=upstream_sha,
            upstream_short=upstream_sha[:7],
            commits="0",
        )
        return 0

    commit_count = git_out("rev-list", "--count", "%s..%s" % (base_sha, upstream_sha))
    print("Upstream %s has %s commit(s) not in Void." % (upstream_sha[:7], commit_count))

    git("checkout", "-q", "-B", args.work_branch, base_sha)
    try:
        # Git passes %O (base), %A (ours), %B (theirs). The driver takes ours first.
        driver = 'python3 "%s" --merge-driver "%%A" "%%O" "%%B" "%%L" "%%P"' % (ROOT / "scripts/sync_upstream.py")
        conflicts_file = driver_conflicts_path()
        try:
            conflicts_file.unlink()
        except FileNotFoundError:
            pass
        attributes = install_merge_attributes()
        try:
            merge = git(
                "-c",
                "merge.void-naming.name=Void naming",
                "-c",
                "merge.void-naming.driver=" + driver,
                "merge",
                "--no-commit",
                "--no-ff",
                "-X",
                "ours",
                upstream_sha,
                check=False,
            )
        finally:
            restore_merge_attributes(attributes)
        conflicts = unmerged_paths()
        driver_conflicts = []
        if conflicts_file.exists():
            driver_conflicts = [
                line for line in conflicts_file.read_text(encoding="utf-8").splitlines() if line
            ]
        if merge.returncode not in (0, 1) or (merge.returncode == 1 and not conflicts):
            detail = (merge.stderr or merge.stdout).strip()
            raise SyncError("git merge failed: %s" % detail)

        resolved = resolve_remaining_conflicts()
        kept = keep_owned_files()
        skipped = remove_skipped_new_files()
        renamed = rebrand_tree()
        if renamed:
            git("add", "--", *[str(path) for path in renamed])
        prebuilt = refresh_prebuilt_if_needed()

        if git("diff", "--cached", "--quiet", "HEAD", check=False).returncode == 0:
            abort_merge(base_sha, original)
            print("Upstream changes were all skipped or matched Void; nothing to merge.")
            write_outputs(
                changed="false",
                branch=args.work_branch,
                upstream=upstream_sha,
                upstream_short=upstream_sha[:7],
                commits=commit_count,
            )
            return 0

        message = (
            "Merge upstream Mole updates\n\n"
            "Automated merge of tw93/Mole %s at %s.\n"
            "Conflicts keep Void's version, files deleted by Void stay deleted, and\n"
            "new upstream mole naming is renamed to Void naming.\n"
            % (args.upstream_ref, upstream_sha[:12])
        )
        commit = git("commit", "-q", "-m", message, check=False)
        if commit.returncode != 0:
            detail = (commit.stderr or commit.stdout).strip()
            raise SyncError("could not create the merge commit (check git user.name and user.email): %s" % detail)
    except BaseException:
        abort_merge(base_sha, original)
        raise

    if resolved:
        print("Kept Void's side for %d conflict(s): %s" % (len(resolved), ", ".join(resolved)))
    if driver_conflicts:
        print(
            "Kept Void's whole file for %d merge conflict(s): %s"
            % (len(driver_conflicts), ", ".join(driver_conflicts))
        )
    if kept:
        print("Kept Void's files: %s" % ", ".join(kept))
    if skipped:
        print("Skipped %d new upstream file(s) for removed tooling." % len(skipped))
    if renamed:
        print("Renamed upstream mole naming in %d file(s)." % len(renamed))
    if prebuilt:
        print("Refreshed prebuilt Apple Silicon helpers.")
    print("Created %s: merge commit %s." % (args.work_branch, git_out("rev-parse", "--short", "HEAD")))

    write_outputs(
        changed="true",
        branch=args.work_branch,
        upstream=upstream_sha,
        upstream_short=upstream_sha[:7],
        commits=commit_count,
        skipped=str(len(skipped)),
        renamed=str(len(renamed)),
        prebuilt="true" if prebuilt else "false",
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SyncError as exc:
        print("error: %s" % exc, file=sys.stderr)
        sys.exit(1)
