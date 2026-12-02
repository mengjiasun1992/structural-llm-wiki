"""The wiki's git repository: its remote and default branch, for the scripts that
publish (sllmwiki publish) and release (sllmwiki release)."""

import subprocess


def git(root, *args):
    """git's output in root, stripped; '' when it fails, or when there's no git to run."""
    try:
        p = subprocess.run(['git', *args], cwd=root, capture_output=True, text=True)
    except OSError:  # pragma: no cover (no git)
        return ''
    return p.stdout.strip() if p.returncode == 0 else ''


def has_remote(root):
    return 'origin' in git(root, 'remote').split()


def base_ref(root):
    """What a run's branch is compared with: origin's default branch, or without a remote the local one."""
    name = default_branch(root)
    return f'origin/{name}' if has_remote(root) else name


def show(root, ref, path):
    """path's text at ref, or None when git, the ref or the file isn't there."""
    try:
        p = subprocess.run(['git', 'show', f'{ref}:{path}'], cwd=root, capture_output=True, text=True)
    except OSError:  # pragma: no cover (no git)
        return None
    return p.stdout if p.returncode == 0 else None


def default_branch(root):
    """origin's default branch (origin/HEAD, else mainline, main or master); without a remote, the current branch."""
    if has_remote(root):
        head = git(root, 'symbolic-ref', '--quiet', 'refs/remotes/origin/HEAD')
        if head:
            return head.rsplit('/', 1)[1]
        for name in ('mainline', 'main', 'master'):
            if git(root, 'rev-parse', '--verify', '--quiet', f'refs/remotes/origin/{name}'):
                return name
    return git(root, 'rev-parse', '--abbrev-ref', 'HEAD')
