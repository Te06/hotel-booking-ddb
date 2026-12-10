# Final implementation report

## PR #20 follow-up

The UI integration builds on merge `fa69274` and uses `609f16e`
as the protection reference for tracked files outside `ui/`.
The Database tab now shows eight CRUD procedures per site and distinguishes
repository PL/SQL from Oracle deployment validity and signatures.
Site 3's booking procedures operate on its split vertical fragments.

The executable function is `CalculateGlobalRevenue(p_hotel_id IN NUMBER)
RETURN NUMBER`. It estimates room revenue from `BOOKING_GLOBAL` and
`STAY_DETAILS_GLOBAL`, excluding cancellations. Hotel 1 is City Hotel
and hotel 2 is Resort Hotel. The local `CalculateTotalRevenue` function
has no UI execution action.

Before invoking the fixed bound SELECT, the UI verifies the deployed
signature, validity, reviewed source hash, the site-specific global view
definitions and flags, and the expected private links and physical tables.
The checks repeat in the invocation's read-only transaction. Deployment
remains a manual Oracle administration task. See
[Oracle procedures and global revenue](README.md#oracle-procedures-and-global-revenue).

Sites 2 and 3 both returned PONG from Site 1. Oracle configuration or
credential environment variables were unavailable. Deployed function
verification and both live hotel calls remain unverified. The dashboard
shows the reviewed repository source and keeps execution disabled until
the live checks pass. No database deployment or data writes were
performed. The CRUD verification scripts were inspected without running them.

The final Python 3.11.9 run passed 989 tests in 38.96 seconds, including
42 UI tests and 947 core regressions. There were zero failures and zero
skips in that run. The 9 Oracle integration tests were excluded because
Oracle was unavailable. The protected hash audit found zero changes,
missing files, or additions across 9,054 files. All non-UI tracked paths
matched `609f16e`, and all previous files remain present.

## Original dashboard delivery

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

The original dashboard shipped before the official revenue function was
available. The PR #20 follow-up above records its integration and current
verification status. Verified-key vertical elimination remains disabled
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
