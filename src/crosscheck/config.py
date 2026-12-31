"""Runtime configuration, read from the environment once."""

from __future__ import annotations

import importlib
import math
import os
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path

TokenEntry = tuple[str, str, str, frozenset[str] | None]


# Packaged copy of config/receipt-public-key.pem: verification must work from any
# working directory and from an installed wheel that does not ship ``config/``.
_BUNDLED_RECEIPT_PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAW5N2CKRml2rKF3mIch4z8Vmi2BncbGJTdEwnwT5zf9s=
-----END PUBLIC KEY-----"""


def bundled_receipt_public_key() -> str:
    """Public key shipped with the project for verifying hosted-service receipts."""
    return _BUNDLED_RECEIPT_PUBLIC_KEY + "\n"


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return int(raw) if raw else default


def _float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    return float(raw) if raw else default


def _resolve_web_dir() -> Path:
    """Resolve web_dir: prefer CWD `web`, else package resource, else fallback to `web` env.

    Priority:
      1. CROSSCHECK_WEB environment variable (if set, even to empty string)
      2. CWD `web/` directory (exists in repo source or installed when extracted)
      3. Package resource `crosscheck/web/` from installed wheel (importlib.resources)
      4. Fallback to `web/` relative to CWD
    """
    # Honor CROSSCHECK_WEB env override (must be respected even if empty/whitespace)
    web_env = os.environ.get("CROSSCHECK_WEB")
    if web_env is not None and web_env.strip() != "":
        return Path(web_env.strip())

    # Prefer CWD `web` if it exists (editable/dev/live repo source)
    cwd_web = Path("web")
    if cwd_web.is_dir():
        return cwd_web

    # Fall back to package resource (installed wheel)
    try:
        pkg_web = importlib.resources.files("crosscheck") / "web"
        if pkg_web.is_dir():
            return Path(str(pkg_web))
    except (ModuleNotFoundError, ImportError, TypeError):
        # importlib.resources may fail outside of a package; ignore and continue
        pass

    # Last resort: default to `web` relative to CWD
    return Path("web")

# Workspace names appear in SQLite file names and state-directory paths, so they
# are restricted to a conservative identifier alphabet with a bounded length.
WORKSPACE_RE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def validate_workspace(workspace: str) -> str:
    """Validate and return a workspace name (the empty string means default).

    Empty is the backward-compatible single-tenant default. Non-empty workspace
    names must match ``[A-Za-z0-9_-]{1,64}`` so they can never contain path
    separators, ``..``, whitespace or control characters.
    """
    if not isinstance(workspace, str):
        raise ValueError("invalid workspace: must be a string")
    if workspace == "":
        return ""
    if not WORKSPACE_RE.fullmatch(workspace):
        raise ValueError(
            f"invalid workspace {workspace!r}: expected 1-64 characters from "
            "[A-Za-z0-9_-] (no spaces, separators, '..' or control characters)"
        )
    return workspace


def scope_db_path(path: str, workspace: str) -> str:
    """Return the SQLite path for *workspace*, namespaced deterministically.

    The empty workspace returns *path* unchanged. Non-URI paths append
    ``_<workspace>``. ``:memory:`` and SQLite in-memory URIs resolve to one
    deterministic shared-cache in-memory URI per workspace so separate stores
    (and repeated Settings property access) share the same in-memory database
    without creating a file in the current directory. File-backed ``file:``
    URIs scope only the path component (before ``?`` and ``#``) and preserve
    the query string and fragment.
    """
    ws = validate_workspace(workspace)
    if not ws:
        return path
    if path in (":memory:", ""):
        return f"file:crosscheck-mem-{ws}?mode=memory&cache=shared"
    if path.startswith("file:"):
        uri_rest = path[len("file:"):]
        # Split fragment from path+query (SQLite ignores fragments)
        if "#" in uri_rest:
            path_query, fragment = uri_rest.split("#", 1)
        else:
            path_query = uri_rest
            fragment = None
        # Split query from path
        if "?" in path_query:
            location, query = path_query.split("?", 1)
        else:
            location = path_query
            query = None
        # Handle in-memory cases — replace entirely with canonical form
        if location == ":memory:" or (
            location == "" and "mode=memory" in (query or "")
        ):
            return f"file:crosscheck-mem-{ws}?mode=memory&cache=shared"
        # Namespace the path component only (before ? and #)
        scoped_location = f"{location}_{ws}"
        # Reassemble preserving query and fragment
        result = f"file:{scoped_location}"
        if query is not None:
            result += f"?{query}"
        if fragment is not None:
            result += f"#{fragment}"
        return result
    return f"{path}_{ws}"


def scope_data_dir(data_dir: str | os.PathLike[str], workspace: str) -> Path:
    """Return the state directory for *workspace* (``<data_dir>/workspaces/<ws>``).

    With an empty workspace this is exactly ``Path(data_dir)`` so existing
    deployments and tests keep the historical shared layout.
    """
    root = Path(data_dir)
    ws = validate_workspace(workspace)
    return root / "workspaces" / ws if ws else root


# API worker threads can ask for the same dataset's DuckDB cache at the same moment
# (for example the first two runs on a fresh checkout). Serialise those builds with a
# thread lock plus a per-target OS file lock so separate processes sharing data_dir
# also build once, then publish atomically via os.replace.
_DUCKDB_BUILD_LOCK = threading.Lock()


@contextmanager
def _duckdb_cache_lock(target: Path) -> Iterator[None]:
    target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = target.with_name(f".{target.name}.lock")
    with _DUCKDB_BUILD_LOCK, open(lock_path, "a+", encoding="utf-8") as handle:
        flock = None
        try:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            flock = fcntl
        except ImportError:  # non-POSIX: the thread lock still serialises this process
            pass
        try:
            yield
        finally:
            if flock is not None:
                with suppress(OSError):
                    flock.flock(handle.fileno(), flock.LOCK_UN)


@dataclass(frozen=True)
class Settings:
    """Everything tunable in one place. Tests construct their own Settings."""

    db_path: str = os.environ.get("CROSSCHECK_DB", "crosscheck.db")
    dataset_path: str = os.environ.get("CROSSCHECK_DATASET", "data/demo")
    metric_contracts: str = os.environ.get("CROSSCHECK_METRIC_CONTRACTS", "")
    duckdb_path: str = os.environ.get("CROSSCHECK_DUCKDB", "")
    # The API resolves the automatic DuckDB cache per dataset; direct callers
    # keep the SQLite default unless they ensured a DuckDB path themselves.
    auto_duckdb: bool = False
    postgres_dsn: str = os.environ.get("CROSSCHECK_POSTGRES_DSN", "")
    data_dir: str = os.environ.get("CROSSCHECK_DATA_DIR", "var")
    # Model gateway: empty base URL means the deterministic offline policy.
    model_base_url: str = os.environ.get("CROSSCHECK_MODEL_BASE_URL", "")
    model_api_key: str = os.environ.get("CROSSCHECK_MODEL_API_KEY", "")
    model_name: str = os.environ.get("CROSSCHECK_MODEL", "gpt-4o-mini")
    model_timeout_s: float = _float("CROSSCHECK_MODEL_TIMEOUT", 30.0)
    model_api: str = os.environ.get("CROSSCHECK_MODEL_API", "chat")
    # Budgets are per run.
    max_model_calls: int = _int("CROSSCHECK_MAX_MODEL_CALLS", 24)
    max_tool_calls: int = _int("CROSSCHECK_MAX_TOOL_CALLS", 24)
    max_tokens: int = _int("CROSSCHECK_MAX_TOKENS", 60_000)
    max_wall_seconds: float = _float("CROSSCHECK_MAX_WALL_SECONDS", 120.0)
    max_retries: int = _int("CROSSCHECK_MAX_RETRIES", 5)
    # Fail closed when an online model fails: an explicit "policy" opt-in is
    # required before substituting the deterministic offline policy.
    model_fallback: str = os.environ.get("CROSSCHECK_MODEL_FALLBACK", "none")
    rate_limit: int = _int("CROSSCHECK_RATE_LIMIT", 120)
    run_workers: int = _int("CROSSCHECK_RUN_WORKERS", 2)
    max_streams: int = _int("CROSSCHECK_MAX_STREAMS", 8)
    log_format: str = os.environ.get("CROSSCHECK_LOG_FORMAT", "text")
    api_token: str = os.environ.get("CROSSCHECK_API_TOKEN", "")
    read_token: str = os.environ.get("CROSSCHECK_READ_TOKEN", "")
    actor: str = os.environ.get("CROSSCHECK_ACTOR", "")
    allow_local_datasets: bool = os.environ.get("CROSSCHECK_ALLOW_LOCAL_DATASETS") == "1"
    trust_proxy: bool = os.environ.get("CROSSCHECK_TRUST_PROXY") == "1"
    receipt_key: str = os.environ.get("CROSSCHECK_RECEIPT_KEY", "")
    approved_definitions: str = os.environ.get("CROSSCHECK_APPROVED_DEFINITIONS", "")
    reconciliation_path: str = os.environ.get("CROSSCHECK_RECONCILIATION", "")
    # An independently extracted dataset (CSV dir/file or SQLite file) whose
    # canonical recompute must agree with the answer before acceptance.
    oracle_dataset: str = os.environ.get("CROSSCHECK_ORACLE_DATASET", "")
    oracle_pg_dsn: str = os.environ.get("CROSSCHECK_ORACLE_PG_DSN", "")
    require_oracle: bool = os.environ.get("CROSSCHECK_REQUIRE_ORACLE") == "1"
    # Agreement rule shared by protocol, adjudication and receipt verification.
    # Defaults preserve the original one-cent absolute tolerance.
    abs_tolerance: float = _float("CROSSCHECK_ABS_TOLERANCE", 0.01)
    rel_tolerance_bps: float = _float("CROSSCHECK_REL_TOLERANCE_BPS", 0.0)
    sql_row_limit: int = _int("CROSSCHECK_SQL_ROW_LIMIT", 500)
    sql_time_limit_s: float = _float("CROSSCHECK_SQL_TIME_LIMIT", 5.0)
    # Presentation pacing for recorded demos (0 = real speed).
    pace_ms: int = _int("CROSSCHECK_PACE_MS", 0)
    web_dir: Path = field(default_factory=lambda: _resolve_web_dir())
    tokens: str = field(default_factory=lambda: os.environ.get("CROSSCHECK_TOKENS", ""), repr=False)
    workspace: str = field(default_factory=lambda: os.environ.get("CROSSCHECK_WORKSPACE", ""))
    # Comma-separated list of allowed CORS origins for GitHub Pages deployment.
    # When set, CORSMiddleware is added to the FastAPI app. Default empty preserves
    # current behavior (no CORS headers). Example: "https://tejas0111.github.io,http://localhost:3000"
    cors_origins: str = os.environ.get("CROSSCHECK_CORS_ORIGINS", "")

    def __post_init__(self) -> None:
        object.__setattr__(self, "workspace", validate_workspace(self.workspace))
        if not math.isfinite(self.abs_tolerance) or self.abs_tolerance < 0:
            raise ValueError("abs_tolerance must be a non-negative finite number")
        if not math.isfinite(self.rel_tolerance_bps) or self.rel_tolerance_bps < 0:
            raise ValueError("rel_tolerance_bps must be a non-negative finite number")

    @property
    def workspace_db_path(self) -> str:
        """The effective SQLite database path for this workspace."""
        return scope_db_path(self.db_path, self.workspace)

    @property
    def workspace_data_dir(self) -> Path:
        """The effective state directory for this workspace."""
        return scope_data_dir(self.data_dir, self.workspace)

    def tolerance_policy(self):
        from .tolerance import TolerancePolicy

        return TolerancePolicy(self.abs_tolerance, self.rel_tolerance_bps)

    def parsed_tokens(self) -> list[TokenEntry]:
        from .warehouse import NAME_RE

        entries: list[TokenEntry] = []
        seen: set[str] = set()
        for index, raw in enumerate(re.split(r"[,;]", self.tokens), 1):
            if not raw.strip():
                continue
            identity, separator, scope = raw.strip().partition("@")
            match = re.fullmatch(
                r"([A-Za-z0-9_.-]{1,40}):(admin|analyst|reader):([^:\s@|]+)", identity
            )
            if not match:
                raise ValueError(
                    f"CROSSCHECK_TOKENS entry {index}: expected label:role:token "
                    "(label [A-Za-z0-9_.-]{1,40}, role admin/analyst/reader, "
                    "nonempty token without whitespace, colon, @ or |; optional @scope)"
                )
            label, role, token = match.groups()
            if token in seen:
                raise ValueError(f"CROSSCHECK_TOKENS entry {index}: use a unique token")
            seen.add(token)
            scopes = None
            if separator and scope != "*":
                names = scope.split("|")
                scopes = frozenset(names)
                if len(scopes) != len(names) or not all(NAME_RE.fullmatch(n) for n in names):
                    raise ValueError(
                        f"CROSSCHECK_TOKENS entry {index}: expected @* or unique dataset names"
                    )
            entries.append((label, role, token, scopes))
        return entries

    def approved_definition_set(self) -> set[str]:
        from .definition_policy import parse_approved_definitions

        return parse_approved_definitions(self.approved_definitions)

    def reconciliation_totals(self) -> dict[str, object]:
        """Operator-supplied control totals: runtime/console entries first, then env file."""
        from .reconciliation import load_reconciliation, merge_totals

        runtime_path = self.workspace_data_dir / "reconciliation.json"
        runtime = load_reconciliation(str(runtime_path)) if runtime_path.is_file() else {}
        configured = load_reconciliation(self.reconciliation_path)
        return merge_totals(runtime, configured)

    def postgres_backend(self):
        """Open a pushdown backend over a live PostgreSQL database, if configured."""
        if not self.postgres_dsn:
            return None
        from .postgres_backend import PostgresBackend

        return PostgresBackend(
            self.postgres_dsn,
            row_limit=self.sql_row_limit,
            time_limit_s=self.sql_time_limit_s,
        )

    def load_postgres_snapshot(self):
        """One streamed snapshot of the PostgreSQL tables for identity/artifact hashing."""
        backend = self.postgres_backend()
        if backend is None:
            return None
        try:
            return backend.snapshot()
        finally:
            backend.close()

    def load_oracle_db(self):
        """Load the configured PostgreSQL oracle database, or None."""
        if not self.oracle_pg_dsn:
            return None
        from .oracle_db import load_oracle_db

        return load_oracle_db(self.oracle_pg_dsn)

    def load_oracle(self):
        """Load the configured independent oracle dataset, or None."""
        if not self.oracle_dataset:
            return None
        from pathlib import Path

        from .dataset import load_dataset

        return load_dataset(Path(self.oracle_dataset))

    @property
    def online_model(self) -> bool:
        return bool(self.model_base_url)

    @staticmethod
    def auto_duckdb_enabled() -> bool:
        """DuckDB pushdown is automatic when the optional dependency is installed."""
        return os.environ.get("CROSSCHECK_AUTO_DUCKDB", "1") != "0"

    def ensure_duckdb(self, dataset) -> Settings:
        """Return settings bound to a cached DuckDB warehouse for `dataset`.

        Falls back unchanged to the SQLite path when DuckDB is unavailable or
        explicitly disabled (CROSSCHECK_AUTO_DUCKDB=0). The cache key is the
        canonical dataset hash, so a cached file always has the right identity.
        """
        from dataclasses import replace

        if self.postgres_dsn or self.duckdb_path or not self.auto_duckdb_enabled():
            return self
        try:
            import duckdb  # noqa: F401 - availability probe
        except ImportError:
            return self
        from .duckdb_export import write_duckdb

        target = self.workspace_data_dir / "duckdb" / f"{dataset.sha256()}.duckdb"
        if not target.is_file():
            with _duckdb_cache_lock(target):
                if not target.is_file():
                    tmp = target.with_name(
                        f".{target.stem}.{os.getpid()}.{threading.get_ident()}.tmp"
                    )
                    try:
                        write_duckdb(dataset, tmp)
                        os.replace(tmp, target)
                    finally:
                        for suffix in ("", "-wal", "-shm"):
                            Path(f"{tmp}{suffix}").unlink(missing_ok=True)
        return replace(self, duckdb_path=str(target))
