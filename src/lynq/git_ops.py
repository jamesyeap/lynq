import json
from pathlib import Path

from git import InvalidGitRepositoryError, Repo


def init_or_open_repo(path: Path) -> Repo:
    path.mkdir(parents=True, exist_ok=True)
    try:
        return Repo(path)
    except InvalidGitRepositoryError:
        return Repo.init(path)


def write_profile_file(repo_path: Path, profile_name: str, bookmarks: dict) -> Path:
    output_path = repo_path / f"{profile_name}.json"
    output_path.write_text(
        json.dumps(bookmarks, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path


def commit_profiles(repo: Repo, profile_names: list[str], message: str) -> str:
    for name in profile_names:
        repo.index.add([f"{name}.json"])

    has_head = not repo.head.is_detached if not repo.bare else False
    try:
        repo.head.commit  # raises if no commits yet
        has_commits = True
    except ValueError:
        has_commits = False

    if has_commits and not repo.index.diff("HEAD") and not repo.index.diff(None):
        return repo.head.commit.hexsha

    commit = repo.index.commit(message)
    return commit.hexsha


def set_remote(repo: Repo, name: str, url: str) -> None:
    existing = [r.name for r in repo.remotes]
    if name in existing:
        repo.remotes[name].set_url(url)
    else:
        repo.create_remote(name, url)


def push_to_remote(repo: Repo, remote_name: str = "origin") -> None:
    remote_names = [r.name for r in repo.remotes]
    if remote_name not in remote_names:
        raise ValueError(
            f"Remote '{remote_name}' does not exist. "
            f"Available remotes: {remote_names}"
        )
    repo.remotes[remote_name].push()
