from streamlit.testing.v1 import AppTest

from ui import integration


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
