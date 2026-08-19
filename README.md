# deadlinkcheck 🏷️
![CI](https://github.com/realMNohgee/deadlinkcheck/actions/workflows/ci.yml/badge.svg) ![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg) ![License](https://img.shields.io/badge/license-MIT-blue.svg)

**Find broken links in markdown files.** Zero dependencies, pure Python stdlib.

Crawls `.md` files in a directory, extracts URLs from markdown links and bare URLs, and checks each with HTTP HEAD requests. Reports broken links with exact file path and line number so you can fix them fast.

> Part of the **Trust & Reliability Layer for Agentic AI** — provenance, economics, truth, and interop tools for people building on agentic models.

## Why it exists

Documentation rot is real. Links break silently in READMEs, docs, and wikis. `deadlinkcheck` gives you a fast, dependency-free way to audit all your markdown links before shipping or during CI.

## One tool, many domains

| Domain | What deadlinkcheck does |
|---|---|
| 🏷️ **Documentation** | Validates all links in project docs |
| 🏷️ **CI/CD** | Catches broken links in pre-commit or CI pipelines |
| 🏷️ **Content** | Audits markdown-heavy static sites and wikis |

## Install
```bash
git clone git@github.com:realMNohgee/deadlinkcheck.git
cd deadlinkcheck
python3 deadlinkcheck.py --help
```

## Quick start
```bash
# Check a single URL
python3 deadlinkcheck.py check https://example.com

# Scan a directory of .md files
python3 deadlinkcheck.py scan ./docs --timeout 5 --max-concurrent 10

# JSON output
python3 deadlinkcheck.py scan ./docs --format json
```

```
✗ https://httpbin.org/status/404 — HTTP 404

=== Broken Links (1) ===

  README.md:42  [404]  https://example.com/dead-link
```

## License

MIT — see [LICENSE](LICENSE).

---

🧰 **[Tool on Hermtica Marketplace](https://hermtica.com/marketplace)** — the open, agent-agnostic marketplace for AI agent tools.
