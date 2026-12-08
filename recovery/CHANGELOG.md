# Phase 2 local change record — 8 December 2026

Baseline: main at 42804a128e70de92db66e8ddbcce6430c9c17384; clean before changes. Created recovery/crime-intel-v2-phase2. No history rewrite, commits or remote push.

1. Reverified six original SHA-256 checksums against Phase 1. All matched; originals remain unchanged.
2. Added separated recovery tooling/artifacts and ignored machine-local tools, new environments, credentials, logs, database homes and backups. The historically tracked .venv remains untouched.
3. Created CPython 3.12.10 environment from project-local uv-managed Python. An initial new venv pointing at the system interpreter was not used; no old environment was deleted. Downloaded official tools and validated publisher archive digests. Runtime/test dependency locks were installed and the bootstrap rerun successfully.
4. Matched model scikit-learn 1.9.0, preserved root model hash, tested load/inference with provider credentials excluded and Python sockets blocked. Recorded NumPy/joblib deprecation. Used PyAV 18.1.1 because 18.1.0 is publisher-yanked for memory corruption.
5. Added deterministic CSV/Census reconciliation and lineage, schema, aliases, quality/missing/correction registers. Approved women-count corrections and totalCrime alias applied only to new artifacts. No arbitrary riskLevel or boundary-incompatible derived rate written.
6. Added fail-closed early exit to the original importer. Kept its historical body; never ran it for ingestion. Added atomic, parameterized, target-verified MERGE loader with unique State.name constraint and independent verifier.
7. Initialized project-local primary/test/restore Community instances using dedicated generated credentials. No production configuration changed. Initial native console lifecycle attempts did not shut down cleanly; owned initial Java processes were stopped, then stores were reopened/recovered and reverified. An attempted dirty-store dump was rejected by Neo4j and is not a usable backup.
8. Implemented a small pinned-server lifecycle controller to invoke Neo4j's graceful stop directly. Verified fresh Stopped log entry and process exit. Native dump now requires recorded clean shutdown. Explicitly disabled default anonymous Neo4j usage reporting; final instance configurations use loopback only.
9. Created a clean offline native dump, restored it into a distinct fresh restore home, and reconciled every property and uniqueness constraint. Primary data was not overwritten. Tested repeated import, invalid-input rejection, remote-target rejection, uniqueness and transaction rollback.
10. Recorded actual model, environment, graph, backup and automated-test results under artifacts/. Maintained Phase 3 debt and future temporal design as documentation only.

Only pre-existing tracked source modified: crime-intelligence-platform/graph/import_data.py (early guard and final newline). New root .gitignore and recovery/ files are additive. Frontend, original .env files, app/services and original requirements.txt are untouched.

Use README.md for rollback and lifecycle commands. Original source/model/data hashes are the preservation authority; implementation-results.json and test-results.json are the execution authority. No public deployment, new Aura instance, external database writes or paid AI calls were performed.
