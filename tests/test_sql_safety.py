import pytest

from src.execution.sql_safety import TaskValidationError, validate_local_task
from src.query_engine.execution_plan import create_sql_task


def task(sql="SELECT booking_id FROM BOOKING_3A", **changes):
    result = create_sql_task("t1", 3, "SELECT booking_id FROM BOOKING_3A", ["BOOKING_3A"], ["booking_id"])
    result["sql"] = sql
    result.update(changes)
    return result


@pytest.mark.parametrize("sql", [
    "SELECT booking_id FROM BOOKING_3A",
    'SELECT "booking_id" FROM "BOOKING_3A"',
    "SELECT booking_id FROM HOTEL_APP.BOOKING_3A",
    'SELECT booking_id FROM "HOTEL_APP"."BOOKING_3A"',
    "SELECT booking_id AS id FROM BOOKING_3A WHERE (country = 'VN' OR country IS NULL) AND NOT booking_id < 0",
    "/* DELETE is text */ SELECT booking_id FROM BOOKING_3A WHERE country = 'DROP; -- not executable'",
    "SELECT booking_id FROM BOOKING_3A WHERE country IN ('PRT', 'VN')",
    "SELECT booking_id FROM BOOKING_3A WHERE booking_id >= -1 AND booking_id <> 2",
    "SELECT * FROM BOOKING_3A;",
])
def test_allowed_select(sql):
    result = validate_local_task(task(sql), 3, "HOTEL_APP")
    assert '"HOTEL_APP".' in result.sql
    assert "/*" not in result.sql


@pytest.mark.parametrize("sql", [
    "INSERT INTO BOOKING_3A VALUES (1)", "UPDATE BOOKING_3A SET booking_id=1",
    "DELETE FROM BOOKING_3A", "MERGE INTO BOOKING_3A USING BOOKING_3B ON (1=1) WHEN MATCHED THEN DELETE",
    "DROP TABLE BOOKING_3A", "ALTER TABLE BOOKING_3A ADD x NUMBER", "CREATE TABLE x (id NUMBER)",
    "TRUNCATE TABLE BOOKING_3A", "GRANT SELECT ON BOOKING_3A TO PUBLIC", "REVOKE SELECT ON BOOKING_3A FROM PUBLIC",
    "BEGIN NULL; END;", "CALL do_write()", "EXECUTE do_write()",
    "SELECT * FROM BOOKING_3A; DELETE FROM BOOKING_3A",
    "SELECT * FROM BOOKING_3A;;", "SELECT * FROM BOOKING_3A FOR UPDATE",
    "SELECT * INTO copied_table FROM BOOKING_3A", "SELECT * FROM BOOKING_3A@evil",
    'SELECT * FROM "BOOKING_3A@evil"', "SELECT * FROM OTHER.BOOKING_3A",
    "SELECT * FROM SYS.BOOKING_3A", 'SELECT * FROM "hotel_app".BOOKING_3A',
    'SELECT * FROM "booking_3a"', "SELECT * FROM BOOKING_1", "SELECT * FROM BOOKING_3",
    "SELECT * FROM dual", "SELECT secret_function() FROM BOOKING_3A",
    "SELECT SYS.secret_function() FROM BOOKING_3A", "SELECT s.NEXTVAL FROM BOOKING_3A",
    "SELECT * FROM BOOKING_3A WHERE do_write(booking_id)=1",
    "SELECT * FROM BOOKING_3A WHERE EXISTS (SELECT * FROM OTHER.SECRETS)",
    "WITH x AS (SELECT * FROM OTHER.SECRETS) SELECT * FROM x",
    "SELECT * FROM BOOKING_3A UNION ALL SELECT * FROM OTHER.SECRETS",
    "SELECT /*+ PARALLEL(64) */ * FROM BOOKING_3A",
    "SELECT * FROM BOOKING_3A AS OF TIMESTAMP :t", "SELECT * FROM BOOKING_3A ORDER BY booking_id",
    "SELECT COUNT(*) FROM BOOKING_3A", "SELECT 1", "SELECT * FROM TABLE(side_effects())",
    "SELECT * FROM BOOKING_3A WHERE country = 'VN'; -- comment\n DROP TABLE BOOKING_3A",
])
def test_unsafe_or_unsupported_select_rejected(sql):
    with pytest.raises(TaskValidationError):
        validate_local_task(task(sql), 3, "HOTEL_APP")


def test_join_for_vertical_reconstruction():
    sql = "SELECT a.booking_id,b.adr FROM BOOKING_3A a INNER JOIN BOOKING_3B b ON a.booking_id=b.booking_id"
    result = validate_local_task(task(sql, fragments=["BOOKING_3A", "BOOKING_3B"], output_columns=["booking_id", "adr"]), 3, "HOTEL_APP")
    assert "INNER JOIN" in result.sql


@pytest.mark.parametrize("join", ["LEFT JOIN", "CROSS JOIN", "NATURAL JOIN", "FULL OUTER JOIN"])
def test_unsupported_join_rejected(join):
    with pytest.raises(TaskValidationError):
        validate_local_task(task(f"SELECT * FROM BOOKING_3A a {join} BOOKING_3B b ON a.booking_id=b.booking_id",
                                 fragments=["BOOKING_3A", "BOOKING_3B"]), 3, "HOTEL_APP")


def test_missing_or_extra_declared_fragment():
    with pytest.raises(TaskValidationError):
        validate_local_task(task(fragments=["BOOKING_3B"]), 3, "HOTEL_APP")
    with pytest.raises(TaskValidationError):
        validate_local_task(task(fragments=["BOOKING_3A", "BOOKING_3B"]), 3, "HOTEL_APP")


def test_bind_values_are_not_sql():
    result = validate_local_task(task("SELECT * FROM BOOKING_3A WHERE country=:country OR country=:country",
                                      parameters={"country": "'; DELETE FROM BOOKING_3A;--"}), 3, "HOTEL_APP")
    assert ":country" in result.sql
    assert "DELETE" not in result.sql
    assert result.task["parameters"]["country"].startswith("'; DELETE")


@pytest.mark.parametrize("parameters", [{}, {"wrong": "VN"}, {"country": "VN", "extra": 1}])
def test_parameter_mismatch(parameters):
    with pytest.raises(TaskValidationError, match="Bind parameters"):
        validate_local_task(task("SELECT * FROM BOOKING_3A WHERE country=:country", parameters=parameters), 3, "HOTEL_APP")


@pytest.mark.parametrize("changes", [
    {"task_id": ""}, {"site_id": True}, {"site_id": 1}, {"parameters": None},
    {"output_columns": []}, {"fragments": []}, {"sql": ""}, {"sql": "SELECT FROM"},
])
def test_invalid_task(changes):
    with pytest.raises(TaskValidationError):
        validate_local_task(task(**changes), 3, "HOTEL_APP")


@pytest.mark.parametrize("site,fragment", [(1, "BOOKING_1"), (2, "BOOKING_2"), (3, "BOOKING_3B")])
def test_all_site_allocations(site, fragment):
    result = validate_local_task(task(f"SELECT booking_id FROM {fragment}", site_id=site, fragments=[fragment]), site, "HOTEL_APP")
    assert fragment in result.sql


@pytest.mark.parametrize("condition", ["(a.booking_id=b.booking_id)",
    "a.booking_id=b.booking_id AND a.hotel_id=b.hotel_id"])
def test_parenthesized_and_combined_equality_joins(condition):
    sql = f"SELECT a.booking_id FROM BOOKING_3A a INNER JOIN BOOKING_3B b ON {condition}"
    assert validate_local_task(task(sql, fragments=["BOOKING_3A", "BOOKING_3B"]), 3, "HOTEL_APP").sql


def test_no_logging_of_unsupported_sql(caplog):
    with pytest.raises(TaskValidationError):
        validate_local_task(task("CALL private_password_sentinel()"), 3, "HOTEL_APP")
    assert "private_password_sentinel" not in caplog.text
