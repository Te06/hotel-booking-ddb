"""Academic demonstration of the accepted Hotel Booking DDB core."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import streamlit as st
from sqlglot.errors import SqlglotError

from src.db_connector.oracle_config import OracleConfigError
from src.db_connector.oracle_connector import OracleError
from src.execution.distributed import ExecutionFailure
from src.query_engine.fragmentation import FRAGMENTATION
from src.query_engine.global_schema import GLOBAL_SCHEMA
from ui import database as db
from ui import integration as ddb
from ui.visuals import graph, tree_figure

TREE_STAGES = {
    "Initial general": "initial_tree",
    "Optimized general": "optimized_general_tree",
    "Localized": "localized_tree",
    "Reduced": "reduced_tree",
}
LIVE_SCENARIOS = {
    "B01 · Remote fragment reduction": "SELECT booking_id, country, adr FROM BOOKING WHERE country = 'GBR'",
    "B02 · Multi-site optimization": "SELECT booking_id, country, adr FROM BOOKING "
                                      "WHERE country = 'PRT' OR country = 'GBR' OR country = 'USA'",
    "B03 · Distributed join": "SELECT b.booking_id, b.country, s.adults FROM BOOKING b "
                               "INNER JOIN STAY_DETAILS s ON b.booking_id = s.booking_id "
                               "WHERE b.country = 'PRT' AND s.adults > 2",
}
ROLES = {1: "Query planning and optimization", 2: "Oracle schema, fragmentation and replication",
         3: "Peer communication and distributed execution"}


def timestamp():
    return datetime.now(ZoneInfo("Asia/Saigon")).strftime("%Y-%m-%d %H:%M:%S %Z")


def chart(figure, key):
    st.plotly_chart(figure, key=key, config={"scrollZoom": True, "displaylogo": False,
                    "toImageButtonOptions": {"format": "svg", "filename": key}})


def topology(config, key):
    nodes = {site: (*position, f"Site {site} · {ddb.SITES[site]}" +
             ("\nCoordinator" if config and config.current_site == site else ""), site)
             for site, position in {1: (0, 0), 2: (1, 1), 3: (2, 0)}.items()}
    chart(graph(nodes, [(1, 2, "TCP/IP ↔"), (2, 3, "TCP/IP ↔"), (3, 1, "TCP/IP ↔")],
                335, key), key)


def show_checks():
    if "checks" not in st.session_state:
        st.caption("Live connection checks have not run.")
        return
    when, oracle, peers = st.session_state.checks
    st.caption(f"Last requested check · {when}")
    st.write(f"Local Oracle · {oracle}")
    st.dataframe(peers, hide_index=True)


def overview(config):
    st.subheader("Three-site architecture")
    topology(config, "overview-topology")
    st.dataframe([{"Site": site, "Owner": ddb.SITES[site], "Responsibility": role}
                  for site, role in ROLES.items()], hide_index=True)
    show_checks()
    st.caption("Run connection checks in Network & Execution.")
    st.subheader("Global relations and physical allocation")
    st.caption("Source · Accepted planner metadata")
    st.dataframe([{"Relation": name, "Distribution": definition["type"],
                   "Primary key": ", ".join(GLOBAL_SCHEMA[name]["primary_key"])}
                  for name, definition in FRAGMENTATION.items()], hide_index=True)
    st.dataframe(db.allocation(), hide_index=True)


def show_tree(tree, key):
    figure, details = tree_figure(tree, key)
    chart(figure, key)
    with st.expander("Ordered node details"):
        st.dataframe(details, hide_index=True)


def show_plan(plan, key):
    tasks = plan["tasks"]
    st.subheader("Physical task allocation")
    if tasks:
        assignments = [{"Task": task["task_id"], "Site": f"Site {task['site_id']}",
                        "Scope": "Local" if task["site_id"] == plan["coordinator_site"] else "Remote",
                        "Fragments": ", ".join(task["fragments"])} for task in tasks]
        distribution = pd.DataFrame(assignments).groupby(["Site", "Scope"]).size().reset_index(name="Tasks")
        chart(px.bar(distribution, x="Site", y="Tasks", color="Scope", barmode="group",
                     color_discrete_map={"Local": "#173761", "Remote": "#547BA4"}), f"{key}-allocation")
        st.dataframe(assignments, hide_index=True)
        with st.expander("Physical SQL and bind names"):
            for task in tasks:
                st.text(f"{task['task_id']} · Site {task['site_id']}")
                st.code(task["sql"], language="sql")
                st.text("Binds (values hidden) · " + (", ".join(task["parameters"]) or "None"))
    else:
        st.info("The plan contains zero physical tasks.")
    st.subheader("Coordinator result assembly")
    show_tree(plan["result_tree"], f"{key}-assembly")


def show_result(result):
    if result["status"] != "SUCCESS":
        st.error(f"Execution failed · {result['error_code']}")
    else:
        count = result["row_count"]
        unit = "row" if count == 1 else "rows"
        st.success(f"Execution completed · {count:,} {unit}")
        if result["row_count"] > ddb.RESULT_LIMIT:
            st.caption(f"Showing the first {ddb.RESULT_LIMIT} rows.")
        frame = pd.DataFrame(result["rows"], columns=result["columns"])
        # Preserve Oracle scalar representations and support repeated output labels.
        if not frame.columns.is_unique:
            frame.columns = [f"{name} [{index}]" for index, name in enumerate(frame.columns, 1)]
        st.dataframe(frame, hide_index=True)
    if result.get("metrics"):
        st.json(result["metrics"], expanded=False)


def handle_run(sql, config, repetitions=None, mode="optimized"):
    try:
        plans = ddb.analyze(sql, config)
    except (ValueError, SqlglotError, RecursionError) as exc:
        st.error("Query rejected by the SQL parser, semantic validator, or physical task validator.")
        st.text(str(exc)[:1200])
        return None
    try:
        if repetitions is None:
            executor = ddb.coordinator(config)
            return {"plans": plans, "result": ddb.preview(executor.execute(plans[f"{mode}_plan"])),
                    "mode": mode, "timestamp": timestamp()}
        progress = st.progress(0, text=f"Running {repetitions} baseline/optimized pairs")
        try:
            report = ddb.compare(plans, ddb.coordinator(config), repetitions,
                                 lambda done: progress.progress(done / repetitions))
            return {"report": report, "timestamp": timestamp()}
        finally:
            progress.empty()
    except (OracleConfigError, OracleError, ExecutionFailure, OSError, ValueError) as exc:
        show_runtime_error(exc)
        return None


def show_runtime_error(exc):
    if isinstance(exc, db.RevenueUnavailable):
        st.error(str(exc))
    elif isinstance(exc, OracleConfigError):
        st.error("Oracle configuration or credential environment variables are unavailable.")
    elif isinstance(exc, (OracleError, ExecutionFailure)):
        st.error(f"Operation failed · {ddb.public_code(getattr(exc, 'error_code', getattr(exc, 'code', None)))}")
    else:
        st.error("Operation failed. Reload and verify the local configuration.")


def query_engine(config):
    examples = ddb.samples()
    example = st.selectbox("Sample query", list(examples))
    if "query_sql" not in st.session_state:
        st.session_state.query_sql = examples[example]
    if st.button("Load sample"):
        st.session_state.query_sql = examples[example]
    sql = st.text_area("SQL editor", height=170, key="query_sql", max_chars=12000)
    st.caption("Supported scope · One SELECT over the global schema, column projections, supported predicates "
               "and INNER equijoins. Vertical key-dependent elimination requires verified keys.")
    mode = st.radio("Plan to execute", ["optimized", "baseline"], horizontal=True, format_func=str.title)
    left, right = st.columns(2)
    if left.button("Analyze Query", disabled=config is None, type="primary"):
        st.session_state.pop("analysis", None)
        try:
            st.session_state.analysis = (sql, ddb.analyze(sql, config))
        except (ValueError, SqlglotError, RecursionError) as exc:
            st.error("Query rejected by the SQL parser, semantic validator, or physical task validator.")
            st.text(str(exc)[:1200])
    if right.button("Execute Query", disabled=config is None):
        st.session_state.pop("query_execution", None)
        with st.spinner("Executing the physical plan"):
            run = handle_run(sql, config, mode=mode)
        if run:
            st.session_state.analysis = (sql, run["plans"])
            st.session_state.query_execution = (sql, run)
    analysis = st.session_state.get("analysis")
    if analysis and analysis[0] == sql:
        plans = analysis[1]
        st.success("SQL parsed, validated and planned.")
        st.caption("Site colors · Site 1 blue, Site 2 green, Site 3 amber. Sibling edges are numbered in source order.")
        stage = st.radio("Query tree stage", list(TREE_STAGES), horizontal=True)
        show_tree(plans[TREE_STAGES[stage]], f"query-{TREE_STAGES[stage]}")
        st.subheader("Baseline and optimized structural comparison")
        st.dataframe([{"Metric": key, "Baseline": row["baseline"], "Optimized": row["optimized"],
                       "Reduction (%)": row["reduction_percentage"]}
                      for key, row in plans["optimization_summary"]["reductions"].items()], hide_index=True)
        plan_mode = st.radio("Physical plan", ["baseline", "optimized"], horizontal=True, format_func=str.title)
        show_plan(plans[f"{plan_mode}_plan"], f"query-{plan_mode}")
    execution = st.session_state.get("query_execution")
    if execution and execution[0] == sql:
        run = execution[1]
        st.caption(f"{run['mode'].title()} plan · {run['timestamp']}")
        show_result(run["result"])


def schema_section():
    st.subheader("Global schema")
    nodes = {table: (index, 0, f"{table}\nPK · {', '.join(meta['primary_key'])}", None)
             for index, (table, meta) in enumerate(GLOBAL_SCHEMA.items())}
    edges = [(table, key["references_table"], key["column"])
             for table, meta in GLOBAL_SCHEMA.items() for key in meta["foreign_keys"]]
    chart(graph(nodes, edges, 240, "global-erd"), "global-erd")
    columns = []
    for table, meta in GLOBAL_SCHEMA.items():
        references = {key["column"]: f"{key['references_table']}.{key['references_column']}"
                      for key in meta["foreign_keys"]}
        columns.extend({"Table": table, "Attribute": column, "PK": column in meta["primary_key"],
                        "References": references.get(column)} for column in meta["columns"])
    st.dataframe(columns, hide_index=True)


def fragmentation_section(config):
    st.subheader("Fragmentation and allocation")
    table = st.radio("Relation", list(FRAGMENTATION), horizontal=True)
    definition = FRAGMENTATION[table]
    children = []
    for fragment in definition.get("horizontal_fragments", definition.get("fragments", [])):
        child = {"type": fragment["name"], "site_id": fragment["site_id"]}
        if "predicate" in fragment:
            child["predicate"] = fragment["predicate"]
        if "parent_fragment" in fragment:
            child["derived_from"] = fragment["parent_fragment"]
            child["join_key"] = definition["join_key"]
        if fragment.get("virtual"):
            child.update(join_key=fragment["join_key"], children=[
                {"type": part["name"], "site_id": part["site_id"], "attributes": ", ".join(part["columns"])}
                for part in fragment["vertical_fragments"]])
        children.append(child)
    children.extend({"type": replica["table"], "site_id": replica["site_id"]}
                    for replica in definition.get("replicas", []))
    show_tree({"type": table, "strategy": definition["type"], "children": children}, "fragmentation")
    st.dataframe(db.allocation(), hide_index=True)
    recorded = db.recorded_distribution()
    st.caption("Recorded import counts · Database handover. Site 3 vertical copies each hold the same booking keys.")
    st.dataframe(recorded, hide_index=True)
    if st.button("Count local physical rows", disabled=config is None):
        st.session_state.pop("local_counts", None)
        try:
            st.session_state.local_counts = (timestamp(), db.checked_counts(config))
        except (OracleConfigError, OracleError, ValueError) as exc:
            show_runtime_error(exc)
    if "local_counts" in st.session_state:
        when, counts = st.session_state.local_counts
        st.caption(f"Live physical counts · {when}")
        st.dataframe(counts, hide_index=True)


def objects_section(config):
    st.subheader("Oracle objects")
    repository_site = st.selectbox("Repository source site", [1, 2, 3],
                                   index=config.current_site - 1 if config else 0)
    with st.expander("Repository global views"):
        st.code(db.deployment_source(repository_site, "07_create_global_views.sql"), language="sql")
    left, right = st.columns(2)
    if left.button("Inspect live Oracle catalog", disabled=config is None):
        st.session_state.pop("catalog", None)
        st.session_state.pop("revenue", None)
        st.session_state.pop("catalog_error", None)
        try:
            st.session_state.catalog = (timestamp(), db.inspect(config))
        except (OracleConfigError, OracleError, ValueError) as exc:
            st.session_state.catalog_error = "Oracle catalog could not be verified."
            show_runtime_error(exc)
    if right.button("Verify links and views", disabled=config is None):
        st.session_state.pop("object_checks", None)
        try:
            st.session_state.object_checks = (timestamp(), db.verify_deployed(config))
        except (OracleConfigError, OracleError, ValueError) as exc:
            show_runtime_error(exc)
    catalog = {}
    checked_objects = {}
    if "catalog" in st.session_state:
        when, catalog = st.session_state.catalog
        st.caption(f"Oracle catalog · {when}")
        checked_objects = {(name, kind): status for name, kind, status in catalog["objects"]}
        expected_objects = [(name, "VIEW") for name in db.VIEWS] + [(db.FUNCTION, "FUNCTION")]
        st.dataframe([{"Name": name, "Type": kind, "Status": checked_objects.get((name, kind), "Unavailable")}
                      for name, kind in expected_objects], hide_index=True)
        st.dataframe([{"Database link": f"SITE{site}_LINK",
                       "Catalog status": "Present" if site in catalog["links"] else "Unavailable"}
                      for site in (1, 2, 3) if site != config.current_site], hide_index=True)
    st.markdown("**CRUD procedures**")
    procedures = db.repository_procedures(repository_site)
    name = st.selectbox("Procedure", list(procedures))
    st.write(db.PROCEDURES[name])
    st.caption(f"Repository source · Site {repository_site}")
    st.code(procedures[name], language="sql")
    if catalog:
        status = checked_objects.get((name.upper(), "PROCEDURE"), "Missing")
        st.caption(f"Oracle deployment · Site {config.current_site} · {status}")
        arguments = catalog["procedures"].get(name.upper())
        if arguments:
            st.dataframe(pd.DataFrame(arguments, columns=["Position", "Parameter", "Mode", "Type"]), hide_index=True)
    else:
        st.caption("Oracle procedure deployment has not been verified.")
    if "object_checks" in st.session_state:
        when, checks = st.session_state.object_checks
        st.caption(f"Read-only object verification · {when}")
        st.dataframe(checks, hide_index=True)
    with st.expander("Calculate Global Revenue", expanded=True):
        st.caption(f"Official repository PL/SQL · Site {repository_site}")
        st.code("CREATE OR REPLACE " + db.repository_function(repository_site), language="sql")
        hotel_id = st.selectbox("Hotel", list(db.HOTELS), format_func=lambda hotel: f"{hotel} · {db.HOTELS[hotel]}")
        st.code(db.INVOCATION, language="sql")
        issue = (catalog.get("function_issue") if catalog else
                 st.session_state.get("catalog_error", "Oracle deployment has not been verified."))
        if issue:
            st.info(issue)
            st.caption("Have the site operator verify the database links and deploy the official views and function "
                       "in Oracle tools if required. Then select Inspect live Oracle catalog.")
        else:
            st.success("Deployed function, signature, views and linked tables verified.")
        if st.button("Run Function", disabled=not (config and catalog and issue is None)):
            st.session_state.pop("revenue", None)
            try:
                st.session_state.revenue = (hotel_id, timestamp(), db.run_revenue(config, hotel_id))
            except (OracleConfigError, OracleError, ValueError) as exc:
                catalog["function_issue"] = (str(exc) if isinstance(exc, db.RevenueUnavailable)
                                             else "Oracle could not complete the verified read-only call.")
                st.rerun()
        if "revenue" in st.session_state and st.session_state.revenue[0] == hotel_id:
            _, when, value = st.session_state.revenue
            st.success(f"Function completed · {when}")
            st.text(f"Estimated room revenue · {value}")


def live_comparison(report):
    if report["status"] == "SUCCESS":
        st.success("Baseline and optimized results matched under full bag semantics in every pair.")
    else:
        st.error(report["status"])
    if report["timings"]:
        timing_frame = pd.DataFrame(report["timings"])
        st.dataframe(timing_frame, hide_index=True)
        measured = timing_frame.melt(id_vars="Run", var_name="Plan",
                                     value_name="Execution time (ms)").dropna()
        if not measured.empty:
            chart(px.line(measured, x="Run", y="Execution time (ms)", color="Plan", markers=True),
                  "live-timings")
    if report["status"] == "SUCCESS":
        metrics = ddb.comparison_metrics(report)
        display = [{key: (", ".join(map(str, val)) if isinstance(val, list) else
                          str(val) if val is not None else None) if key in ("Baseline", "Optimized") else val
                    for key, val in row.items()} for row in metrics]
        st.dataframe(display, hide_index=True)
        for metric, label in (("execution_time_ms", "Median execution time (ms)"),
                              ("total_network_bytes", "Final-pair network bytes")):
            row = next((row for row in metrics if row["Metric"] == metric), {})
            baseline, optimized = row.get("Baseline"), row.get("Optimized")
            if baseline is not None and optimized is not None:
                chart(px.bar(x=["Baseline", "Optimized"], y=[baseline, optimized],
                             labels={"x": "Plan", "y": label}), f"live-{metric}")
            if metric == "execution_time_ms":
                ratio = ddb.speedup(baseline, optimized)
                st.metric("Median speedup", f"{ratio:.2f}×" if ratio is not None else "Unavailable")
    for mode, result in report["latest"].items():
        with st.expander(f"{mode.title()} result from latest reported pair"):
            show_result(result)


def history_section():
    st.subheader("FT08 physical site evidence")
    evidence = pd.DataFrame(ddb.historical(), columns=[
        "Case", "Baseline median ms", "Optimized median ms", "Baseline last-run bytes", "Optimized last-run bytes"
    ])
    st.caption("Source · docs/evidence/FT08_PHYSICAL_TEST_EVIDENCE.md. The archive reports median execution "
               "times and final-run traffic. Per-run timings and an exact executed revision are unavailable.")
    if evidence.empty:
        st.warning("No historical benchmark summaries were found.")
        return
    if evidence.isna().any().any():
        st.warning("One or more historical benchmark measurements are unavailable.")
        st.dataframe(evidence, hide_index=True)
        return
    evidence["Speedup"] = [ddb.speedup(b, o) for b, o in zip(evidence["Baseline median ms"], evidence["Optimized median ms"])]
    evidence["Time reduction (%)"] = [ddb.percentage(b, o) for b, o in zip(evidence["Baseline median ms"], evidence["Optimized median ms"])]
    evidence["Traffic reduction (%)"] = [ddb.percentage(b, o) for b, o in zip(evidence["Baseline last-run bytes"], evidence["Optimized last-run bytes"])]
    st.dataframe(evidence, hide_index=True)
    for metric in ("median ms", "last-run bytes"):
        chart(px.bar(evidence, x="Case", y=[f"Baseline {metric}", f"Optimized {metric}"],
                     barmode="group", labels={"value": metric, "variable": "Plan"}), f"history-{metric}")


def network(config):
    st.subheader("Peer monitoring")
    topology(config, "network-topology")
    if st.button("Check peers and local Oracle", disabled=config is None):
        with st.spinner("Checking application PING/PONG and Oracle health"):
            oracle = "Reachable"
            try:
                ddb.oracle_connector(config).health_check()
            except (OracleConfigError, OracleError, ValueError) as exc:
                oracle = getattr(exc, "error_code", "Configuration unavailable")
            st.session_state.checks = (timestamp(), oracle, ddb.ping_peers(config))
            st.rerun()
    show_checks()
    section = st.radio("Execution section", ["Distributed execution", "Live benchmark", "Historical benchmark"],
                       horizontal=True)
    if section == "Historical benchmark":
        history_section()
        return
    if section == "Distributed execution":
        choices = ddb.samples()
        choice = st.selectbox("Execution scenario", list(choices))
        mode = st.radio("Execution plan", ["optimized", "baseline"], format_func=str.title, horizontal=True)
        st.code(choices[choice], language="sql")
        if st.button("Run distributed query", disabled=config is None):
            st.session_state.pop("dist_run", None)
            with st.spinner("Executing tasks and assembling results"):
                run = handle_run(choices[choice], config, mode=mode)
            if run:
                st.session_state.dist_run = (choice, mode, run)
        saved = st.session_state.get("dist_run")
        if saved and saved[:2] == (choice, mode):
            run = saved[2]
            st.caption(run["timestamp"])
            show_result(run["result"])
            show_plan(run["plans"][f"{mode}_plan"], "distributed")
        return
    st.caption("Each pair runs baseline first and optimized second. Coordinator timing includes task execution, "
               "remote transport and assembly. Network bytes are measured at the application socket. Fixed order, "
               "caching and site load can affect results. Non-timing metrics come from the final pair.")
    choices = {**LIVE_SCENARIOS, **ddb.samples()}
    choice = st.selectbox("Benchmark scenario", [*choices, "Custom SELECT"])
    sql = (st.text_area("Benchmark SQL", max_chars=12000) if choice == "Custom SELECT" else choices[choice])
    if choice != "Custom SELECT":
        st.code(sql, language="sql")
    repeats = st.number_input("Repetitions", min_value=1, max_value=5, value=2, step=1)
    if st.button("Run live benchmark", disabled=config is None or not sql.strip()):
        st.session_state.pop("live_run", None)
        run = handle_run(sql, config, repetitions=repeats)
        if run:
            st.session_state.live_run = (sql, repeats, run)
    saved = st.session_state.get("live_run")
    if saved and saved[:2] == (sql, repeats):
        st.caption(saved[2]["timestamp"])
        live_comparison(saved[2]["report"])


def main():
    st.set_page_config(page_title="Hotel Booking DDB", layout="wide")
    st.title("Hotel Booking Distributed Database")
    try:
        config = ddb.site_configuration()
    except (OSError, ValueError, TypeError, KeyError):
        config = None
    # Keep results tied to the configuration that produced them.
    if st.session_state.get("config_snapshot") != config:
        for key in ("analysis", "query_execution", "catalog", "catalog_error", "checks", "local_counts",
                    "object_checks", "revenue", "dist_run", "live_run"):
            st.session_state.pop(key, None)
        st.session_state.config_snapshot = config
    if config:
        st.caption(f"Coordinator · Site {config.current_site} · {ddb.SITES[config.current_site]}")
    else:
        st.warning("Coordinator unavailable. Configure the local site to enable planning and live checks.")
    tabs = st.tabs(["Overview", "Query Engine", "Database", "Network & Execution"])
    with tabs[0]:
        overview(config)
    with tabs[1]:
        query_engine(config)
    with tabs[2]:
        schema_section()
        fragmentation_section(config)
        objects_section(config)
    with tabs[3]:
        network(config)


main()
