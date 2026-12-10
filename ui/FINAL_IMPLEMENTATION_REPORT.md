# Final implementation report

## Persistent CRUD and demo cleanup

This delivery builds on `f0477cf`. The previous executor rolled back each
write before returning, so a later GET on another Oracle session could
never find the inserted record.

GitHub confirmed publication of implementation commit
`09ecc2b345c40d961d15a34f35af06277069b3d2` to `origin/feat/ui`.
Remote `main` and `v1.0-core-accepted` matched their pre-push revisions.

| Area | Current delivery |
| --- | --- |
| Run Procedure | Local reads retain SYS_REFCURSOR handling. Reviewed writes stage a transaction with an explicit pending status. |
| Commit | Uses the original Oracle connection and active transaction. Confirms the expected Oracle record state after commit. A failed or expired write is rolled back and released. |
| Registry | `ui/.runtime/demo.sqlite3` stores site and hashed deployment identity, ownership marker, creation and update times, record fingerprints, operation intent, and commit and cleanup state. A site-wide file lock serializes writers and recovery. |
| Record protection | Site-specific reserved IDs, global collision checks against physical fragments, generated ownership marker, exact Oracle row evidence, row locks, primary-key and trigger checks, and reviewed procedure source and signatures. |
| Cleanup | Refresh, review exact IDs and stay details, then confirm the selected targets. The reviewed DeleteBooking handles stay details and booking fragments in foreign-key order. Cleanup records advance after a successful commit and absence check. |
| Access and benchmarks | Source browsing leaves the execution site fixed. Procedures read local tables. Query Engine and Oracle global views provide distributed access. A local registry warning identifies tracked persistent rows and unresolved commits. |

The pending deadline is 120 seconds. On a browser reload, the old application
session may retain the transaction until expiry. A process exit releases the
writer lock, and the next refresh reconciles the journal against Oracle.
An interrupted commit whose after-state is visible can be recorded as
reconciled. An unresolved result stays blocked for that deployment pending
operator investigation. Preserve the journal. Retired demo IDs are not reused.

The intended acceptance sequence is Site 1 insert and commit, insert stay
details and commit, local GET, followed by the distributed SELECT on Sites 2
and 3. Then commit an update on Site 1 and repeat the remote reads. Finish
by cleaning up on Site 1 and verifying that the distributed SELECT is empty
for the chosen ID. The full procedure is in the [demo guide](DEMO_GUIDE.md).

### Verification and remaining limits

- Python 3.11.9 passed 1,023 automated tests in 54.06 seconds, including
  76 UI tests and 947 non-destructive core regressions. Oracle writes,
  commit errors, recovery, session isolation, expiry, Site 3 cleanup and
  post-commit verification were exercised with mocks and isolated journals.
- Site 1 received PONG from both physical peers. The test shell lacked
  usable Oracle credentials, so the nine Oracle integration tests were
  excluded. The persistent CRUD and cross-site workflow requires manual
  human acceptance against the configured deployment.
- The accepted distribution has no global uniqueness constraint across
  independent external writers. Operators must use the disjoint UI site
  reservations and keep external writes out of them. The app blocks
  insertion when a required private link or fragment cannot be checked.
- Non-UI files match `609f16e`. All 9,054 audited protected files,
  both protected Git refs and the existing evidence were preserved.
  No persistent Oracle operations or DDL were performed during development.

Use the [Windows startup instructions](README.md#install-and-run-on-windows-powershell)
with the local site's existing Oracle configuration. Follow
[interrupted operation and cleanup guidance](README.md#persistent-demo-crud)
if the journal reports an unresolved commit.

## Previous UI refinement

This delivery builds on `4c447e2` and retains the four primary tabs.
GitHub confirmed publication of implementation commit
`5a58ab73ae9a7fd7896cb8c250b3b0e0fa4fa7f1` to `origin/feat/ui`.
The remote `main` and accepted tag matched their pre-push revisions.

| Fix | Delivered behavior |
| --- | --- |
| FIX.01 | Query input, offline analysis and execution have separate sections. Actual tree stages show retained and eliminated fragments and explain unchanged stages. |
| FIX.02 | Baseline and Optimized plans appear side by side, with task counts, diagrams, reviewed sample binds and actual assembly trees. |
| FIX.03 | Run Baseline, Run Optimized and Compare Both use the current analyzed plans. Results show the coordinator, measured runtime and traffic. Comparisons use complete result bags. |
| FIX.04 | Global ERD, horizontal and vertical fragmentation, derived fragmentation, replication and allocation have named sections. Recorded import counts and Oracle counts have distinct labels. |
| FIX.05 | Global revenue reports the Oracle configuration, schema, source, signature, dependency or link issue that blocked verification. |
| FIX.06 | Local and global revenue use their respective reviewed source hashes, fixed bound invocation and read-only Oracle transactions. |
| FIX.07 | Eight reviewed procedures are selectable. Reads consume SYS_REFCURSOR. Writes require opt-in and are restricted to transaction-owned records in 900001000–900001999. |
| FIX.08 | Timing tables state milliseconds or seconds and use two decimal places. FT08 retains historical median time and last-run traffic. |
| FIX.09 | Benchmarks show current plan and repetition, completed executions, elapsed time and comparison progress. Partial failures stop the run and preserve reported timings. |
| FIX.10 | Sample selection loads SQL immediately. Edits and sample changes clear old plans and results. |

### Vertical reduction and Oracle status

Key-dependent vertical elimination remains disabled. An authoritative Site 3
query could verify uniqueness, non-null keys and matching key sets in one
Oracle snapshot. The accepted Coordinator, local executor and peer protocol
do not carry that snapshot to separately opened task sessions. The UI
continues to show actual Site 3 mixed reconstruction.

Site 1 received PONG from both physical peers. Its configured Oracle
username and password were unset in the launch environment. The core
configuration loader rejected the missing project username before
connecting. Local and global function deployment, live revenue results,
live procedure calls and physical runtime benchmarks remain unverified.
Load the site's credential variables and inspect the catalog. If needed,
the site operator deploys `04_create_procedures.sql` for CRUD and local
revenue, then verifies the private links and deploys
`07_create_global_views.sql` and `09_create_global_function.sql` for
global revenue using Oracle tools.

Demo Write Mode checks booking ID collisions, key constraints, enabled
triggers and reviewed source before issuing any procedure call. It seeds
required rows in the same connection as the selected operation and rolls
back before returning, including on failures. There is no commit control.
Oracle DDL and database writes were not performed during development.

### Browser and integrity

Python 3.11.9 passed 1,013 automated tests in 38.55 seconds. That includes
66 UI tests and 947 non-destructive core tests, with zero failures or skips
in the selected suites. The nine Oracle integration tests were excluded
because the launch environment lacked credentials.

The actual Streamlit dashboard was opened in Chrome. Checks covered all
four tabs, automatic sample-to-SQL loading, analysis gating and a rendered
query tree, the Database sections and disabled Oracle controls, and the
B01 benchmark form. Benchmark runtime progress was exercised in automated
tests. Oracle credentials prevented a physical benchmark in this session.
Browser zoom, pan and SVG export remain available through Plotly. Those
gestures and export were not exercised in the Chrome check.

All non-UI tracked files match `609f16e`. The protected hash audit covered
9,054 files and found zero additions, changes or missing files. The
protected tag and `main` were preserved. The working changes add no
environment contents or evidence artifacts.

## PR #20 follow-up

The UI integration builds on merge `fa69274` and uses `609f16e`
as the protection reference for tracked files outside `ui/`.
The Database tab now shows eight CRUD procedures per site and distinguishes
repository PL/SQL from Oracle deployment validity and signatures.
Site 3's booking procedures operate on its split vertical fragments.

At that delivery, the executable function was `CalculateGlobalRevenue(p_hotel_id IN NUMBER)
RETURN NUMBER`. It estimates room revenue from `BOOKING_GLOBAL` and
`STAY_DETAILS_GLOBAL`, excluding cancellations. Hotel 1 is City Hotel
and hotel 2 is Resort Hotel. The local `CalculateTotalRevenue` function
had no UI execution action.

Before invoking the fixed bound SELECT, the UI verifies the deployed
signature, validity, reviewed source hash, the site-specific global view
definitions and flags, and the expected private links and physical tables.
The checks repeat in the invocation's read-only transaction. Deployment
remains a manual Oracle administration task. See
[Oracle procedures and revenue](README.md#oracle-procedures-and-revenue).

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
