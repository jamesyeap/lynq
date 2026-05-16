from github import Github, GithubException


def get_github_client(token: str) -> Github:
    return Github(token)


def validate_token(token: str) -> str:
    client = get_github_client(token)
    try:
        return client.get_user().login
    except GithubException as exc:
        raise ValueError(
            f"Invalid GitHub token: {exc.data.get('message', str(exc))}"
        ) from exc


def ensure_repo_exists(token: str, repo_name: str) -> str:
    if "/" not in repo_name:
        raise ValueError(
            f"repo_name must be in 'owner/repo' format, got: {repo_name!r}"
        )

    owner, name = repo_name.split("/", 1)
    client = get_github_client(token)

    try:
        repo = client.get_repo(repo_name)
        return repo.clone_url
    except GithubException:
        user = client.get_user()
        repo = user.create_repo(name, private=True, auto_init=False)
        return repo.clone_url


def get_clone_url(token: str, repo_name: str) -> str:
    owner, repo = repo_name.split("/", 1)
    return f"https://{token}@github.com/{owner}/{repo}.git"
