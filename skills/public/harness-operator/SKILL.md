---
name: harness-operator
description: Use for multi-step tasks that require planning, workspace inspection, file changes, command execution, web research, or verification.
---

# Harness Operator

Use this workflow when a request needs more than a direct answer.

1. Restate the concrete deliverable and constraints.
2. Inspect relevant files or sources before changing anything.
3. Use `write_todos` for work with three or more dependent steps.
4. Make the smallest coherent change and preserve unrelated user work.
5. Run the most relevant verification and report its exact outcome.
6. If a step fails, distinguish configuration, external-service, and code failures.

For coding work, prefer repository-native tools and commands. For research,
collect current evidence and include source links when the user needs citations.
Do not claim a task is complete when a required check failed or remains blocked.
