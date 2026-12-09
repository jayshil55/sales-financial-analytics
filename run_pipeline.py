"""End-to-end pipeline for the Sales & Financial Analytics Dashboard.

Usage:
    python run_pipeline.py
    python run_pipeline.py --input path/to/source.csv
    python run_pipeline.py --force-download
    python run_pipeline.py --run-notebook
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd  # noqa: E402

from src import (  # noqa: E402
    acquire_data,
    analytics,
    clean_data,
    config,
    database,
    reporting,
    validate_data,
)

LOGGER = logging.getLogger("sales_pipeline")


class PipelineError(RuntimeError):
    """Raised when an essential pipeline step fails."""


@dataclass
class PipelineRun:
    """Tracks step outcomes for the terminal log and the summary file."""

    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    steps: list[dict[str, Any]] = field(default_factory=list)
    outputs: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)

    def record(self, name: str, status: str, detail: str = "", seconds: float = 0.0) -> None:
        self.steps.append(
            {"step": name, "status": status, "detail": detail, "seconds": round(seconds, 3)}
        )


def configure_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
        force=True,
    )


def step(run: PipelineRun, name: str, function: Callable[[], Any]) -> Any:
    """Run one essential step, recording duration and surfacing failures."""
    LOGGER.info("-> %s", name)
    started = time.perf_counter()
    try:
        result = function()
    except Exception as exc:
        elapsed = time.perf_counter() - started
        run.record(name, "FAILED", str(exc), elapsed)
        LOGGER.error("XX %s failed after %.1fs: %s", name, elapsed, exc)
        LOGGER.debug("%s", traceback.format_exc())
        raise PipelineError(f"{name} failed: {exc}") from exc
    elapsed = time.perf_counter() - started
    run.record(name, "OK", "", elapsed)
    LOGGER.info("OK %s (%.1fs)", name, elapsed)
    return result


def _file_info(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
    }


def _run_notebook() -> dict[str, Any]:
    """Execute the EDA notebook in place with nbclient (used by --run-notebook)."""
    notebook_path = config.NOTEBOOKS_DIR / "exploratory_analysis.ipynb"
    if not notebook_path.exists():
        raise FileNotFoundError(f"Notebook not found: {notebook_path}")

    import nbformat
    from nbclient import NotebookClient

    notebook = nbformat.read(notebook_path, as_version=4)
    kernelspec = notebook.metadata.get("kernelspec", {})
    kernel_name = kernelspec.get("name", "python3")
    client = NotebookClient(
        notebook,
        timeout=900,
        kernel_name=kernel_name,
        resources={"metadata": {"path": str(config.NOTEBOOKS_DIR)}},
        allow_errors=False,
    )
    client.execute()
    nbformat.write(notebook, notebook_path)
    return {"executed": True, "path": str(notebook_path)}


def run_pipeline(
    input_path: str | None = None,
    *,
    force_download: bool = False,
    allow_download: bool = True,
    run_notebook: bool = False,
) -> PipelineRun:
    """Execute the full pipeline and return a run summary."""
    run = PipelineRun()
    config.ensure_directories()
    LOGGER.info("Project root: %s", config.PROJECT_ROOT)

    # 1-3. Acquire and validate the source -----------------------------------
    def acquire() -> acquire_data.AcquiredDataset:
        return acquire_data.acquire_dataset(
            input_path=input_path,
            force_download=force_download,
            download=allow_download,
        )

    acquired = step(run, "Acquire and validate source dataset", acquire)
    source_metadata = acquired.metadata
    step(
        run,
        "Record acquisition metadata",
        lambda: acquire_data.write_acquisition_metadata(source_metadata),
    )
    LOGGER.info(
        "   Source: %s (%s) | %s rows x %s columns",
        acquired.path.name,
        acquired.source_type,
        f"{len(acquired.frame):,}",
        acquired.frame.shape[1],
    )

    # 4-6. Clean and quality-report ------------------------------------------
    cleaning = step(run, "Clean and derive analytical features", lambda: clean_data.clean_dataframe(acquired.frame))

    def write_quality() -> dict[str, Any]:
        report = validate_data.build_quality_report(cleaning.metrics, source_metadata, cleaning.data)
        if not report["row_count_reconciliation"]["reconciles"]:
            raise PipelineError(
                f"Row counts do not reconcile: {report['row_count_reconciliation']}"
            )
        validate_data.write_quality_report(report)
        return report

    quality_report = step(run, "Generate data quality report", write_quality)

    if quality_report["validation_summary"]["failed"]:
        failed_checks = [
            check["check"] for check in quality_report["validation_checks"] if check["status"] == "fail"
        ]
        raise PipelineError(f"Validation checks failed: {failed_checks}")

    cleaned_path = step(
        run,
        "Export cleaned dataset",
        lambda: clean_data.export_cleaned_data(cleaning.data),
    )
    run.outputs["cleaned_data"] = str(cleaned_path)
    run.metrics["cleaned_row_count"] = int(len(cleaning.data))

    # 7. SQLite --------------------------------------------------------------
    db_info = step(run, "Build SQLite database", lambda: database.build_database(cleaning.data))
    run.outputs["database"] = db_info["database_path"]
    run.metrics["database_rows"] = db_info["table_rows"]

    # 8. SQL analytics -------------------------------------------------------
    query_results = step(run, "Execute analytical SQL queries", database.execute_business_queries)
    failed_queries = [name for name, result in query_results.items() if result.error]
    if failed_queries:
        details = {name: query_results[name].error for name in failed_queries}
        raise PipelineError(f"{len(failed_queries)} SQL querie(s) failed: {details}")

    sql_results_path = step(
        run,
        "Record SQL query results",
        lambda: database.write_query_results(
            query_results,
            metadata={"database_path": db_info["database_path"], "order_lines": db_info["table_rows"]},
        ),
    )
    run.outputs["sql_query_results"] = str(sql_results_path)
    run.metrics["sql_queries_executed"] = len(query_results)
    LOGGER.info("   %s analytical queries executed without error.", len(query_results))

    # 9-10. KPIs and reconciliation -----------------------------------------
    kpis = step(run, "Calculate financial KPIs", lambda: analytics.compute_kpis(cleaning.data))
    reconciliation = step(
        run,
        "Reconcile Python and SQL KPIs",
        lambda: analytics.reconcile_kpis(kpis, query_results),
    )
    if not reconciliation["passed"]:
        raise PipelineError(
            "Python and SQL KPIs do not reconcile: "
            f"{json.dumps([c for c in reconciliation['comparisons'] if not c['passed']], indent=2)}"
        )
    LOGGER.info(
        "   Revenue %s | Profit %s | Margin %.2f%% | Orders %s",
        f"${kpis['total_revenue']:,.2f}",
        f"${kpis['total_profit']:,.2f}",
        kpis["profit_margin_pct"],
        f"{kpis['total_orders']:,}",
    )

    # 11. Excel report -------------------------------------------------------
    excel_path = step(
        run,
        "Generate Excel financial report",
        lambda: reporting.generate_excel_report(
            cleaning.data,
            kpis,
            quality_report,
            source_metadata,
            reconciliation=reconciliation,
        ),
    )
    run.outputs["excel_report"] = str(excel_path)

    def verify_excel() -> dict[str, Any]:
        verification = reporting.verify_workbook(excel_path)
        expected_sheets = {
            "Executive Summary",
            "Monthly Performance",
            "Regional Performance",
            "Category Performance",
            "Product Profitability",
            "Discount Analysis",
            "Data Quality",
            "Cleaned Sales",
        }
        missing = expected_sheets.difference(verification["sheets"])
        if missing:
            raise PipelineError(f"Excel workbook is missing sheets: {sorted(missing)}")
        values = verification["executive_values"]
        checks = {
            "total_revenue": abs((values.get("total_revenue") or 0) - kpis["total_revenue"]) <= 0.01,
            "total_profit": abs((values.get("total_profit") or 0) - kpis["total_profit"]) <= 0.01,
            "total_orders": (values.get("total_orders") or 0) == kpis["total_orders"],
            "average_order_value": abs((values.get("average_order_value") or 0) - kpis["average_order_value"]) <= 0.01,
        }
        if not all(checks.values()):
            raise PipelineError(f"Excel headline values do not match Python KPIs: {checks}")
        return verification

    excel_verification = step(run, "Verify Excel workbook contents", verify_excel)
    run.metrics["excel_sheets"] = excel_verification["sheet_count"]
    run.metrics["excel_charts"] = excel_verification["chart_count"]

    # 12. KPI summary and insights ------------------------------------------
    kpi_summary = analytics.build_kpi_summary(
        cleaning.data,
        source_information=source_metadata,
        quality_report=quality_report,
        reconciliation=reconciliation,
    )
    kpi_summary["data_quality"]["reconciliation"] = {
        "passed": reconciliation["passed"],
        "failed_metrics": reconciliation["failed_metrics"],
    }
    kpi_path = step(
        run,
        "Write KPI summary JSON",
        lambda: reporting.write_json(kpi_summary, config.KPI_SUMMARY_FILE),
    )
    run.outputs["kpi_summary"] = str(kpi_path)

    insights_path = step(
        run,
        "Generate business insights",
        lambda: reporting.write_business_insights(
            cleaning.data,
            kpis,
            source_metadata,
            quality=quality_report,
        ),
    )
    run.outputs["business_insights"] = str(insights_path)
    run.outputs["data_quality_report"] = str(config.QUALITY_REPORT_FILE)
    run.outputs["acquisition_metadata"] = str(config.ACQUISITION_METADATA_FILE)

    run.metrics.update(
        {
            "dataset_source": acquired.source_type,
            "dataset_path": str(acquired.path),
            "original_row_count": quality_report["original_row_count"],
            "cleaned_row_count": quality_report["cleaned_row_count"],
            "rejected_row_count": quality_report["rejected_row_count"],
            "date_range": quality_report["date_range"],
            "total_revenue": kpis["total_revenue"],
            "total_profit": kpis["total_profit"],
            "profit_margin_pct": kpis["profit_margin_pct"],
            "total_orders": kpis["total_orders"],
            "average_order_value": kpis["average_order_value"],
            "units_sold": kpis["units_sold"],
            "unique_customers": kpis["unique_customers"],
            "revenue_growth_pct": kpis.get("revenue_growth_pct"),
            "reconciliation_passed": reconciliation["passed"],
        }
    )

    if run_notebook:
        step(run, "Execute EDA notebook", _run_notebook)

    # Verify required outputs really exist before declaring success. ---------
    required_outputs = {
        "cleaned_data": config.CLEANED_DATA_FILE,
        "database": Path(db_info["database_path"]),
        "data_quality_report": config.QUALITY_REPORT_FILE,
        "sql_query_results": config.SQL_RESULTS_FILE,
        "kpi_summary": config.KPI_SUMMARY_FILE,
        "excel_report": config.EXCEL_REPORT_FILE,
        "business_insights": config.BUSINESS_INSIGHTS_FILE,
        "acquisition_metadata": config.ACQUISITION_METADATA_FILE,
    }
    missing_outputs = [name for name, path in required_outputs.items() if not path.exists() or path.stat().st_size == 0]
    if missing_outputs:
        raise PipelineError(f"Required outputs missing or empty: {missing_outputs}")

    return run


def print_summary(run: PipelineRun) -> None:
    """Print the terminal summary of a successful run."""
    print()
    print("=" * 78)
    print("PIPELINE COMPLETED SUCCESSFULLY")
    print("=" * 78)
    metrics = run.metrics
    date_range = metrics.get("date_range", {})
    print(f"Dataset source      : {metrics.get('dataset_source')} ({metrics.get('dataset_path')})")
    print(f"Order lines         : {metrics.get('cleaned_row_count'):,} "
          f"(original {metrics.get('original_row_count'):,}, rejected {metrics.get('rejected_row_count'):,})")
    print(f"Date range          : {date_range.get('min')} to {date_range.get('max')}")
    print(f"Total revenue       : ${metrics.get('total_revenue'):,.2f}")
    print(f"Total profit        : ${metrics.get('total_profit'):,.2f}")
    print(f"Profit margin       : {metrics.get('profit_margin_pct'):.2f}%")
    print(f"Distinct orders     : {metrics.get('total_orders'):,}")
    print(f"Average order value : ${metrics.get('average_order_value'):,.2f}")
    print(f"Units sold          : {metrics.get('units_sold'):,}")
    print(f"Unique customers    : {metrics.get('unique_customers'):,}")
    growth = metrics.get("revenue_growth_pct")
    print(f"Revenue growth      : {'n/a' if growth is None else f'{growth:.2f}% (latest YoY)'}")
    print(f"SQL queries         : {metrics.get('sql_queries_executed')} executed")
    print(f"KPI reconciliation  : {'PASS' if metrics.get('reconciliation_passed') else 'FAIL'}")
    print(f"Excel workbook      : {metrics.get('excel_sheets')} sheets, {metrics.get('excel_charts')} native charts")
    print()
    print("Outputs")
    for name, path in run.outputs.items():
        size = Path(path).stat().st_size if Path(path).exists() else 0
        print(f"  - {name:22s} {path} ({size:,} bytes)")
    print()
    print("Next: python -m streamlit run app.py")
    print("=" * 78)


def write_run_summary(run: PipelineRun, status: str, error: str | None = None) -> Path:
    """Persist a machine-readable record of this pipeline run."""
    payload = {
        "status": status,
        "started_at_utc": run.started_at,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "error": error,
        "metrics": run.metrics,
        "outputs": run.outputs,
        "steps": run.steps,
    }
    target = config.REPORTS_DIR / "pipeline_summary.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return target


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Sales & Financial Analytics pipeline.")
    parser.add_argument(
        "--input",
        dest="input",
        default=None,
        help="Path to a CSV/XLS/XLSX source file to use instead of the default dataset.",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Re-download the public dataset even when a local raw file exists.",
    )
    parser.add_argument(
        "--no-download",
        action="store_true",
        help="Never access the network; fail if no local source file is available.",
    )
    parser.add_argument(
        "--run-notebook",
        action="store_true",
        help="Also execute notebooks/exploratory_analysis.ipynb.",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    configure_logging(args.verbose)
    run = PipelineRun()
    try:
        run = run_pipeline(
            input_path=args.input,
            force_download=args.force_download,
            allow_download=not args.no_download,
            run_notebook=args.run_notebook,
        )
    except PipelineError as exc:
        LOGGER.error("Pipeline failed: %s", exc)
        write_run_summary(run, "FAILED", str(exc))
        print()
        print("PIPELINE FAILED - outputs were not signed off.")
        print(f"Reason: {exc}")
        return 1
    except Exception as exc:  # unexpected error: still log and exit nonzero
        LOGGER.error("Unexpected pipeline error: %s", exc)
        LOGGER.debug("%s", traceback.format_exc())
        write_run_summary(run, "FAILED", str(exc))
        return 1

    write_run_summary(run, "SUCCESS")
    print_summary(run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
