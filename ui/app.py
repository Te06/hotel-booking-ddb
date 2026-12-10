"""Academic demonstration of the accepted Hotel Booking DDB core."""
from datetime import datetime
from threading import Lock
from time import perf_counter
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
from ui import demo_transactions as demo
from ui import integration as ddb
from ui import procedures
from ui.visuals import graph, tree_figure

TREE_STAGES = {
    "Initial General Query Tree": ("initial_tree", "Represents the validated SQL as relational operations."),
    "Optimized General Query Tree": ("optimized_general_tree", "Applies logical selection and projection rules."),
    "Localized Query Tree": ("localized_tree", "Replaces global relations with site-specific fragments and reconstruction."),
    "Reduced Query Tree": ("reduced_tree", "Removes fragments that the planner can prove are unnecessary."),
}
METRICS = {
    "execution_time_ms": "Execution time (ms)", "total_tasks": "Total tasks", "local_tasks": "Local tasks",
    "remote_tasks": "Remote tasks", "involved_sites": "Involved sites", "accessed_fragments": "Accessed fragments",
    "remote_rows_received": "Remote rows transferred", "network_bytes_sent": "Network bytes sent",
    "network_bytes_received": "Network bytes received", "total_network_bytes": "Total network traffic (bytes)",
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
    st.dataframe(peers, hide_index=True, column_config={
        "Round trip (ms)": st.column_config.NumberColumn("Round-trip time (ms)", format="%.2f")
    })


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


def show_plan(plan, key, *, show_sample_binds=False):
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
        with st.expander("Physical SQL and bound parameters"):
            for task in tasks:
                st.text(f"{task['task_id']} · Site {task['site_id']}")
                st.code(task["sql"], language="sql")
                if task["parameters"] and show_sample_binds:
                    st.json(task["parameters"], expanded=False)
                else:
                    st.text("Bind names · " + (", ".join(task["parameters"]) or "None"))
    else:
        st.info("The plan contains zero physical tasks.")
    st.subheader("Coordinator result assembly")
    show_tree(plan["result_tree"], f"{key}-assembly")


def metric_value(key, value):
    if value is None:
        return "Unavailable"
    if isinstance(value, list):
        return ", ".join(map(str, value)) or "None"
    if isinstance(value, str):
        return value
    return f"{value:,.2f}" if key.startswith("execution_time") else f"{value:,}"


def show_result(result, site=None, plan=None):
    if plan:
        st.caption(f"{plan} plan · Coordinator Site {site}")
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
    metrics = result.get("metrics", {})
    if metrics:
        data = [{"Metric": label, "Value": metric_value(key, metrics.get(key))} for key, label in METRICS.items()]
        ms = metrics.get("execution_time_ms")
        data.insert(1, {"Metric": "Execution time (s)", "Value": metric_value(
            "execution_time_s", ms / 1000 if ms is not None else None)})
        st.dataframe(data, hide_index=True)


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
        return {"report": run_comparison(plans, config, repetitions), "timestamp": timestamp()}
    except (OracleConfigError, OracleError, ExecutionFailure, OSError, ValueError) as exc:
        show_runtime_error(exc)
        return None


def show_runtime_error(exc):
    if isinstance(exc, db.DatabaseUnavailable):
        st.error(str(exc))
    elif isinstance(exc, OracleConfigError):
        st.error(oracle_config_issue(exc))
    elif isinstance(exc, (OracleError, ExecutionFailure)):
        st.error(f"Operation failed · {ddb.public_code(getattr(exc, 'error_code', getattr(exc, 'code', None)))}")
    else:
        st.error("Operation failed. Reload and verify the local configuration.")


def oracle_config_issue(exc):
    if str(exc) in {"Oracle password environment variable is not set",
                    "A non-administrative project username is required",
                    "Oracle settings for the current site are incomplete", "Cannot read Oracle site configuration"}:
        return str(exc)
    return "Oracle configuration or credential environment variables are unavailable."


def run_comparison(plans, config, repetitions):
    lock = st.session_state.setdefault("comparison_lock", Lock())
    if not lock.acquire(blocking=False):
        raise db.DatabaseUnavailable("A comparison is already running in this session.")
    try:
        return comparison_progress(plans, config, repetitions)
    finally:
        lock.release()


def comparison_progress(plans, config, repetitions):
    started = perf_counter()
    steps = repetitions * 2
    bar = st.progress(0, text="Preparing benchmark")

    def step(label, completed):
        bar.progress(completed / steps, text=f"{label} · {completed}/{steps} executions · "
                                            f"{perf_counter() - started:.2f} s elapsed")
    try:
        report = ddb.compare(plans, ddb.coordinator(config), repetitions, lambda _: None, on_step=step)
        if report["status"] == "SUCCESS":
            step("Benchmark completed", steps)
        else:
            bar.empty()
        return report
    except Exception:
        bar.empty()
        raise


def clear_query():
    for key in ("analysis", "query_execution"):
        st.session_state.pop(key, None)


def query_engine(config):
    st.subheader("Query Input")
    examples = ddb.samples()
    custom = "Custom SQL"

    def load_sample():
        if st.session_state.query_example in examples:
            st.session_state.query_sql = examples[st.session_state.query_example]
        clear_query()

    def edit_sql():
        st.session_state.query_example = next(
            (name for name, text in examples.items() if text == st.session_state.query_sql), custom)
        clear_query()

    if "query_example" not in st.session_state:
        st.session_state.query_example = next(iter(examples))
    if "query_sql" not in st.session_state:
        st.session_state.query_sql = examples.get(st.session_state.query_example, "")
    st.selectbox("Sample query", [*examples, custom], key="query_example", on_change=load_sample)
    sql = st.text_area("SQL editor", height=155, key="query_sql", max_chars=12000, on_change=edit_sql)
    st.caption("Supported scope · One SELECT over the global schema, column projections, supported predicates "
               "and INNER equijoins. Vertical key-dependent elimination requires verified keys.")
    if st.button("Analyze Query", disabled=config is None, type="primary"):
        clear_query()
        try:
            st.session_state.analysis = (sql, ddb.analyze(sql, config))
        except (ValueError, SqlglotError, RecursionError) as exc:
            st.error("Query rejected by the SQL parser, semantic validator, or physical task validator.")
            st.text(str(exc)[:1200])
    analysis = st.session_state.get("analysis")
    plans = analysis[1] if config and analysis and analysis[0] == sql else None
    if plans:
        st.success("Analysis completed successfully. Query trees and physical execution plans are ready.")
    st.subheader("Query Analysis & Optimization")
    if plans:
        show_analysis(plans, show_sample_binds=sql in examples.values())
    else:
        st.caption("Analyze the current SQL to view its trees and plans.")
    st.subheader("Query Execution")
    st.caption("Both plans should return equivalent results. Their task allocation and runtime costs can differ.")
    controls = st.columns(3)
    selected = [mode for control, mode, label in zip(
        controls, ("baseline", "optimized", "both"), ("Run Baseline", "Run Optimized", "Compare Both"))
        if control.button(label, disabled=plans is None)]
    mode = next(iter(selected), None)
    if mode:
        st.session_state.pop("query_execution", None)
        try:
            if mode == "both":
                result = run_comparison(plans, config, 1)
            else:
                with st.spinner(f"Running {mode.title()} physical plan"):
                    result = ddb.preview(ddb.coordinator(config).execute(plans[f"{mode}_plan"]))
            st.session_state.query_execution = (sql, mode, timestamp(), result)
        except (OracleConfigError, OracleError, ExecutionFailure, OSError, ValueError) as exc:
            show_runtime_error(exc)
    saved = st.session_state.get("query_execution")
    if plans and saved and saved[0] == sql:
        _, mode, when, result = saved
        st.caption(f"Execution recorded · {when}")
        if mode == "both":
            live_comparison(result, prefix="query-compare", site=config.current_site)
        else:
            show_result(result, config.current_site, mode.title())


def show_analysis(plans, *, show_sample_binds):
    st.caption("Site colors · Site 1 blue, Site 2 green, Site 3 amber. Edge numbers preserve child order.")
    stage = st.selectbox("Query tree stage", list(TREE_STAGES))
    key, description = TREE_STAGES[stage]
    st.caption(description)
    keys = [entry[0] for entry in TREE_STAGES.values()]
    index = keys.index(key)
    if index and plans[key] == plans[keys[index - 1]]:
        st.info("No applicable transformation changed this tree from the previous stage.")
    show_tree(plans[key], f"query-{key}")
    retained = ddb.fragment_occurrences(plans["reduced_tree"])
    before = ddb.fragment_occurrences(plans["localized_tree"])
    st.dataframe([{"Fragment": name, "Relation alias": alias, "Site": site,
                   "Reduction": "Retained" if (alias, name, site) in retained else "Eliminated"}
                  for alias, name, site in sorted(before | retained)], hide_index=True)
    st.markdown("**Structural plan comparison**")
    st.caption("These values come from planning. Runtime measurements appear after execution.")
    st.caption("Vertical reconstruction stays enabled because the query executors cannot share "
               "a Site 3 key-verification snapshot.")
    labels = {"total_tasks": "Tasks", "local_tasks": "Local tasks", "remote_tasks": "Remote tasks",
              "total_involved_sites": "Involved sites", "total_accessed_fragments": "Accessed fragments"}
    reductions = plans["optimization_summary"]["reductions"]
    st.write(" · ".join(f"{labels[key]} {row['baseline']} → {row['optimized']}" for key, row in reductions.items()))
    for column, mode in zip(st.columns(2), ("baseline", "optimized")):
        with column, st.expander(f"{mode.title()} physical plan", expanded=True):
            show_plan(plans[f"{mode}_plan"], f"query-{mode}", show_sample_binds=show_sample_binds)


def schema_section():
    st.subheader("Global Schema and ERD")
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
    section = st.radio("Data distribution", ["Horizontal Fragmentation", "Vertical Fragmentation",
                       "Derived Horizontal Fragmentation", "Data Replication", "Data Allocation"], horizontal=True)
    st.subheader(section)
    booking = FRAGMENTATION["BOOKING"]["horizontal_fragments"]
    logical = next(fragment for fragment in booking if fragment.get("virtual"))
    recorded = db.recorded_distribution()
    counts = {(row["Site"], row["Fragment"]): row["Recorded rows"] for row in recorded}
    if section == "Horizontal Fragmentation":
        show_tree({"type": "BOOKING", "children": [
            {"type": fragment["name"], "site_id": fragment["site_id"],
             "kind": "Logical fragment" if fragment.get("virtual") else "Physical table",
             "predicate": fragment["predicate"]} for fragment in booking]}, "horizontal")
        st.dataframe([{"Fragment": fragment["name"], "Allocation": (
            "Logical · reconstructed at Site 3" if fragment.get("virtual") else f"Site {fragment['site_id']}"),
            "Predicate": fragment["predicate"], "Recorded rows": counts.get((
                fragment["site_id"], fragment["vertical_fragments"][0]["name"]
                if fragment.get("virtual") else fragment["name"]))} for fragment in booking], hide_index=True)
        return
    if section == "Vertical Fragmentation":
        parts = logical["vertical_fragments"]
        key = logical["join_key"]
        condition = f"{parts[0]['name']}.{key} = {parts[1]['name']}.{key}"
        st.caption(f"{logical['name']} is reconstructed at Site {logical['site_id']} using {condition}. "
                   f"Both physical tables contain the shared key {key}.")
        show_tree({"type": logical["name"], "condition": condition, "children": [
            {"type": part["name"], "site_id": part["site_id"]} for part in parts]}, "vertical")
        for column, part in zip(st.columns(2), parts):
            with column:
                st.markdown(f"**{part['name']} · Site {part['site_id']}**")
                st.dataframe([{"Attribute": attr, "Shared key": attr == key} for attr in part["columns"]],
                             hide_index=True)
        return
    if section == "Derived Horizontal Fragmentation":
        definition = FRAGMENTATION["STAY_DETAILS"]
        fragments = definition["fragments"]
        nodes = {}
        edges = []
        for index, fragment in enumerate(fragments):
            parent = fragment["parent_fragment"]
            name = fragment["name"]
            site = fragment["site_id"]
            nodes[parent] = (index, 1, parent, site)
            nodes[name] = (index, 0, name, site)
            edges.append((parent, name, definition["join_key"]))
        st.caption("STAY_DETAILS follows each booking fragment through the shared booking_id foreign key.")
        chart(graph(nodes, edges, 400, "derived"), "derived")
        return
    if section == "Data Replication":
        show_tree({"type": "HOTEL", "children": [
            {"type": replica["table"], "site_id": replica["site_id"],
             "recorded_rows": counts.get((replica["site_id"], replica["table"]))}
            for replica in FRAGMENTATION["HOTEL"]["replicas"]]}, "replication")
        return
    st.dataframe(sorted(db.allocation(), key=lambda row: row["Site"]), hide_index=True)
    st.caption("Recorded import counts · Database handover")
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
    repository_site = st.selectbox("View Source Code by Site", [1, 2, 3],
                                   index=config.current_site - 1 if config else 0)
    site = config.current_site if config else None
    st.write(f"Execution Site: Site {site} — {ddb.SITES[site]}" if site else "Execution Site: Unavailable")
    st.caption("Source selection shows repository code. Operations always use the configured execution site.")
    with st.expander("Repository global views"):
        st.code(db.deployment_source(repository_site, "07_create_global_views.sql"), language="sql")
    left, right = st.columns(2)
    if left.button("Inspect live Oracle catalog", disabled=config is None):
        st.session_state.pop("catalog", None)
        st.session_state.pop("revenue", None)
        st.session_state.pop("procedure_result", None)
        st.session_state.pop("catalog_error", None)
        try:
            st.session_state.catalog = (timestamp(), db.inspect(config))
        except (OracleConfigError, OracleError, ValueError) as exc:
            st.session_state.catalog_error = (
                oracle_config_issue(exc) if isinstance(exc, OracleConfigError) else
                f"Oracle catalog check failed ({ddb.public_code(getattr(exc, 'error_code', None))})."
            )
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
        expected_objects = [(name, "VIEW") for name in db.VIEWS] + [
            (name, "FUNCTION") for name, _ in db.FUNCTIONS.values()]
        st.dataframe([{"Name": name, "Type": kind, "Status": checked_objects.get((name, kind), "Unavailable")}
                      for name, kind in expected_objects], hide_index=True)
        st.dataframe([{"Database link": f"SITE{site}_LINK",
                       "Catalog status": "Present" if site in catalog["links"] else "Unavailable"}
                      for site in (1, 2, 3) if site != config.current_site], hide_index=True)
    st.markdown("**CRUD procedures**")
    procedures = db.repository_procedures(repository_site)
    names = list(procedures)
    name = st.selectbox("Procedure", names, index=names.index("GetBooking"))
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
    procedure_executor(config, repository_site, name, checked_objects)
    demo_management(config, repository_site)
    if "object_checks" in st.session_state:
        when, checks = st.session_state.object_checks
        st.caption(f"Read-only object verification · {when}")
        st.dataframe(checks, hide_index=True)
    revenue_section(config, catalog)


def revenue_section(config, catalog):
    with st.expander("Revenue Functions", expanded=True):
        scope = st.radio("Revenue scope", ["local", "global"], horizontal=True, format_func={
            "local": "Local Revenue — Current Site", "global": "Global Revenue — All Sites",
        }.get)
        site = config.current_site if config else 1
        name = "CalculateTotalRevenue" if scope == "local" else "CalculateGlobalRevenue"
        st.markdown(f"**{name}(p_hotel_id IN NUMBER) RETURN NUMBER**")
        st.caption(f"Official repository PL/SQL · Site {site}" if config else
                   "Official repository PL/SQL · Site 1 example. Current site unavailable.")
        st.code("CREATE OR REPLACE " + db.repository_function(site, scope), language="sql")
        hotel_id = st.selectbox("Hotel", list(db.HOTELS), format_func=lambda hotel: f"{hotel} · {db.HOTELS[hotel]}")
        st.code(db.FUNCTIONS[scope][1], language="sql")
        if catalog:
            status = db.object_status(catalog["objects"], db.FUNCTIONS[scope][0], "FUNCTION")
            st.caption(f"Oracle deployment · {status or 'Missing'}")
        issue = (catalog["revenue"][scope] if catalog else st.session_state.get(
            "catalog_error", "Oracle credentials or deployment have not been checked."))
        if issue:
            st.info(issue)
            if config and scope == "global":
                st.caption(f"Site {site} operator: verify the private database links and deploy "
                           f"database/sql/site{site}/07_create_global_views.sql and "
                           "09_create_global_function.sql in Oracle tools if required. Reinspect the catalog.")
            elif config:
                st.caption(f"Site {site} operator: verify the physical tables and deploy the local function from "
                           f"database/sql/site{site}/04_create_procedures.sql in Oracle tools if required. "
                           "Reinspect the catalog.")
        else:
            st.success("Deployed function, signature and required database objects verified.")
        if st.button("Run Function", disabled=not (config and catalog and issue is None)):
            st.session_state.pop("revenue", None)
            try:
                st.session_state.revenue = (scope, hotel_id, timestamp(), db.run_revenue(config, hotel_id, scope))
            except (OracleConfigError, OracleError, ValueError) as exc:
                catalog["revenue"][scope] = (
                    oracle_config_issue(exc) if isinstance(exc, OracleConfigError) else
                    str(exc) if isinstance(exc, db.RevenueUnavailable) else
                    f"Oracle call failed ({ddb.public_code(getattr(exc, 'error_code', None))}).")
                st.rerun()
        if "revenue" in st.session_state and st.session_state.revenue[:2] == (scope, hotel_id):
            _, _, when, value = st.session_state.revenue
            st.success(f"Function completed · {when}")
            st.text(f"Estimated room revenue · {value}")


def procedure_executor(config, repository_site, name, checked_objects):
    st.markdown("**Stored Procedure Executor**")
    writing = name not in procedures.READ_NAMES
    site = config.current_site if config else None
    session = demo_session()
    pending = session.pending(site)
    st.caption("Stored procedures access local physical tables. To retrieve records committed at another site, "
               "use the Query Engine with a global relation or query an Oracle global view.")
    if site != repository_site:
        st.caption("Choose the configured Site's repository source and inspect the live Oracle catalog to run a procedure.")
    else:
        procedure_form(config, name, checked_objects, writing, session, pending)
    pending = session.pending(site)
    if pending:
        st.success("Procedure executed successfully. Changes are pending commit.")
        st.caption(f"{pending[1]} · Booking {pending[2][0]} · Site {site}. "
                   f"The transaction expires after {demo.PENDING_SECONDS} seconds.")
    if st.button("Commit", disabled=not pending or site != repository_site):
        st.session_state.pop("demo_review", None)
        try:
            ids = session.commit(config)
            st.session_state.demo_message = (
                f"Booking {ids[0]} committed. The changes are persistent and visible to other database sessions.")
            st.rerun()
        except (OracleConfigError, OracleError, ValueError) as exc:
            show_runtime_error(exc)
    if session.notice:
        st.warning(session.notice)
    if st.session_state.get("demo_message"):
        st.success(st.session_state.demo_message)


def demo_session():
    if "demo_session" not in st.session_state:
        st.session_state.demo_session = demo.DemoSession()
    return st.session_state.demo_session


def procedure_form(config, name, checked_objects, writing, session, pending):
    site = config.current_site
    valid = checked_objects.get((name.upper(), "PROCEDURE")) == "VALID"
    st.caption(f"Site {site} · {name} · {'VALID' if valid else 'Deployment pending verification'}")
    st.code(procedures.invocation(site, name), language="sql")
    if writing:
        minimum, maximum = procedures.SITE_RANGES[site]
        st.caption(f"Site {site} reserved IDs: {minimum}–{maximum}. Use Commit to persist a successful write.")
    with st.form(f"procedure_{site}_{name}"):
        values = {}
        for field, default in procedures.defaults(site, name).items():
            label = field.removeprefix("p_").replace("_", " ").capitalize()
            if field == "p_hotel_id":
                values[field] = st.selectbox(label, list(db.HOTELS), format_func=lambda key: db.HOTELS[key])
            elif field in procedures.NUMBER_LIMITS:
                minimum, maximum = procedures.NUMBER_LIMITS[field]
                if writing and field == "p_booking_id":
                    minimum, maximum = procedures.SITE_RANGES[site]
                values[field] = st.number_input(label, min_value=minimum, max_value=maximum, value=default, step=1)
                if field == "p_children" and st.checkbox("Use NULL for children"):
                    values[field] = None
            elif field == "p_market_segment":
                values[field] = st.text_input("Market segment (demo ownership marker)", value=default, disabled=True)
            else:
                values[field] = st.text_input(label, value=default)
        submitted = st.form_submit_button("Run Procedure", disabled=not valid or pending is not None)
    if submitted:
        st.session_state.pop("procedure_result", None)
        st.session_state.pop("demo_message", None)
        try:
            with st.spinner(f"Running {name}"):
                if writing:
                    st.session_state.pop("demo_review", None)
                    session.start(config, name, values)
                else:
                    result = procedures.run_read(config, name, values)
                    st.session_state.procedure_result = (site, name, values, result)
        except (OracleConfigError, OracleError, ValueError) as exc:
            show_runtime_error(exc)
        else:
            if writing:
                st.rerun()
    saved = st.session_state.get("procedure_result")
    if saved and saved[:3] == (site, name, values):
        result = saved[3]
        st.success(f"{name} returned {len(result['rows'])} row(s).")
        st.dataframe(pd.DataFrame(result["rows"], columns=result["columns"]), hide_index=True)


def demo_management(config, repository_site):
    st.subheader("Demo Data Management")
    session = demo_session()
    site = config.current_site if config else None
    pending = session.pending(site)
    st.caption(f"Current execution site: Site {site}" if site else "Current execution site unavailable.")
    if st.button("Refresh demo data", disabled=site is None or pending is not None):
        st.session_state.pop("demo_review", None)
        try:
            st.session_state.demo_review = session.refresh(config)
        except (OracleConfigError, OracleError, ValueError) as exc:
            show_runtime_error(exc)
    review = st.session_state.get("demo_review")
    deployment, records, recovery, unresolved = review if review else (None, [], None, False)
    if recovery:
        st.info(recovery)
    if records:
        st.dataframe(records, hide_index=True)
    elif review:
        st.caption("The current deployment has no tracked demo records.")
    else:
        st.caption("Refresh to verify booking and stay details against Oracle before cleanup.")
        try:
            tracked = journal_rows(session.registry, site)
            if tracked:
                st.dataframe(tracked, hide_index=True)
        except ValueError as exc:
            show_runtime_error(exc)
    ids = [row["Booking ID"] for row in records if row["Cleanup status"] == "Verified target"]
    selected = st.multiselect("Verified demo bookings to remove", ids, max_selections=demo.MAX_CLEANUP,
                              disabled=bool(pending) or unresolved or site != repository_site)
    if selected:
        st.dataframe([row for row in records if row["Booking ID"] in selected], hide_index=True)
    with st.form("demo_cleanup", clear_on_submit=True):
        confirm = st.checkbox("I authorize deletion and commit for the exact bookings listed above.")
        submit = st.form_submit_button("Clean Up Demo Data", disabled=(
            not selected or pending is not None or unresolved or site != repository_site))
    if submit:
        st.session_state.pop("demo_message", None)
        versions = {row["Booking ID"]: row["Last recorded change (UTC)"] for row in records
                    if row["Booking ID"] in selected}
        try:
            removed = session.cleanup(config, versions, deployment, confirmed=confirm)
        except (OracleConfigError, OracleError, ValueError) as exc:
            st.session_state.pop("demo_review", None)
            st.error(f"Cleanup could not be confirmed for booking IDs {', '.join(map(str, selected))}.")
            show_runtime_error(exc)
        else:
            st.session_state.demo_review = (deployment, [
                {**row, "Booking exists": False, "Stay details exist": False,
                 "Commit status": "removed", "Cleanup status": "Absent"}
                if row["Booking ID"] in removed else row for row in records
            ], None, False)
            st.session_state.demo_message = (
                f"Cleanup verified: {len(removed)} committed demo booking(s) removed, with associated stay details.")
            st.rerun()


def journal_rows(registry, site):
    rows = []
    for owned_site, _, state in registry.summaries():
        if owned_site != site:
            continue
        statuses = {key: record["state"] for key, record in state["records"].items()}
        if state["intent"]:
            statuses.update(dict.fromkeys(state["intent"]["changes"], state["intent"]["phase"]))
        rows.extend({"Booking ID": int(key), "Site": owned_site, "Commit status": status,
                     "Booking exists": "Unverified", "Stay details exist": "Unverified",
                     "Cleanup status": "Refresh required"} for key, status in statuses.items())
    return rows


def live_comparison(report, prefix="live", site=None):
    if report["status"] == "SUCCESS":
        st.success("Baseline and optimized results matched under full bag semantics in every pair.")
    else:
        st.error(report["status"])
    if report["timings"]:
        timing_frame = pd.DataFrame(report["timings"]).rename(
            columns={"Baseline": "Baseline (ms)", "Optimized": "Optimized (ms)"})
        st.dataframe(timing_frame, hide_index=True, column_config={
            name: st.column_config.NumberColumn(format="%.2f") for name in ("Baseline (ms)", "Optimized (ms)")
        })
        measured = timing_frame.melt(id_vars="Run", var_name="Plan",
                                     value_name="Execution time (ms)").dropna()
        if not measured.empty:
            chart(px.line(measured, x="Run", y="Execution time (ms)", color="Plan", markers=True),
                  f"{prefix}-timings")
    if report["status"] == "SUCCESS":
        metrics = ddb.comparison_metrics(report)
        display = [{"Metric": "Median execution time (ms)" if row["Metric"] == "execution_time_ms"
                    else METRICS.get(row["Metric"], row["Metric"]),
                    "Baseline": metric_value(row["Metric"], row["Baseline"]),
                    "Optimized": metric_value(row["Metric"], row["Optimized"]),
                    "Reduction (%)": row["Reduction (%)"]} for row in metrics]
        st.dataframe(display, hide_index=True, column_config={
            "Reduction (%)": st.column_config.NumberColumn(format="%.2f")})
        for metric, label in (("execution_time_ms", "Median execution time (ms)"),
                              ("total_network_bytes", "Final-pair network bytes")):
            row = next((row for row in metrics if row["Metric"] == metric), {})
            baseline, optimized = row.get("Baseline"), row.get("Optimized")
            if baseline is not None and optimized is not None:
                chart(px.bar(x=["Baseline", "Optimized"], y=[baseline, optimized],
                             labels={"x": "Plan", "y": label}), f"{prefix}-{metric}")
            if metric == "execution_time_ms":
                ratio = ddb.speedup(baseline, optimized)
                st.metric("Median speedup", f"{ratio:.2f}×" if ratio is not None else "Unavailable")
    for mode, result in report["latest"].items():
        with st.expander(f"{mode.title()} result from latest reported pair"):
            show_result(result, site, mode.title() if site is not None else None)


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
    st.dataframe(evidence, hide_index=True, column_config={
        name: st.column_config.NumberColumn(format="%.2f")
        for name in evidence.columns if "median ms" in name or name.endswith("(%)") or name == "Speedup"
    })
    for metric in ("median ms", "last-run bytes"):
        chart(px.bar(evidence, x="Case", y=[f"Baseline {metric}", f"Optimized {metric}"],
                     barmode="group", labels={"value": metric, "variable": "Plan"}), f"history-{metric}")


def network(config):
    st.caption("For accepted benchmark reproduction, each site must clean up its own demonstration records. "
               "The local registry does not verify other sites.")
    try:
        states = [state for _, _, state in demo_session().registry.summaries()]
        if any(record["state"] in ("committed", "reconciled") for state in states
               for record in state["records"].values()):
            st.warning("Committed demonstration records are present. Clean up demonstration data before "
                       "reproducing the accepted benchmark results.")
        if any(state["intent"] and state["intent"]["phase"] == "committing" for state in states):
            st.warning("A demo commit needs reconciliation. Refresh demo data before reproducing accepted benchmarks.")
    except ValueError as exc:
        show_runtime_error(exc)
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
            show_result(run["result"], config.current_site, mode.title())
            show_plan(run["plans"][f"{mode}_plan"], "distributed", show_sample_binds=True)
        return
    st.caption("Each pair runs baseline first and optimized second. Coordinator timing includes task execution, "
               "remote transport and assembly. Network bytes are measured at the application socket. Fixed order, "
               "caching and site load can affect results. Non-timing metrics come from the final pair.")
    choices = {**LIVE_SCENARIOS, **ddb.samples()}
    choice = st.selectbox("Benchmark scenario", [*choices, "Custom SELECT"])
    with st.form("live_benchmark"):
        sql = st.text_area("Benchmark SQL", max_chars=12000) if choice == "Custom SELECT" else choices[choice]
        if choice != "Custom SELECT":
            st.code(sql, language="sql")
        repeats = st.number_input("Repetitions", min_value=1, max_value=5, value=2, step=1)
        submit = st.form_submit_button("Run live benchmark", disabled=config is None)
    if submit:
        st.session_state.pop("live_run", None)
        run = handle_run(sql, config, repetitions=repeats)
        if run:
            st.session_state.live_run = (sql, repeats, run)
    saved = st.session_state.get("live_run")
    if saved and saved[:2] == (sql, repeats):
        st.caption(saved[2]["timestamp"])
        live_comparison(saved[2]["report"], site=config.current_site)


def main():
    st.set_page_config(page_title="Hotel Booking DDB", layout="wide")
    st.title("Hotel Booking Distributed Database")
    try:
        config = ddb.site_configuration()
    except (OSError, ValueError, TypeError, KeyError):
        config = None
    # Keep results tied to the configuration that produced them.
    if st.session_state.get("config_snapshot") != config:
        demo_session().pending(None)
        for key in ("analysis", "query_execution", "catalog", "catalog_error", "procedure_result", "checks", "local_counts",
                    "object_checks", "revenue", "dist_run", "live_run", "demo_review", "demo_message"):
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
