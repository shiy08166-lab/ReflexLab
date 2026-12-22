"""Check isolation before running a batch of live publication jobs."""
from pathlib import Path
from .agent import call, require


def check_worktrees(paths, base, files):
    roots = [Path(p).resolve(strict=True) for p in paths]
    require(bool(roots) and len(set(roots)) == len(roots), "Duplicate or empty batch")
    for root in roots:
        def git(*args):
            return call("git", *args, cwd=root)

        require(Path(git("rev-parse", "--show-toplevel")).resolve() == root,
                "Not a checkout root")
        require(git("rev-parse", "HEAD") == base, "Unexpected base")
        require(not git("status", "--porcelain"), "Dirty checkout")
        for name in files:
            dest = root / name
            require(dest.resolve() == dest and dest.is_relative_to(root)
                    and not dest.exists() and not dest.is_symlink(), "Expected new files")
    return roots
