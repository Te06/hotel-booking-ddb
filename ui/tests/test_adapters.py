from pathlib import Path
from types import SimpleNamespace

import pytest

from src.network.peer_client import PeerCommunicationError
from src.execution.demo import demo_cluster
from ui import database, integration, visuals


@pytest.mark.parametrize("site", [1, 2, 3])
def test_repository_queries_and_assembly(site):
    for sql in integration.samples().values():
        plans = integration.analyze(sql, SimpleNamespace(current_site=site))
        for key in ("initial_tree", "optimized_general_tree", "localized_tree", "reduced_tree"):
            nodes, edges, details = visuals.tree_layout(plans[key])
            assert len(nodes) == len(details) == len(edges) + 1
            assert all(child == f"{parent}.{order}" for parent, child, order in edges)
        for key in ("baseline_plan", "optimized_plan"):
            plan = plans[key]
            assert plan["coordinator_site"] == site
            figure, details = visuals.tree_figure(plan["result_tree"], key)
            assert figure.layout.meta == key
            assert {item["Details"].split(": ")[1] for item in details if item["Operation"] == "TASK_RESULT"} == {
                task["task_id"] for task in plan["tasks"]
            }


@pytest.mark.parametrize("sql", ["", "DELETE FROM HOTEL", "SELECT nope FROM HOTEL",
    "SELECT COUNT(*) FROM HOTEL", "SELECT * FROM HOTEL FOR UPDATE",
    "SELECT * FROM HOTEL; SELECT * FROM BOOKING"])
def test_rejected_sql(sql):
    with pytest.raises(ValueError):
        integration.analyze(sql, SimpleNamespace(current_site=1))


def test_site_config(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", str(Path("config/sites.example.json").resolve()))
    assert integration.site_configuration().current_site in (1, 2, 3)
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "ui/nonexistent.json")
    with pytest.raises(FileNotFoundError):
        integration.site_configuration()


def test_ping_and_error_redaction(monkeypatch):
    class Client:
        def __init__(self, config):
            pass

        def ping(self, target):
            if target == 2:
                return {"response": {"message_type": "PONG"}, "metrics": {"execution_time_ms": 1.2}}
            try:
                raise TimeoutError("private endpoint")
            except TimeoutError as exc:
                raise PeerCommunicationError(str(exc), {}) from exc

    monkeypatch.setattr(integration, "PeerClient", Client)
    result = integration.ping_peers(SimpleNamespace(current_site=1, sites={1: None, 2: None, 3: None}))
    assert [(row["Status"], row["Round trip (ms)"]) for row in result] == [("PONG", 1.2), ("Unavailable", None)]
    assert "private endpoint" not in repr(result)


def success(rows, time):
    return {"status": "SUCCESS", "columns": ["a"], "rows": [[row] for row in rows],
            "row_count": len(rows), "metrics": {"execution_time_ms": time, "total_network_bytes": 0}}


def compare_results(results, count):
    iterator = iter(results)
    progress = []
    report = integration.compare({"baseline_plan": {}, "optimized_plan": {}},
                                 SimpleNamespace(execute=lambda plan: next(iterator)), count, progress.append)
    return report, progress


def test_benchmark_medians_and_zero_traffic():
    report, progress = compare_results([success([1, 2, 1], 12), success([2, 1, 1], 4),
                                        success([1, 1, 2], 8), success([2, 1, 1], 2)], 2)
    assert report["status"] == "SUCCESS"
    assert progress == [1, 2]
    timing, traffic = integration.comparison_metrics(report)
    assert (timing["Baseline"], timing["Optimized"], traffic["Reduction (%)"]) == (10, 3, None)
    assert integration.speedup(10, 0) is None
    assert integration.percentage(None, 2) is None


def test_live_comparison_with_core_loopback_coordinator():
    sql = "SELECT booking_id, country FROM BOOKING WHERE country = 'GBR'"
    with demo_cluster(1) as executor:
        plans = integration.analyze(sql, SimpleNamespace(current_site=1))
        report = integration.compare(plans, executor, 2, lambda run: None)
    assert report["status"] == "SUCCESS"
    assert len(report["timings"]) == 2
    result = report["latest"]["optimized"]
    assert result["metrics"]["remote_tasks"] == 1
    assert result["metrics"]["total_network_bytes"] > 0


def test_duplicate_mismatch_beyond_display_limit():
    common = list(range(integration.RESULT_LIMIT))
    report, progress = compare_results([success(common + [1, 2, 1], 4), success(common + [2, 2, 1], 2)], 1)
    assert "differed" in report["status"]
    assert not progress
    assert len(report["latest"]["optimized"]["rows"]) == integration.RESULT_LIMIT
    assert report["latest"]["optimized"]["row_count"] == integration.RESULT_LIMIT + 3


def test_failed_run_and_missing_timing():
    report, _ = compare_results([{"status": "ERROR", "error_code": "NETWORK_ERROR"}], 1)
    assert report["latest"]["baseline"]["error_code"] == "NETWORK_ERROR"
    report, _ = compare_results([success([1], None), success([1], 1)], 1)
    assert integration.comparison_metrics(report)[0]["Reduction (%)"] is None


def test_benchmark_reports_progress_before_each_execution_and_stops_on_failure():
    events = []
    plans = {"baseline_plan": "base", "optimized_plan": "opt"}

    def execute(mode):
        events.append(("execute", mode))
        if mode == "opt":
            return {"status": "ERROR", "error_code": "NETWORK_ERROR"}
        return success([1, None, 1], 10)

    report = integration.compare(plans, SimpleNamespace(execute=execute), 2, lambda _: None,
                                 on_step=lambda label, done: events.append((label, done)))
    assert events == [
        ("Running Baseline — repetition 1 of 2", 0), ("execute", "base"),
        ("Baseline returned — repetition 1 of 2", 1),
        ("Running Optimized — repetition 1 of 2", 1), ("execute", "opt"),
        ("Optimized returned — repetition 1 of 2", 2),
    ]
    assert report["timings"] == [{"Run": 1, "Baseline": 10, "Optimized": None}]
    assert report["status"] == "Optimized failed in run 1"
    assert report["latest"]["baseline"]["rows"] == [[1], [None], [1]]


def test_evidence_and_recorded_counts():
    evidence = integration.historical()
    assert [row["Case"] for row in evidence] == ["B01", "B02", "B03"]
    assert evidence[0]["Optimized last-run bytes"] == 984107
    counts = {(row["Site"], row["Fragment"]): row["Recorded rows"] for row in database.recorded_distribution()}
    assert counts[1, "HOTEL"] == 2
    assert counts[2, "BOOKING_2"] == 38399
    assert counts[3, "BOOKING_3A"] == counts[3, "BOOKING_3B"] == 32401
