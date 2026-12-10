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

Open http://127.0.0.1:8501. Stop the UI with Ctrl+C. The launcher loads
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

The planner supports the accepted single-SELECT subset. See the shipped D01–D12
examples. The core validates physical statements again at execution time.
Verified-key vertical fragment elimination remains disabled. The mixed vertical
reconstruction is visible in D05–D07. The UI displays up to 200 result rows.
Comparison still checks full output columns and duplicate multiplicity.

Live runs execute one through five pairs in fixed baseline-first order.
The median uses coordinator wall time. Remaining metrics come from the final
pair, and byte counts are at the application socket. Cache order and concurrent
site load can influence timings. Percentage reduction uses the baseline as
its denominator. Speedup divides by optimized time. Undefined ratios are
displayed as unavailable.

FT08 is committed historical evidence. It reports median time and last-run
traffic for B01–B03. The archive lacks individual timings and the exact
executed revision. The UI reads the numeric tables in place.

See [DEMO_GUIDE.md](DEMO_GUIDE.md) and
[FINAL_IMPLEMENTATION_REPORT.md](FINAL_IMPLEMENTATION_REPORT.md).
