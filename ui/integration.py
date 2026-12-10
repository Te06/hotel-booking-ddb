"""Thin adapters around accepted DDB interfaces."""
import os
import re
from pathlib import Path
from statistics import median

import sqlglot
from sqlglot.tokens import TokenType

from src.db_connector.oracle_config import load_oracle_config
from src.db_connector.oracle_connector import OracleConnector
from src.execution.comparison import equivalent
from src.execution.distributed import Coordinator, RemoteExecutor
from src.execution.local_executor import LocalQueryExecutor
from src.execution.sql_safety import validate_local_task
from src.network.peer_client import PeerClient, PeerCommunicationError
from src.network.peer_config import load_config
from src.query_engine import plan_query

ROOT = Path(__file__).resolve().parent.parent
SITES = {1: "Thach", 2: "Quan", 3: "Nguyen"}
RESULT_LIMIT = 200


def config_path():
    path = Path(os.environ.get("DDB_UI_SITE_CONFIG", "config/sites.local.json"))
    return ROOT / path


def site_configuration():
    return load_config(config_path())


def oracle_connector(config):
    settings = load_oracle_config(config_path())
    if settings.site_id != config.current_site:
        raise ValueError("Coordinator site changed. Reload the configuration.")
    return OracleConnector(settings)


def analyze(sql, config):
    if len(sql) > 12000:
        raise ValueError("Use at most 12,000 SQL characters.")
    tokens = sqlglot.Dialect.get_or_raise("oracle").tokenize(sql)
    if not tokens or tokens[0].token_type != TokenType.SELECT:
        raise ValueError("Enter one supported SELECT statement.")
    if any(token.token_type == TokenType.SEMICOLON for token in tokens[:-1]):
        raise ValueError("Enter exactly one SQL statement.")
    plans = plan_query(sql, config.current_site, vertical_keys_verified=False)
    for key in ("baseline_plan", "optimized_plan"):
        for task in plans[key]["tasks"]:
            validate_local_task(task, task["site_id"], "UI_SCOPE_CHECK")
    return plans


def coordinator(config):
    return Coordinator(
        config.current_site,
        LocalQueryExecutor(oracle_connector(config)),
        RemoteExecutor(PeerClient(config)),
    )


def ping_peers(config):
    client = PeerClient(config)
    results = []
    for site in sorted(config.sites.keys() - {config.current_site}):
        try:
            reply = client.ping(site)
            response = reply["response"]
            pong = response["message_type"] == "PONG"
            results.append({
                "Site": site,
                "Status": "PONG" if pong else "Protocol error",
                "Round trip (ms)": reply["metrics"].get("execution_time_ms"),
                "Detail": None if pong else public_code(response["payload"].get("error_code")),
            })
        except PeerCommunicationError as failure:
            cause = failure.__cause__
            if isinstance(cause, TimeoutError):
                detail = "Connection or reply timed out"
            elif isinstance(cause, OSError):
                detail = "Connection or transport failure"
            else:
                detail = "Invalid or incomplete protocol reply"
            results.append({
                "Site": site,
                "Status": "Unavailable",
                "Round trip (ms)": None,
                "Detail": detail,
            })
    return results


def public_code(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Z_]{3,64}", value) else "UNKNOWN_ERROR"


def samples():
    blocks = re.findall(r"^-- (D\d+: [^\n]+)\n(.*?);", (ROOT / "docs/demo_queries.sql").read_text(encoding="utf-8"), re.M | re.S)
    return dict(blocks)


def percentage(baseline, optimized):
    if baseline in (None, 0) or optimized is None:
        return None
    return (baseline - optimized) / baseline * 100


def speedup(baseline, optimized):
    if baseline is None or optimized in (None, 0):
        return None
    return baseline / optimized


def preview(result):
    summary = {key: result[key] for key in ("status", "row_count", "columns", "metrics") if key in result}
    if result["status"] == "SUCCESS":
        summary["rows"] = result["rows"][:RESULT_LIMIT]
    else:
        summary["error_code"] = public_code(result.get("error_code"))
    return summary


def compare(plans, executor, repetitions, progress, *, on_step=lambda *_: None):
    if type(repetitions) is not int or not 1 <= repetitions <= 5:
        raise ValueError("Run between one and five repetitions.")
    latest = {}
    timings = []
    completed = 0
    for run in range(1, repetitions + 1):
        pair = {}
        for mode in ("baseline", "optimized"):
            on_step(f"Running {mode.title()} — repetition {run} of {repetitions}", completed)
            result = executor.execute(plans[f"{mode}_plan"])
            completed += 1
            pair[mode] = result
            latest[mode] = preview(result)
            on_step(f"{mode.title()} returned — repetition {run} of {repetitions}", completed)
            if result["status"] != "SUCCESS":
                timings.append(run_timing(run, pair))
                return {"status": f"{mode.title()} failed in run {run}",
                        "latest": {name: latest[name] for name in pair}, "timings": timings}
        timings.append(run_timing(run, pair))
        on_step(f"Comparing results — repetition {run} of {repetitions}", completed)
        if not equivalent(pair["baseline"], pair["optimized"]):
            return {"status": f"Result bags differed in run {run}", "latest": latest, "timings": timings}
        progress(run)
    on_step("Calculating final metrics", completed)
    return {"status": "SUCCESS", "latest": latest, "timings": timings}


def run_timing(run, pair):
    return {"Run": run, **{
        mode.title(): pair.get(mode, {}).get("metrics", {}).get("execution_time_ms")
        for mode in ("baseline", "optimized")
    }}


def comparison_metrics(report):
    baseline = report["latest"]["baseline"].get("metrics", {})
    optimized = report["latest"]["optimized"].get("metrics", {})
    rows = []
    for key in dict.fromkeys([*baseline, *optimized]):
        values = baseline.get(key), optimized.get(key)
        if key == "execution_time_ms":
            columns = [[row.get(mode) for row in report["timings"]] for mode in ("Baseline", "Optimized")]
            values = tuple(median(col) if col and None not in col else None for col in columns)
        reduction = percentage(*values) if all(value is None or isinstance(value, (int, float)) for value in values) else None
        rows.append({"Metric": key, "Baseline": values[0], "Optimized": values[1], "Reduction (%)": reduction})
    return rows


def fragment_occurrences(tree):
    """Identify accesses by alias, physical name and site."""
    fragments = set()
    if tree["type"] == "FRAGMENT":
        fragments.add((tree.get("relation_alias", ""), tree["name"], tree["site_id"]))
    for child in tree.get("children", []):
        fragments.update(fragment_occurrences(child))
    return fragments


def historical():
    """Extract only allowlisted numeric cells from the committed FT08 summary."""
    path = ROOT / "docs/evidence/FT08_PHYSICAL_TEST_EVIDENCE.md"
    text = path.read_text(encoding="utf-8")
    sections = re.findall(r"^### (B0[123]) .+?\n(.*?)(?=^#{2,3} |\Z)", text, re.M | re.S)
    output = []
    for case, section in sections:
        row = {"Case": case}
        for field, label in (("execution_time_ms", "median ms"), ("total_network_bytes", "last-run bytes")):
            match = re.search(rf"^\| {field} \| ([\d.]+) \| ([\d.]+) \|", section, re.M)
            if match:
                convert = float if field == "execution_time_ms" else int
                row.update({f"Baseline {label}": convert(match[1]), f"Optimized {label}": convert(match[2])})
        output.append(row)
    return output
