"""Submit and retrieve file-backed Gemini Batch API jobs."""

import json
import uuid
from collections.abc import Callable, Collection, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from http.client import HTTPResponse
from pathlib import Path
from typing import Any, cast
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from jsonio import DataError, fields, read_json

HOST = "https://generativelanguage.googleapis.com"


class BatchRequestError(DataError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"Gemini Batch HTTP {status}: {message}")
        self.status = status


@dataclass(frozen=True)
class CollectedBatch:
    """A completed Gemini Batch job's saved state and iterator over its successful output rows."""

    state: dict[str, Any]
    rows: Iterator[dict[str, Any]]


@contextmanager
def request(
    url: str, key: str, data: bytes | None = None, headers: Mapping[str, str] | None = None
) -> Iterator[HTTPResponse]:
    origin = urlsplit(url)
    if f"{origin.scheme}://{origin.netloc}" != HOST:
        raise DataError("Unexpected Gemini Batch URL origin")
    req = Request(url, data=data, headers={"x-goog-api-key": key, **(headers or {})})
    try:
        with urlopen(req, timeout=120) as response:
            yield cast(HTTPResponse, response)
    except HTTPError as error:
        with error:
            try:
                message = json.load(error).get("error", {}).get("message", error.reason)
            except (ValueError, AttributeError) as unreadable:
                del unreadable
                message = error.reason
        raise BatchRequestError(error.code, message) from error
    except (TimeoutError, URLError) as error:
        raise DataError(
            "Gemini Batch connection failed. Check the saved job before retrying."
        ) from error


def json_body(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode()


def _save_state(path: Path, state: dict[str, Any]) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def upload(key: str, display: str, rows: Iterator[dict[str, Any]]) -> str:
    data = b"".join(json_body(row) + b"\n" for row in rows)
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Upload-Protocol": "resumable",
        "X-Goog-Upload-Command": "start",
        "X-Goog-Upload-Header-Content-Type": "application/jsonl",
        "X-Goog-Upload-Header-Content-Length": str(len(data)),
    }
    address = f"{HOST}/upload/v1beta/files"
    with request(address, key, json_body({"file": {"display_name": display}}), headers) as response:
        upload_url = response.headers.get("x-goog-upload-url")
    if not upload_url:
        raise DataError("Gemini omitted the Batch upload URL")
    with request(
        upload_url,
        key,
        data,
        {
            "Content-Type": "application/jsonl",
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
        },
    ) as response:
        result = json.load(response)
    filename = result.get("file", {}).get("name")
    if not isinstance(filename, str) or not filename.startswith("files/"):
        raise DataError("Gemini omitted the uploaded Batch file name")
    return filename


def submit(key: str, model: str, display: str, source: str) -> str:
    body = {"batch": {"display_name": display, "input_config": {"file_name": source}}}
    address = f"{HOST}/v1beta/models/{model}:batchGenerateContent"
    with request(address, key, json_body(body), {"Content-Type": "application/json"}) as response:
        result = json.load(response)
    name = result.get("name")
    if not isinstance(name, str) or not name.startswith("batches/"):
        raise DataError("Gemini omitted the Batch job name. Find the job by its display name.")
    return name


def status(key: str, name: str) -> dict[str, Any]:
    if not name.startswith("batches/"):
        raise DataError("Expected a Gemini Batch job name beginning with batches/")
    with request(f"{HOST}/v1beta/{name}", key) as response:
        return cast(dict[str, Any], json.load(response))


def results(key: str, job: dict[str, Any]) -> Iterator[dict[str, Any]]:
    response = job.get("response", {})
    source = response.get("responsesFile") or job.get("metadata", {}).get("output", {}).get(
        "responsesFile"
    )
    if not isinstance(source, str) or not source.startswith("files/"):
        raise DataError("Gemini omitted the Batch results file name")
    with request(f"{HOST}/download/v1beta/{source}:download?alt=media", key) as download:
        for line in download:
            if line.strip():
                yield json.loads(line)


def ensure_no_pending_job(
    state_path: Path,
    collect_hint: str,
    *,
    label: str = "batch",
    error_cls: type[Exception] = DataError,
) -> None:
    """Refuse starting a new job when an uncollected batch state file already exists."""
    if state_path.exists():
        saved = read_json(state_path)
        raise error_cls(
            f"{state_path.parent}: existing {label} {saved.get('job') or saved['display']}; "
            f"{collect_hint}"
        )


def submit_job(
    state_path: Path,
    *,
    key: str,
    model: str,
    display_prefix: str,
    rows: Iterator[dict[str, Any]],
    metadata: Mapping[str, Any],
    collect_hint: str,
    summary: str | None = None,
    job_label: str = "batch",
    error_cls: type[Exception] = DataError,
) -> dict[str, Any]:
    """Create a batch state file exclusively, upload rows, submit the job, and save its id.

    Rolls back the state file when the upload fails so a transient network error does not lock the
    folder. Leaves the state file on submit failure so the caller can recover via ``--job``.
    """
    ensure_no_pending_job(state_path, collect_hint, label=job_label, error_cls=error_cls)
    display = f"{display_prefix}-{uuid.uuid4().hex[:12]}"
    state: dict[str, Any] = {"display": display, "model": model, **metadata}
    if summary is not None:
        print(summary.format(display=display), flush=True)
    with state_path.open("x", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)
    try:
        source = upload(key, display, rows)
    except (OSError, DataError) as error:
        del error
        state_path.unlink()
        raise
    state["job"] = submit(key, model, display, source)
    _save_state(state_path, state)
    return state


def collect_job(
    state_path: Path,
    *,
    key: str | Callable[[], str],
    required_fields: Collection[str],
    optional_fields: Collection[str] = (),
    label: str,
    job: str | None = None,
    validate: Callable[[dict[str, Any]], None] | None = None,
    error_cls: type[Exception] = DataError,
) -> CollectedBatch | None:
    """Check a saved Gemini Batch job and return its rows once completed, or ``None`` if pending."""
    state = read_json(state_path)
    fields(state, {"display", "model", *required_fields}, {"job", *optional_fields}, label)
    if not isinstance(state["display"], str) or not isinstance(state["model"], str):
        raise error_cls(f"{state_path}: invalid {label} types")
    if validate is not None:
        validate(state)
    name = state.get("job") or job
    if not name or (job and job != name):
        raise error_cls(f"Find the job named {state['display']} and pass its name with --job")
    api_key = key() if callable(key) else key
    job_status = status(api_key, name)
    if job_status.get("metadata", {}).get("displayName") != state["display"]:
        raise error_cls(f"{name} does not match the saved Batch display name")
    if "job" not in state:
        state["job"] = name
        _save_state(state_path, state)
    print(f"{name}: {job_status.get('metadata', {}).get('state', 'unknown')}", flush=True)
    if not job_status.get("done"):
        return None
    if job_status.get("error"):
        raise error_cls(f"{name}: {job_status['error'].get('message', 'batch failed')}")
    return CollectedBatch(
        state=state,
        rows=(row for row in results(api_key, job_status) if "error" not in row),
    )
