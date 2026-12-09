"""Dataset acquisition for the Sales & Financial Analytics Dashboard.

Resolution order:

1. An explicit ``--input`` path supplied by the user.
2. An already-present local source file in ``data/raw/``.
3. A verified download of the Tableau Sample Superstore workbook.

The raw source file is never modified. Acquisition metadata (source, size,
checksum, sheet, shape, detected schema) is written next to the raw file.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src import config
from src.clean_data import normalize_columns


class DatasetUnavailableError(RuntimeError):
    """Raised when no usable source dataset can be located or downloaded."""


@dataclass
class AcquiredDataset:
    """A validated source dataset plus its provenance."""

    frame: pd.DataFrame
    path: Path
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def source_type(self) -> str:
        return str(self.metadata.get("source_type", "unknown"))


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _looks_like_html(head: bytes) -> bool:
    text = head.lstrip(b"\xef\xbb\xbf").lstrip()
    lowered = text[:512].lower()
    return lowered.startswith(b"<!doctype html") or lowered.startswith(b"<html") or b"<head" in lowered[:200]


def validate_source_file(path: Path) -> None:
    """Raise :class:`DatasetUnavailableError` if *path* is not a usable data file."""
    if not path.exists():
        raise DatasetUnavailableError(f"Dataset file not found: {path}")
    if not path.is_file():
        raise DatasetUnavailableError(f"Dataset path is not a file: {path}")
    if path.stat().st_size == 0:
        raise DatasetUnavailableError(f"Dataset file is empty: {path}")

    with path.open("rb") as handle:
        head = handle.read(512)
    if _looks_like_html(head):
        raise DatasetUnavailableError(
            f"Refusing to use {path.name}: the file looks like an HTML page, not a dataset. "
            "The download may have been blocked or redirected to an error page."
        )

    suffix = path.suffix.lower()
    if suffix not in {".csv", ".txt", ".xls", ".xlsx"}:
        raise DatasetUnavailableError(
            f"Unsupported dataset format '{suffix}' for {path.name}. Expected CSV, XLS or XLSX."
        )


def _read_csv_any_encoding(path: Path) -> tuple[pd.DataFrame, str]:
    """Read a delimited file, trying common encodings and delimiter sniffing."""
    last_error: Exception | None = None
    errors: list[str] = []
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        for read_kwargs in ({"sep": None, "engine": "python"}, {}):
            try:
                frame = pd.read_csv(path, encoding=encoding, **read_kwargs)
            except Exception as exc:  # pragma: no cover - depends on file shape
                last_error = exc
                errors.append(f"{encoding}/{read_kwargs or 'default'}: {exc}")
                continue
            if frame.empty or frame.shape[1] < 2:
                errors.append(f"{encoding}/{read_kwargs or 'default'}: parsed into {frame.shape}")
                continue
            return frame, encoding
    raise DatasetUnavailableError(
        f"Could not parse {path.name} as a delimited file. Tried encodings "
        f"utf-8-sig, utf-8, cp1252, latin-1. Details: {' | '.join(errors[:4])}"
    ) from last_error


def _read_excel(path: Path) -> tuple[pd.DataFrame, str, str]:
    """Read the Orders sheet (or the first sheet) from an Excel workbook."""
    try:
        workbook = pd.ExcelFile(path)
    except Exception as exc:
        raise DatasetUnavailableError(f"Could not open Excel workbook {path.name}: {exc}") from exc

    sheet = config.DATASET_SHEET if config.DATASET_SHEET in workbook.sheet_names else workbook.sheet_names[0]
    try:
        frame = workbook.parse(sheet_name=sheet)
    except Exception as exc:
        raise DatasetUnavailableError(f"Could not read sheet '{sheet}' from {path.name}: {exc}") from exc
    return frame, sheet, ",".join(workbook.sheet_names)


def load_source_frame(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load a raw CSV/Excel source and describe how it was read."""
    validate_source_file(path)
    suffix = path.suffix.lower()
    details: dict[str, Any] = {"sheet_name": None, "workbook_sheets": None, "encoding": None}

    if suffix in {".xls", ".xlsx"}:
        frame, sheet, sheets = _read_excel(path)
        details.update(sheet_name=sheet, workbook_sheets=sheets)
    else:
        frame, encoding = _read_csv_any_encoding(path)
        details["encoding"] = encoding

    frame = frame.drop(
        columns=[c for c in frame.columns if str(c).strip().lower().startswith("unnamed:")],
        errors="ignore",
    )
    if frame.empty or frame.shape[1] == 0:
        raise DatasetUnavailableError(f"No tabular data found in {path.name}.")

    normalized_columns = list(normalize_columns(frame).columns)
    missing = [c for c in config.ESSENTIAL_COLUMNS if c not in normalized_columns]
    if missing:
        raise DatasetUnavailableError(
            f"{path.name} does not contain the required sales columns: {', '.join(missing)}. "
            f"Detected columns: {', '.join(map(str, frame.columns))}"
        )
    return frame, details


def _download(url: str, destination: Path, timeout: int = 120) -> Path:
    """Download *url* to *destination* atomically and validate the payload."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "sales-financial-analytics/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = (response.headers.get("Content-Type") or "").lower()
            if "html" in content_type:
                raise DatasetUnavailableError(
                    f"Download from {url} returned HTML (Content-Type: {content_type}) instead of data."
                )
            with partial.open("wb") as handle:
                shutil.copyfileobj(response, handle)
    except DatasetUnavailableError:
        partial.unlink(missing_ok=True)
        raise
    except (urllib.error.URLError, OSError) as exc:
        partial.unlink(missing_ok=True)
        raise DatasetUnavailableError(
            f"Could not download the dataset from {url}. {exc}. "
            "Download the CSV/XLSX manually and pass it with --input path/to/file.csv."
        ) from exc

    partial.replace(destination)
    validate_source_file(destination)
    return destination


def _find_local_source() -> Path | None:
    for candidate in config.LOCAL_SOURCE_CANDIDATES:
        if candidate.exists() and candidate.is_file() and candidate.stat().st_size > 0:
            return candidate
    return None


def _build_metadata(
    path: Path,
    frame: pd.DataFrame,
    source_type: str,
    source_url: str | None,
    read_details: dict[str, Any],
) -> dict[str, Any]:
    normalized = normalize_columns(frame)
    dates = pd.to_datetime(normalized.get("order_date"), errors="coerce") if "order_date" in normalized else None
    metadata: dict[str, Any] = {
        "dataset_name": config.DATASET_NAME,
        "source_type": source_type,
        "source_url": source_url,
        "source_path": str(path),
        "source_file_name": path.name,
        "source_file_size_bytes": path.stat().st_size,
        "source_sha256": _sha256(path),
        "acquired_at_utc": _utc_now(),
        "sheet_name": read_details.get("sheet_name"),
        "workbook_sheets": read_details.get("workbook_sheets"),
        "encoding": read_details.get("encoding"),
        "raw_row_count": int(len(frame)),
        "raw_column_count": int(frame.shape[1]),
        "raw_columns": [str(c) for c in frame.columns],
        "currency": config.CURRENCY,
        "usage_note": (
            "Tableau Sample Superstore is an educational/sample retail dataset published by "
            "Tableau Public. It is used here for portfolio analytics and is not audited "
            "financial data."
        ),
    }
    if dates is not None and not dates.dropna().empty:
        metadata["raw_date_range"] = {
            "min": dates.min().date().isoformat(),
            "max": dates.max().date().isoformat(),
        }
    return metadata


def acquire_dataset(
    input_path: str | Path | None = None,
    *,
    force_download: bool = False,
    download: bool = True,
) -> AcquiredDataset:
    """Resolve, validate and load the source dataset.

    Args:
        input_path: Explicit CSV/XLS/XLSX path supplied by the user.
        force_download: Re-download even if a valid raw file already exists.
        download: Set to ``False`` to forbid network access (tests, offline runs).
    """
    config.ensure_directories()

    if input_path is not None:
        path = Path(input_path).expanduser()
        if not path.is_absolute():
            candidates = [Path.cwd() / path, config.PROJECT_ROOT / path]
            path = next((c for c in candidates if c.exists()), candidates[1])
        path = path.resolve()
        validate_source_file(path)
        frame, details = load_source_frame(path)
        metadata = _build_metadata(path, frame, "user_input", None, details)
        metadata["requested_input"] = str(input_path)
        return AcquiredDataset(frame=frame, path=path, metadata=metadata)

    local = None if force_download else _find_local_source()
    if local is not None:
        validate_source_file(local)
        try:
            frame, details = load_source_frame(local)
        except DatasetUnavailableError:
            local = None

    if local is not None:
        metadata = _build_metadata(local, frame, "local_existing", None, details)
        return AcquiredDataset(frame=frame, path=local, metadata=metadata)

    if not download:
        raise DatasetUnavailableError(
            "No local dataset found in data/raw/ and downloads are disabled. "
            "Place the Superstore CSV/XLSX in data/raw/ or pass --input path/to/file.csv."
        )

    downloaded = _download(config.DATASET_URL, config.RAW_DATA_FILE)
    frame, details = load_source_frame(downloaded)
    metadata = _build_metadata(downloaded, frame, "download", config.DATASET_URL, details)
    return AcquiredDataset(frame=frame, path=downloaded, metadata=metadata)


def write_acquisition_metadata(metadata: dict[str, Any], path: Path | None = None) -> Path:
    """Persist acquisition metadata as JSON."""
    target = path or config.ACQUISITION_METADATA_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(metadata, indent=2, default=str), encoding="utf-8")
    return target
