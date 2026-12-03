# -*- coding: utf-8 -*-
"""Update the FlyLowBeTools install folder from GitHub. IronPython only.

Uses pyRevit's own Git engine (LibGit2Sharp, through
pyrevit.coreutils.git), the same one `pyrevit extensions update` uses, so
no Git install or sign-in is needed (the repo is public).

Steps: find the Git folder the extension lives in, fetch its tracking
branch, and fast-forward to it with a hard reset only after
flylow_session.update.decide() has confirmed there are no local commits
and no edited files, so nothing local is ever lost.
"""
from flylow_session import update


def _libgit():
    from pyrevit.coreutils import git
    return git, git.libgit


def repo_root(start_dir):
    """Working folder of the Git repo containing start_dir, or None."""
    _, libgit = _libgit()
    found = libgit.Repository.Discover(start_dir)
    if not found:
        return None
    repo = libgit.Repository(found)
    try:
        return repo.Info.WorkingDirectory
    finally:
        repo.Dispose()


def sync(start_dir, logger=None):
    """Fetch and fast-forward. Returns (action, message):
    action is update.UPDATE / UP_TO_DATE / SKIP, or "failed"."""
    git, libgit = _libgit()
    root = repo_root(start_dir)
    if root is None:
        action, reason = update.decide(is_repo=False)
        return action, update.skipped_message(reason)
    try:
        info = git.get_repo(root)
        if info.repo.Head.TrackedBranch is None:
            action, reason = update.decide(tracking=False)
            return action, update.skipped_message(reason)
        info = git.git_fetch(info)
        repo = info.repo
        local = repo.Head.Tip
        remote = repo.Head.TrackedBranch.Tip
        divergence = repo.ObjectDatabase.CalculateHistoryDivergence(
            local, remote)
        ahead = divergence.AheadBy or 0
        behind = divergence.BehindBy or 0
        options = libgit.StatusOptions()
        options.IncludeUntracked = False
        dirty = repo.RetrieveStatus(options).IsDirty
        if logger is not None:
            logger.debug(u"Update: {0} ahead={1} behind={2} dirty={3}"
                         .format(root, ahead, behind, dirty))
        action, reason = update.decide(ahead=ahead, behind=behind,
                                       dirty=dirty)
        if action == update.SKIP:
            return action, update.skipped_message(reason)
        if action == update.UP_TO_DATE:
            return action, None
        changes = _new_changes(libgit, repo, local, remote)
        old_sha = local.Sha
        repo.Reset(libgit.ResetMode.Hard, remote)
        return action, update.updated_message(changes, old_sha, remote.Sha)
    except Exception as err:
        if logger is not None:
            logger.debug(u"Update failed: {0}".format(err))
        return "failed", update.failed_message(err)


def behind_by(start_dir, logger=None):
    """Fetch only, and count the commits GitHub has that the install
    folder doesn't. Never changes a file or the checked-out commit.
    Returns the count (0 when up to date), or None when it can't tell:
    not a Git install, no tracking branch, offline, or any error.

    Safe to run off Revit's main thread: no Revit API calls."""
    try:
        git, libgit = _libgit()
        root = repo_root(start_dir)
        if root is None:
            return None
        info = git.get_repo(root)
        if info.repo.Head.TrackedBranch is None:
            return None
        info = git.git_fetch(info)
        if info is None:
            return None
        repo = info.repo
        try:
            divergence = repo.ObjectDatabase.CalculateHistoryDivergence(
                repo.Head.Tip, repo.Head.TrackedBranch.Tip)
            behind = divergence.BehindBy or 0
        finally:
            repo.Dispose()
        if logger is not None:
            logger.debug(u"Update check: {0} behind={1}".format(root, behind))
        return behind
    except Exception as err:
        if logger is not None:
            logger.debug(u"Update check failed: {0}".format(err))
        return None


def _new_changes(libgit, repo, local, remote):
    """One-line messages of the commits between local and remote,
    newest first. Merge commits are left out."""
    try:
        query = libgit.CommitFilter()
        query.IncludeReachableFrom = remote
        query.ExcludeReachableFrom = local
        query.SortBy = libgit.CommitSortStrategies.Time
        return [c.MessageShort for c in repo.Commits.QueryBy(query)
                if len(list(c.Parents)) < 2]
    except Exception:
        return []
