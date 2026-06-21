"""Load local and GitHub repositories for scanning."""

from pathlib import Path
from shutil import rmtree
from subprocess import CalledProcessError, TimeoutExpired, run
from urllib.parse import urlparse

from sqlalchemy.engine import Engine

from devmentor.db.repositories import RepoMetadataRepository
from devmentor.repo.scanner import RepoScanner, RepoScanResult

DEFAULT_REPO_ROOT = Path("data/repos")


class RepoLoader:
    """Resolve a repository source, scan it, and persist basic metadata."""

    def __init__(
        self,
        repo_root: str | Path = DEFAULT_REPO_ROOT,
        scanner: RepoScanner | None = None,
        engine: Engine | None = None,
        clone_timeout_seconds: int = 120,
    ) -> None:
        self.repo_root = Path(repo_root)
        self.scanner = scanner or RepoScanner()
        self.metadata_repository = RepoMetadataRepository(engine=engine)
        self.clone_timeout_seconds = clone_timeout_seconds

    def load(self, source: str | Path, reuse_existing: bool = True) -> RepoScanResult:
        """Load a GitHub URL or local path, then return a repository scan result."""
        source_text = str(source)
        if self._is_github_url(source_text):
            repo_id = self._repo_id_from_github_url(source_text)
            local_path = self.repo_root / repo_id
            self._clone_github_repo(source_text, local_path, reuse_existing=reuse_existing)
        else:
            local_path = Path(source).expanduser().resolve()
            if not local_path.exists() or not local_path.is_dir():
                raise FileNotFoundError(f"Repository path does not exist: {local_path}")
            repo_id = self._repo_id_from_local_path(local_path)

        result = self.scanner.scan(repo_id=repo_id, local_path=local_path)
        self.metadata_repository.save_scan_result(source=source_text, result=result)
        return result

    def _clone_github_repo(self, url: str, target_path: Path, reuse_existing: bool) -> None:
        if target_path.exists():
            if reuse_existing:
                return
            raise FileExistsError(f"Repository already exists: {target_path}")

        target_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            run(
                ["git", "clone", "--depth", "1", url, str(target_path)],
                check=True,
                timeout=self.clone_timeout_seconds,
            )
        except TimeoutExpired as exc:
            self._remove_partial_clone(target_path)
            raise TimeoutError(f"Timed out cloning repository: {url}") from exc
        except CalledProcessError as exc:
            self._remove_partial_clone(target_path)
            raise RuntimeError(f"Failed to clone repository: {url}") from exc

    def _is_github_url(self, source: str) -> bool:
        parsed = urlparse(source)
        return parsed.scheme in {"http", "https"} and parsed.netloc.lower() == "github.com"

    def _repo_id_from_github_url(self, url: str) -> str:
        parsed = urlparse(url)
        path_parts = [part for part in parsed.path.strip("/").split("/") if part]
        if len(path_parts) < 2:
            raise ValueError(f"GitHub URL must include owner and repo: {url}")

        owner = self._slugify(path_parts[0])
        repo_name = self._slugify(path_parts[1].removesuffix(".git"))
        return f"{owner}__{repo_name}"

    def _repo_id_from_local_path(self, path: Path) -> str:
        return self._slugify(path.name)

    def _slugify(self, value: str) -> str:
        safe_chars = [char.lower() if char.isalnum() else "-" for char in value]
        slug = "".join(safe_chars).strip("-")
        while "--" in slug:
            slug = slug.replace("--", "-")
        if not slug:
            raise ValueError(f"Could not derive a repository id from: {value}")
        return slug

    def _remove_partial_clone(self, target_path: Path) -> None:
        if target_path.exists():
            rmtree(target_path)
