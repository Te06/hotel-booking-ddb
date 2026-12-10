# Hotel Booking Distributed Database UI

A localhost Streamlit dashboard for demonstrating the accepted three-site core.
The four tabs cover topology, query planning, Oracle metadata, and distributed execution.

## Install and run on Windows PowerShell

Run from the repository root with Python 3.11.9 installed and registered with
the Windows Python launcher.

```powershell
Set-Location 'D:\hotel-booking-ddb'
py -3.11 --version
py -3.11 -m venv ui\.venv
$env:PYTHONDONTWRITEBYTECODE = '1'
.\ui\.venv\Scripts\python.exe -m pip install --cache-dir ui\.pip-cache -r requirements.txt -r ui\requirements.txt
.\ui\.venv\Scripts\python.exe -m ui.launch
```

Open the localhost URL printed by Streamlit. The default is
http://127.0.0.1:8501. Stop the UI with Ctrl+C. The launcher loads
the UI's Streamlit configuration and binds to loopback. It starts only the UI.
Python dependencies are isolated under `ui/.venv`.

The default deployment file is `config/sites.local.json`. To use another
approved file, set `DDB_UI_SITE_CONFIG` to its absolute path in the launch shell.
The coordinator comes from that file. Set the credential environment variables
named by its Oracle settings before starting. Keep the configuration and
credential values private. Use the site's existing processes for Oracle and
the peer servers. Without a valid site configuration, deployment metadata and
historical evidence remain accessible.

## Run automated checks

Use new base directories for separate test runs. Pytest clears the directory
named by its base-temp option before a run.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
.\ui\.venv\Scripts\python.exe -m pip install --cache-dir ui\.pip-cache -r requirements.txt -r ui\requirements-dev.txt
$run = [guid]::NewGuid().ToString('N')
.\ui\.venv\Scripts\python.exe -m pytest ui\tests tests -p no:cacheprovider --basetemp "ui\.artifacts\test-$run"
```

The code runs on Python 3.11 with Streamlit, Pandas, Plotly and tzdata. The
existing root dependencies supply the Oracle driver, SQLGlot and core support.
Plotly renders the diagrams in the browser. Use scroll zoom, drag to pan, and
the modebar camera to download SVG. Tree node details list all attributes
and sibling positions.

## Query and benchmark limits

The planner supports the accepted single-SELECT subset. Select a D01–D12
sample to load its SQL, then analyze it. Editing SQL clears the current
analysis and execution. Review both physical plans and choose **Run Baseline**,
**Run Optimized**, or **Compare Both**. The core validates task SQL again
at execution time. The UI displays up to 200 result rows. Comparison checks
every row, including duplicate multiplicity and NULL values.

Mixed vertical reconstruction is visible in D05–D07. Live key verification
could check Site 3 in one read-only transaction, but the core opens separate
Oracle connections per physical task and cannot reuse that snapshot. Key-dependent
vertical elimination remains disabled for the executed plans.

Live runs execute one through five pairs in fixed baseline-first order.
Progress shows the current plan, completed executions, comparison step and
elapsed time as each step changes.
The median uses coordinator wall time. Remaining metrics come from the final
pair, and byte counts are at the application socket. Cache order and concurrent
site load can influence timings. Percentage reduction uses the baseline as
its denominator. Speedup divides by optimized time. Undefined ratios are
displayed as unavailable.

FT08 is committed historical evidence. It reports median time and last-run
traffic for B01–B03. The archive lacks individual timings and the exact
executed revision. The UI reads the numeric tables in place.

## Oracle procedures and revenue

The Database tab shows eight site-specific procedures for inspecting booking
and stay details CRUD. Select a repository source site to inspect its PL/SQL.
Live catalog inspection reports validity and signatures for the coordinator's
deployed procedures. Choose the configured site's repository source to run
its verified `GetBooking` or `GetStayDetails` and view the returned rows.

`CalculateGlobalRevenue(p_hotel_id IN NUMBER) RETURN NUMBER` estimates room
revenue across the global booking and stay-details views, excluding canceled
bookings. `CalculateTotalRevenue(p_hotel_id IN NUMBER) RETURN NUMBER`
estimates revenue for the physical fragments at the configured local site.
Both scopes support City Hotel (1) and Resort Hotel (2). The UI preserves
the returned Oracle NUMBER precision and labels it estimated room revenue.

Have the site operator configure the official database links and deploy the
site's global views and function from `07_create_global_views.sql` and
`09_create_global_function.sql` in Oracle tools. The local function and CRUD
procedures are in the site's `04_create_procedures.sql`. Load the configured
Oracle username and password environment variables in the launch shell.
Select **Inspect live Oracle catalog** before **Run Function**. The UI
checks the deployed source, signature, schema and dependencies and repeats
verification inside the read-only call. The repository source and failure
reason remain visible when checks fail.

### Persistent demo CRUD

Use **View Source Code by Site** to browse repository definitions. The
execution site always comes from the configured local connection. Match the
source site to the execution site and inspect the Oracle catalog before
running a procedure. Local GETs read the site's physical records. Query
Engine global relations and the Oracle global views provide distributed reads.

| Site | Reserved UI booking IDs |
| --- | --- |
| 1 | 900001000–900001332 |
| 2 | 900001333–900001665 |
| 3 | 900001666–900001999 |

1. Run **InsertBooking** with an unused ID in the site's range and a valid
   country for that site. The app checks all booking and stay fragments
   through the private Oracle links before it stages the insert.
2. Select **Commit** within 120 seconds. Run **InsertStayDetails** against
   the committed parent and commit again. Updates and deletes follow the
   same Run Procedure and Commit sequence.
3. Local GETs can now retrieve their committed records. To retrieve them at
   another site, analyze and execute a distributed SELECT in Query Engine.

The app generates a provenance marker in the demo booking's market segment.
It preserves that value when calling UpdateBooking. The other inputs remain
editable within the procedure, schema and site constraints. Before a mutation
the app locks and verifies the target rows against their recorded Oracle
deployment, marker and fingerprints. Run Procedure with a write leaves the
same Oracle session pending. Failure or expiry rolls it back. Browser
refresh never commits and can detach the pending session until its timer
closes it.

The journal lives in `ui/.runtime/demo.sqlite3`. Keep it with the original
configured deployment and restrict access to the local operator. It stores
hashed deployment identity, record evidence and operation state. It contains
no Oracle credentials. A pending intent is saved before the procedure runs,
and the expected outcome is saved before Oracle commits.

Use **Refresh demo data** to verify actual existence and reconcile an
interrupted operation. Recovery can confirm observed records or absence
after a lost acknowledgement without claiming the original commit was
acknowledged. If Oracle cannot establish the outcome, the journal entry stays
blocked for this deployment. Preserve the registry and have the site operator
investigate the Oracle transaction. Repeated refreshes perform read-only checks.

For cleanup, refresh, select the exact verified bookings, review their booking
and stay status, and confirm **Clean Up Demo Data**. Cleanup rechecks ownership
and calls the official DeleteBooking procedure, which deletes stay details
before the booking fragments. The UI commits the cleanup transaction and
checks absence before marking records removed. Each of the three sites
must clean up its own demo records before reproducing accepted benchmarks.

See [DEMO_GUIDE.md](DEMO_GUIDE.md) and
[FINAL_IMPLEMENTATION_REPORT.md](FINAL_IMPLEMENTATION_REPORT.md).
