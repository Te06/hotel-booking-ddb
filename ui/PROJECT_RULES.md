# Project rules

Work on feat/ui. The accepted core is 7525c924eb09f959ec75f77a74cb8418eed76e72.
Keep all additions in ui and preserve the baseline, ignored evidence, local
configuration, main, and the acceptance tag. Use the core planner, execution,
Oracle, and network interfaces. Keep analysis offline and Oracle reads
read-only. Run reviewed local write procedures only against reserved,
verified demo records. A human must explicitly commit the pending transaction
or confirm the exact cleanup targets before a cleanup commit. Roll back failed
and expired transactions. Never adopt a record based on its ID alone.
Autonomous testing must never perform Oracle writes. Suppress private
connection details and use the configured credential environment variables.
Never treat a missing connection or measurement as success. Keep verified-key
vertical elimination disabled unless its authoritative key snapshot can also
be guaranteed for the associated execution.
