# Paths-only verifier protocol

Workers write raw compiler, test, and audit output to temporary files. An
independent verifier receives only those paths plus the exact commands to rerun;
summary prose is not evidence. The verifier checks exit status, test counts,
tracked paths, authorship, and forbidden terms before accepting a handoff.

