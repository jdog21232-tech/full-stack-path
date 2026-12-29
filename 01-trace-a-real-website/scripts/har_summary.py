#!/usr/bin/env python3
"""Summarize a HAR file (a browser's network recording) into a timing table.

Usage:
    python3 har_summary.py ../data/har-no-cache.sanitized.har            # markdown table
    python3 har_summary.py ../data/har-no-cache.sanitized.har --csv out.csv

Standard library only. For each request it prints the phases the browser
reports (blocked/queued, DNS, connect, TLS, wait = time to first byte,
receive), the bytes sent over the network, and the caching headers that
explain why it was or wasn't cached.
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path


def ms(value):
    """HAR uses -1 for 'did not happen' (for example a reused connection)."""
    return None if value is None or value < 0 else round(value, 1)


def parse_started(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def request_name(url):
    return url.split("?")[0].rstrip("/").split("/")[-1] or url


def load(path):
    log = json.loads(Path(path).read_text(encoding="utf-8"))["log"]
    entries = log["entries"]
    if not entries:
        raise SystemExit(f"No entries in {path}")

    start = min(parse_started(entry["startedDateTime"]) for entry in entries)
    rows = []
    for entry in entries:
        timings = entry["timings"]
        response = entry["response"]
        headers = {header["name"].lower(): header["value"] for header in response["headers"]}
        began = parse_started(entry["startedDateTime"])
        url = entry["request"]["url"]
        rows.append({
            "file": request_name(url),
            "type": entry.get("_resourceType", ""),
            "status": response["status"],
            "starts_at_ms": round((began - start).total_seconds() * 1000),
            "total_ms": round(entry["time"], 1),
            "queued_ms": ms(timings.get("blocked")),
            "dns_ms": ms(timings.get("dns")),
            "connect_ms": ms(timings.get("connect")),
            "tls_ms": ms(timings.get("ssl")),
            "wait_ttfb_ms": ms(timings.get("wait")),
            "receive_ms": ms(timings.get("receive")),
            "bytes_over_network": response.get("_transferSize", 0),
            "bytes_uncompressed": response["content"].get("size", 0),
            "protocol": entry["request"].get("httpVersion", ""),
            "priority": entry.get("_priority", ""),
            "from_cache": entry.get("_fromCache", ""),
            "cdn_cache": headers.get("cf-cache-status", ""),
            "cache_control": headers.get("cache-control", ""),
        })
    rows.sort(key=lambda row: -row["total_ms"])
    pages = log.get("pages") or [{}]
    return pages[0].get("pageTimings", {}), rows


def format_cell(value):
    return "" if value is None else value


def write_csv(path, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def print_markdown(timings, rows):
    network_kb = sum(row["bytes_over_network"] for row in rows) / 1000
    print(
        f"DOMContentLoaded: {round(timings.get('onContentLoad', 0))} ms · "
        f"load: {round(timings.get('onLoad', 0))} ms · "
        f"requests: {len(rows)} · over network: {network_kb:.1f} kB\n"
    )
    print("| File | Type | Starts at | Total | Queued | DNS | Connect | Wait (TTFB) | Bytes | CDN cache | Cache-Control |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for row in rows:
        cache = row["cdn_cache"] or row["from_cache"]
        print(
            f"| {row['file']} | {row['type']} | {row['starts_at_ms']} ms | {row['total_ms']} ms | "
            f"{format_cell(row['queued_ms'])} | {format_cell(row['dns_ms'])} | "
            f"{format_cell(row['connect_ms'])} | {format_cell(row['wait_ttfb_ms'])} | "
            f"{row['bytes_over_network']} | {cache} | {row['cache_control']} |"
        )


def main():
    parser = argparse.ArgumentParser(description="Summarize a HAR file into a timing table.")
    parser.add_argument("har", help="path to a HAR file")
    parser.add_argument("--csv", help="optional CSV output path")
    args = parser.parse_args()
    timings, rows = load(args.har)
    if args.csv:
        write_csv(args.csv, rows)
    print_markdown(timings, rows)


if __name__ == "__main__":
    main()
