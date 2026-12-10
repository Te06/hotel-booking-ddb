from streamlit.testing.v1 import AppTest

from src.db_connector.oracle_config import OracleConfigError
from ui import database, integration, procedures
from ui.demo_transactions import DemoSession


def get(elements, label):
    return next(item for item in elements if item.label == label)


def app():
    return AppTest.from_file(str(integration.ROOT / "ui/app.py"), default_timeout=20).run()


def test_startup_without_config_and_history(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "ui/nonexistent.json")
    view = app()
    assert not view.exception
    assert [tab.label for tab in view.tabs] == ["Overview", "Query Engine", "Database", "Network & Execution"]
    assert get(view.button, "Analyze Query").disabled
    assert get(view.button, "Run Function").disabled
    get(view.radio, "Execution section").set_value("Historical benchmark").run()
    assert not view.exception
    assert any("FT08 physical site evidence" == heading.value for heading in view.subheader)


def test_analyze_execute_and_render(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "config/sites.example.json")

    calls = []

    class Executor:
        def execute(self, plan):
            calls.append(plan["plan_type"])
            return {"status": "SUCCESS", "row_count": 1, "columns": ["HOTEL_ID"],
                    "rows": [[42]], "metrics": {"total_tasks": len(plan["tasks"]), "execution_time_ms": 3.25}}

    monkeypatch.setattr(integration, "coordinator", lambda config: Executor())
    view = app()
    assert get(view.button, "Run Baseline").disabled
    get(view.button, "Analyze Query").click().run()
    assert not view.exception
    assert calls == []
    assert any("Analysis completed" in item.value for item in view.success)
    assert {"Baseline physical plan", "Optimized physical plan"} <= {item.label for item in view.expander}
    get(view.selectbox, "Query tree stage").set_value("Reduced Query Tree").run()
    get(view.button, "Run Baseline").click().run()
    get(view.button, "Run Optimized").click().run()
    get(view.button, "Compare Both").click().run()
    assert not view.exception
    assert calls == ["BASELINE", "OPTIMIZED", "BASELINE", "OPTIMIZED"]
    assert any("1 row" in item.value for item in view.success)
    assert any("full bag semantics" in item.value for item in view.success)
    assert any({"Baseline (ms)", "Optimized (ms)"} <= set(item.value.columns) for item in view.dataframe)
    get(view.text_area, "SQL editor").set_value("DELETE FROM HOTEL").run()
    assert get(view.button, "Run Baseline").disabled
    assert not any("1 row" in item.value for item in view.success)
    get(view.button, "Analyze Query").click().run()
    assert not view.exception
    assert any("Query rejected" in item.value for item in view.error)


def test_database_revenue_stays_disabled_when_oracle_is_unavailable(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "config/sites.example.json")

    def unavailable(config):
        raise OracleConfigError("private configuration details")

    monkeypatch.setattr(database, "inspect", unavailable)
    view = app()
    get(view.button, "Inspect live Oracle catalog").click().run()
    assert not view.exception
    assert get(view.button, "Run Function").disabled
    assert "DeleteStayDetails" in get(view.selectbox, "Procedure").options
    assert any("credential" in item.value for item in view.error)
    assert not any("private configuration" in item.value for item in view.error)


def test_verified_revenue_shows_selected_hotel_result(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "config/sites.example.json")
    monkeypatch.setattr(database, "inspect", lambda config: {
        "objects": [], "links": [], "procedures": {}, "revenue": {"local": None, "global": None}
    })
    hotels = []

    def invoke(config, hotel_id, scope):
        hotels.append((hotel_id, scope))
        return 35

    monkeypatch.setattr(database, "run_revenue", invoke)
    view = app()
    get(view.button, "Inspect live Oracle catalog").click().run()
    get(view.selectbox, "Hotel").set_value(2).run()
    get(view.button, "Run Function").click().run()
    assert not view.exception
    assert hotels == [(2, "local")]
    assert any("Estimated room revenue" in item.value for item in view.text)
    get(view.selectbox, "Hotel").set_value(1).run()
    assert not any("Estimated room revenue" in item.value for item in view.text)


def test_sample_selection_and_fragmentation_navigation(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "config/sites.example.json")
    view = app()
    samples = integration.samples()
    choice = list(samples)[3]
    get(view.button, "Analyze Query").click().run()
    get(view.selectbox, "Sample query").set_value(choice).run()
    assert get(view.text_area, "SQL editor").value == samples[choice]
    assert get(view.button, "Run Optimized").disabled
    get(view.text_area, "SQL editor").set_value("SELECT hotel_id FROM HOTEL").run()
    assert get(view.selectbox, "Sample query").value == "Custom SQL"
    for section in ("Vertical Fragmentation", "Derived Horizontal Fragmentation",
                    "Data Replication", "Data Allocation"):
        get(view.radio, "Data distribution").set_value(section).run()
        assert not view.exception
        assert get(view.text_area, "SQL editor").value == "SELECT hotel_id FROM HOTEL"
        assert any(title.value == section for title in view.subheader)


def test_procedure_form_defaults_to_read_and_preserves_run_commit_workflow(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "config/sites.example.json")
    monkeypatch.setattr(database, "inspect", lambda config: {
        "objects": [("GETBOOKING", "PROCEDURE", "VALID"), ("INSERTBOOKING", "PROCEDURE", "VALID")],
        "links": [], "procedures": {}, "revenue": {"local": "Missing", "global": "Missing"},
    })
    monkeypatch.setattr(procedures, "run_read", lambda config, name, values: {
        "columns": ["BOOKING_ID"], "rows": [(values["p_booking_id"],)]
    })
    calls = []

    def start(session, config, name, values):
        calls.append((name, values["p_booking_id"]))
        session.current = (config.current_site, name, (values["p_booking_id"],))

    def commit(session, config):
        calls.append(("commit", session.current[2][0]))
        result = session.current[2]
        session.current = None
        return result

    monkeypatch.setattr(DemoSession, "start", start)
    monkeypatch.setattr(DemoSession, "commit", commit)
    monkeypatch.setattr(DemoSession, "pending", lambda session, site: getattr(session, "current", None))
    view = app()
    assert get(view.selectbox, "Procedure").value == "GetBooking"
    assert get(view.button, "Run Procedure").disabled
    assert get(view.button, "Commit").disabled
    get(view.button, "Inspect live Oracle catalog").click().run()
    get(view.button, "Run Procedure").click().run()
    assert any("GetBooking returned 1" in item.value for item in view.success)
    get(view.selectbox, "Procedure").set_value("InsertBooking").run()
    assert get(view.number_input, "Booking id").value == procedures.DEMO_MIN
    assert not any("rollback" in item.label.lower() for item in view.checkbox)
    get(view.button, "Run Procedure").click().run()
    assert not view.exception
    assert calls == [("InsertBooking", procedures.DEMO_MIN)]
    assert any("Changes are pending commit" in item.value for item in view.success)
    assert not get(view.button, "Commit").disabled
    assert get(view.button, "Run Procedure").disabled
    view.run()
    assert calls == [("InsertBooking", procedures.DEMO_MIN)]
    get(view.selectbox, "View Source Code by Site").set_value(2).run()
    assert get(view.button, "Commit").disabled
    assert any("Stored procedures access local physical tables" in item.value for item in view.caption)
    get(view.selectbox, "View Source Code by Site").set_value(1).run()
    get(view.button, "Commit").click().run()
    assert calls[-1] == ("commit", procedures.DEMO_MIN)
    assert any("persistent and visible" in item.value for item in view.success)
    assert get(view.button, "Commit").disabled


def test_cleanup_displays_confirmed_targets_and_benchmark_warning(monkeypatch):
    monkeypatch.setenv("DDB_UI_SITE_CONFIG", "config/sites.example.json")
    target = procedures.SITE_RANGES[1][0]
    records = [{"Booking ID": target, "Booking exists": True, "Stay details exist": True,
                "Commit status": "committed", "Cleanup status": "Verified target",
                "Last recorded change (UTC)": "revision"}]
    monkeypatch.setattr(DemoSession, "refresh", lambda *_: ("deployment", records, None, False))
    calls = []

    def cleanup(session, config, versions, deployment, *, confirmed):
        assert confirmed and deployment == "deployment"
        calls.append(versions)
        return tuple(versions)

    monkeypatch.setattr(DemoSession, "cleanup", cleanup)
    view = app()
    view.session_state["demo_session"].registry.summaries = lambda: [
        (1, "deployment", {"records": {str(target): {"state": "committed"}}, "intent": None})
    ]
    get(view.button, "Refresh demo data").click().run()
    assert any("Committed demonstration records are present" in item.value for item in view.warning)
    assert get(view.button, "Clean Up Demo Data").disabled
    get(view.multiselect, "Verified demo bookings to remove").set_value([target]).run()
    get(view.checkbox, "I authorize deletion and commit for the exact bookings listed above.").check()
    get(view.button, "Clean Up Demo Data").click().run()
    assert not view.exception
    assert calls == [{target: "revision"}]
    assert any("Cleanup verified" in item.value for item in view.success)
