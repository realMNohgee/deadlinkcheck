#!/usr/bin/env python3
"""deadlinkcheck — Find broken links in markdown files using only Python stdlib."""

import argparse
import concurrent.futures
import http.client
import json
import re
import sys
import urllib.parse
from pathlib import Path

LINK_RE = re.compile(r'\[([^\]]*)\]\(([^)]+)\)')
BARE_URL_RE = re.compile(r'(?<![(\[])https?://[^\s<>"\')\]]+')
HTTP_URL_RE = re.compile(r'^https?://', re.IGNORECASE)

TIMEOUT_DEFAULT = 10
MAX_CONCURRENT_DEFAULT = 5


def extract_links(text: str) -> list[tuple[str, str, str]]:
    """Extract URLs from markdown links and bare URLs.
    Returns list of (url, title, context) tuples.
    """
    results = []
    for m in LINK_RE.finditer(text):
        url = m.group(2).strip()
        if HTTP_URL_RE.match(url):
            results.append((url, m.group(1), "markdown-link"))
    for m in BARE_URL_RE.finditer(text):
        url = m.group(0).strip()
        if HTTP_URL_RE.match(url) and not any(r[0] == url for r in results):
            results.append((url, "", "bare-url"))
    return results


def check_url(url: str, timeout: int) -> dict:
    """Check a single URL via HTTP HEAD, following redirects.
    Returns dict with status info.
    """
    result = {"url": url, "status_code": None, "ok": False, "error": None, "redirects": 0}
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or ""
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query

    current_url = url
    max_redirects = 10

    try:
        for _ in range(max_redirects + 1):
            parsed = urllib.parse.urlparse(current_url)
            host = parsed.hostname or ""
            path = parsed.path or "/"
            if parsed.query:
                path += "?" + parsed.query

            if parsed.scheme == "https":
                conn = http.client.HTTPSConnection(host, timeout=timeout)
            else:
                conn = http.client.HTTPConnection(host, timeout=timeout)

            try:
                conn.request("HEAD", path, headers={"User-Agent": "deadlinkcheck/1.0"})
                resp = conn.getresponse()
                status = resp.status
                result["status_code"] = status

                if status in (301, 302, 303, 307, 308):
                    location = resp.getheader("Location")
                    if location:
                        current_url = urllib.parse.urljoin(current_url, location)
                        result["redirects"] += 1
                        conn.close()
                        continue

                result["ok"] = 200 <= status < 400
                conn.close()
                return result
            except Exception:
                conn.close()
                raise

        result["error"] = "Too many redirects"
        return result
    except Exception as e:
        result["error"] = str(e)
        return result


def find_md_files(directory: str) -> list[Path]:
    """Recursively find all .md files in directory."""
    p = Path(directory).resolve()
    if not p.is_dir():
        print(f"Error: '{directory}' is not a directory", file=sys.stderr)
        sys.exit(1)
    return sorted(p.rglob("*.md"))


def scan_directory(directory: str, timeout: int, max_concurrent: int, fmt: str) -> None:
    """Scan all .md files in a directory for broken links."""
    md_files = find_md_files(directory)
    if not md_files:
        print(f"No .md files found in {directory}")
        return

    # Collect all links
    all_links: list[dict] = []
    for fpath in md_files:
        try:
            text = fpath.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            for url, title, kind in extract_links(line):
                all_links.append({
                    "file": str(fpath), "line": lineno,
                    "url": url, "title": title, "kind": kind,
                })

    if not all_links:
        print("No HTTP links found.")
        return

    # Deduplicate URLs for checking
    unique_urls = list({l["url"]: l for l in all_links}.values())

    # Check URLs concurrently
    results_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_concurrent) as pool:
        futures = {pool.submit(check_url, u["url"], timeout): u["url"] for u in unique_urls}
        for future in concurrent.futures.as_completed(futures):
            url = futures[future]
            try:
                results_map[url] = future.result()
            except Exception as e:
                results_map[url] = {"url": url, "status_code": None, "ok": False, "error": str(e)}

    broken = []
    ok = []
    for link in all_links:
        r = results_map.get(link["url"], {})
        entry = {**link, "status_code": r.get("status_code"), "error": r.get("error")}
        if r.get("ok"):
            ok.append(entry)
        else:
            broken.append(entry)

    if fmt == "json":
        print(json.dumps({"broken": broken, "ok_count": len(ok), "broken_count": len(broken)}, indent=2))
        return

    # Text output
    if broken:
        print(f"\n=== Broken Links ({len(broken)}) ===\n")
        for b in broken:
            status = b["status_code"] or b["error"] or "unknown"
            print(f"  {b['file']}:{b['line']}  [{status}]  {b['url']}")
    else:
        print("\nNo broken links found!")

    print(f"\nChecked {len(all_links)} links: {len(ok)} OK, {len(broken)} broken")


def check_single_url(url: str, timeout: int, fmt: str) -> None:
    """Check a single URL."""
    result = check_url(url, timeout)
    if fmt == "json":
        print(json.dumps(result, indent=2))
    else:
        status = result["status_code"] or "ERROR"
        if result["ok"]:
            print(f"✓ {url} — {status} (OK)")
        else:
            err = result["error"] or f"HTTP {status}"
            print(f"✗ {url} — {err}")


def main() -> None:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--format", choices=["text", "json"], default="text",
                        help="Output format (default: text)")

    parser = argparse.ArgumentParser(
        description="deadlinkcheck — Find broken links in markdown files",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # scan
    p_scan = sub.add_parser("scan", parents=[common],
                             help="Scan a directory of markdown files for broken links")
    p_scan.add_argument("directory", help="Directory to scan")
    p_scan.add_argument("--timeout", type=int, default=TIMEOUT_DEFAULT,
                        help=f"Request timeout in seconds (default: {TIMEOUT_DEFAULT})")
    p_scan.add_argument("--max-concurrent", type=int, default=MAX_CONCURRENT_DEFAULT,
                        help=f"Max concurrent requests (default: {MAX_CONCURRENT_DEFAULT})")

    # check
    p_check = sub.add_parser("check", parents=[common],
                              help="Check a single URL")
    p_check.add_argument("url", help="URL to check")
    p_check.add_argument("--timeout", type=int, default=TIMEOUT_DEFAULT,
                         help=f"Request timeout in seconds (default: {TIMEOUT_DEFAULT})")

    args = parser.parse_args()

    if args.cmd == "scan":
        scan_directory(args.directory, args.timeout, args.max_concurrent, args.format)
    elif args.cmd == "check":
        check_single_url(args.url, args.timeout, args.format)


if __name__ == "__main__":
    main()
