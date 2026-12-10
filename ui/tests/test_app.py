from streamlit.testing.v1 import AppTest

from src.db_connector.oracle_config import OracleConfigError
from ui import database, integration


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

    class Executor:
        def execute(self, plan):
            return {"status": "SUCCESS", "row_count": 1, "columns": ["HOTEL_ID"],
                    "rows": [[42]], "metrics": {"total_tasks": len(plan["tasks"])}}

    monkeypatch.setattr(integration, "coordinator", lambda config: Executor())
    view = app()
    get(view.button, "Analyze Query").click().run()
    assert not view.exception
    assert any("planned" in item.value for item in view.success)
    get(view.radio, "Query tree stage").set_value("Reduced").run()
    get(view.button, "Execute Query").click().run()
    assert not view.exception
    assert any("1 row" in item.value for item in view.success)
    get(view.text_area, "SQL editor").set_value("DELETE FROM HOTEL")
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
        "objects": [], "links": [], "procedures": {}, "function_issue": None
    })
    hotels = []

    def invoke(config, hotel_id):
        hotels.append(hotel_id)
        return 35

    monkeypatch.setattr(database, "run_revenue", invoke)
    view = app()
    get(view.button, "Inspect live Oracle catalog").click().run()
    get(view.selectbox, "Hotel").set_value(2).run()
    get(view.button, "Run Function").click().run()
    assert not view.exception
    assert hotels == [2]
    assert any("Estimated room revenue" in item.value for item in view.text)
    get(view.selectbox, "Hotel").set_value(1).run()
    assert not any("Estimated room revenue" in item.value for item in view.text)
