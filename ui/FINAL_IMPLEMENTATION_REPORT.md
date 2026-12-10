# Final implementation report

## Delivery

The four-tab dashboard is implemented on `feat/ui`. The implementation and
tests are in commit `874fbb23dfb77b8200b889773d40b50fb7973b15`.
The handover is in commit `f201187401575c7e04c0d3e7ea7f4b2add54cd2b`.
GitHub accepted the push and reported that commit for `origin/feat/ui`.
The protected remote tag matched its original object. Only the remote
`feat/ui` branch was targeted by the push. Use
`git log --oneline v1.0-core-accepted..feat/ui` for the commit list.

| Area | Delivered |
| --- | --- |
| Overview | Three-site topology, ownership, actual configured coordinator, logical schema and physical allocation |
| Query Engine | D01–D12 examples, SQL validation, four planner trees, two physical plans, task SQL, bind names, ordered result assembly and structural comparison |
| Database | ERD, horizontal and vertical fragmentation, derived fragments, replication, recorded distribution, local counts, catalog source and signatures, link and view checks |
| Network & Execution | On-demand PING/PONG, distributed query scenarios, real task and result display, live comparison and historical FT08 charts |

## Files and dependencies

- `app.py` contains the dashboard. `launch.py` and `.streamlit/config.toml`
  configure startup and localhost binding.
- `integration.py`, `database.py`, and `visuals.py` contain the core
  adapters, Oracle inspection, and diagram rendering.
- `tests/` contains UI and adapter tests. The English handover includes
  the README, project rules, task breakdown, demo guide and audit.
- Tested using Python 3.11.9, Streamlit 1.68.0, Pandas 2.3.3, Plotly 6.9.0
  and tzdata 2026.6, with the unchanged root dependency list.
  The resolver reported all 49 installed packages compatible.

## Verification results

| Check | Result |
| --- | --- |
| UI tests | 19 passed, 0 failed, 0 skipped in the final run |
| Non-destructive core tests | 947 passed, 0 failed, 0 skipped |
| Combined regression | 966 passed in 35.79 seconds |
| App startup | Streamlit localhost health endpoint returned HTTP 200 |
| Loopback integration | Planner, Coordinator, P2P execution and full bag verification passed through the existing test fixture |
| Site 1 physical probe | Sites 2 and 3 timed out. Oracle configuration or credential environment variables were unavailable |
| Oracle integration suite | 9 tests excluded from the run. The environment could not authenticate to Oracle |
| Remaining live validation | Oracle catalog, link/view checks, live counts, physical query execution and physical benchmarks require reachable peers and credentials |

The first UI run found an error in the function gate's exception handling.
The gate now raises a UI-specific exception, and the final run passed.
Browser-level pan, zoom, SVG download and responsive layout were not
manually verified.

## Historical and function status

FT08 provides B01–B03 medians and last-run application traffic. The
evidence contains no individual run timings or exact executed revision.
The live benchmark runs baseline first in each pair, which can introduce
cache-order effects. It checks full duplicate multiplicity before
declaring result equivalence.

The repository supplied no official total revenue function. Oracle metadata
was unavailable in this session. The dashboard looks for a standalone
`CALCULATE_TOTAL_REVENUE` and currently disables execution. Nguyen should
provide the official deployed name, signature, source and dependencies.
Review them for read-only behavior, including indirect calls and autonomous
transactions. Confirm deployment and privileges, update the fixed invocation
if the signature differs, and pin the reviewed source hash before the first
live call. Verified-key vertical elimination likewise remains disabled
pending key verification.

## Integrity and safety

Every tracked baseline path matched the accepted commit. All additions were
under `ui/`. The hash audit covered 9,054 protected files, including the
core environment, ignored evidence and external regression backup. It
found zero changed, missing or new protected files. The staged diff and
sensitive-value scan passed. The protected tag and `main` retained their
original references. No Oracle schema or persistent data changes occurred.
See [AI_AUDIT.md](AI_AUDIT.md).

## Windows PowerShell

```powershell
Set-Location 'D:\hotel-booking-ddb'
py -3.11 --version
py -3.11 -m venv ui\.venv
$env:PYTHONDONTWRITEBYTECODE = '1'
.\ui\.venv\Scripts\python.exe -m pip install --cache-dir ui\.pip-cache -r requirements.txt -r ui\requirements.txt
.\ui\.venv\Scripts\python.exe -m ui.launch
```

Use Python 3.11.9. Open http://127.0.0.1:8501. The
[demo guide](DEMO_GUIDE.md) provides separate workflows for each member.
