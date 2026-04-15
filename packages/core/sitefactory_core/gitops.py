import shutil
import subprocess
from pathlib import Path

from .config import get_settings


class GitCommandError(RuntimeError):
    pass


def _git(args: list[str], cwd: Path, check: bool = False) -> subprocess.CompletedProcess:
    proc = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, check=False)
    if check and proc.returncode != 0:
        raise GitCommandError(proc.stderr.strip() or proc.stdout.strip() or 'git command failed')
    return proc


def ensure_repo_initialized(repo_dir: Path, title: str) -> None:
    settings = get_settings()
    repo_dir.mkdir(parents=True, exist_ok=True)
    if not (repo_dir / '.git').exists():
        _git(['init', '-b', 'main'], repo_dir, check=True)
        _git(['config', 'user.name', settings.git_user_name], repo_dir, check=True)
        _git(['config', 'user.email', settings.git_user_email], repo_dir, check=True)
        (repo_dir / 'README.md').write_text(f'# {title}\n', encoding='utf-8')
        _git(['add', '.'], repo_dir, check=True)
        _git(['commit', '-m', 'chore: initialize project'], repo_dir, check=True)


def create_worktree(repo_dir: Path, worktree_dir: Path, branch: str) -> None:
    if worktree_dir.exists():
        shutil.rmtree(worktree_dir)
    _git(['worktree', 'prune'], repo_dir)
    proc = _git(['worktree', 'add', '-B', branch, str(worktree_dir), 'main'], repo_dir)
    if proc.returncode != 0:
        shutil.copytree(repo_dir, worktree_dir, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git'))
        _git(['checkout', '-B', branch], repo_dir, check=True)


def commit_all(worktree_dir: Path, message: str) -> str:
    settings = get_settings()
    _git(['config', 'user.name', settings.git_user_name], worktree_dir, check=True)
    _git(['config', 'user.email', settings.git_user_email], worktree_dir, check=True)
    _git(['add', '.'], worktree_dir, check=True)
    status = _git(['status', '--porcelain'], worktree_dir, check=True)
    if not status.stdout.strip():
        sha = _git(['rev-parse', 'HEAD'], worktree_dir, check=True)
        return sha.stdout.strip()
    _git(['commit', '-m', message], worktree_dir, check=True)
    sha = _git(['rev-parse', 'HEAD'], worktree_dir, check=True)
    return sha.stdout.strip()


def merge_branch_to_main(repo_dir: Path, branch: str) -> str:
    _git(['checkout', 'main'], repo_dir, check=True)
    _git(['merge', '--ff-only', branch], repo_dir, check=True)
    sha = _git(['rev-parse', 'HEAD'], repo_dir, check=True)
    return sha.stdout.strip()


def remove_worktree(repo_dir: Path, worktree_dir: Path) -> None:
    _git(['worktree', 'remove', '--force', str(worktree_dir)], repo_dir)


def push_branch(repo_dir: Path, remote_url: str, branch: str, token: str) -> None:
    if not remote_url or not token:
        return
    safe_remote = remote_url.replace('https://', f'https://x-access-token:{token}@')
    existing = _git(['remote'], repo_dir)
    if 'origin' not in existing.stdout.split():
        _git(['remote', 'add', 'origin', safe_remote], repo_dir, check=True)
    else:
        _git(['remote', 'set-url', 'origin', safe_remote], repo_dir, check=True)
    _git(['push', '-u', 'origin', branch], repo_dir, check=True)
