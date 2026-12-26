# Security Policy

## Local-Only Execution Guarantee
`ctxflame` is designed as a 100% local static analyzer:
- It makes **zero outbound network connections**.
- It never executes shell commands or MCP servers discovered during scanning.
- It skips files larger than 2 MiB to prevent memory exhaustion on binary blobs.

## Reporting a Vulnerability
If you discover a security bug (such as an XSS vector in the generated HTML flamegraph or a ReDoS issue in a static rule), please open a private security advisory on GitHub or email the maintainers with a minimal reproduction.
