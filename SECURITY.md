# Security policy

## Reporting a vulnerability

Please do **not** open a public issue for security problems.

Use GitHub's private reporting: go to the **Security** tab of this repository and choose **Report a vulnerability**.

Include what you found, steps to reproduce, and the impact you expect. We aim to acknowledge reports within a few days.

## Scope

Of particular interest:

- Cross-workspace data access
- Prompt injection that changes system behavior or leaks data
- Execution of uploaded content
- Leaked secrets or provider keys
- Bypass of source-version or permission filters

## Supported versions

The project is in early development. Only the `main` branch is supported.

## Handling secrets

Never commit keys, tokens or credentials, including in tests and fixtures. Only `.env.example` is tracked.