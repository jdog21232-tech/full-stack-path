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
import argparse
import csv
import json
from datetime import datetime


def ms(value):
    """HAR uses -1 for 'did not happen' (for example a reused connection)."""
    return None if value is None or value < 0 else round(value, 1)


def load(path):
    with open(path, encoding="utf-8") as f:
        log = json.load(f)["log"]
    start = min(datetime.fromisoformat(e["startedDateTime"].replace("Z", "+00:00")) for e in log["entries"])
    rows = []
    for e in log["entries"]:
        t, r = e["timings"], e["response"]
        headers = {h["name"].lower(): h["value"] for h in r["headers"]}
        began = datetime.fromisoformat(e["startedDateTime"].replace("Z", "+00:00"))
        name = e["request"]["url"].split("?")[0].rstrip("/").split("/")[-1] or e["request"]["url"]
        rows.append({
            "file": name,
            "type": e.get("_resourceType", ""),
            "status": r["status"],
            "starts_at_ms": round((began - start).total_seconds() * 1000),
            "total_ms": round(e["time"], 1),
            "queued_ms": ms(t.get("blocked")),
            "dns_ms": ms(t.get("dns")),
            "connect_ms": ms(t.get("connect")),
            "tls_ms": ms(t.get("ssl")),
            "wait_ttfb_ms": ms(t.get("wait")),
            "receive_ms": ms(t.get("receive")),
            "bytes_over_network": r.get("_transferSize", 0),
            "bytes_uncompressed": r["content"].get("size", 0),
            "protocol": e["request"].get("httpVersion", ""),
            "priority": e.get("_priority", ""),
            "from_cache": e.get("_fromCache", ""),
            "cdn_cache": headers.get("cf-cache-status", ""),
            "cache_control": headers.get("cache-control", ""),
        })
    rows.sort(key=lambda x: -x["total_ms"])
    return log.get("pages", [{}])[0].get("pageTimings", {}), rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("har")
    ap.add_argument("--csv")
    a = ap.parse_args()
    timings, rows = load(a.har)
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    fmt = lambda v: "" if v is None else v
    print(f"DOMContentLoaded: {round(timings.get('onContentLoad', 0))} ms · load: {round(timings.get('onLoad', 0))} ms · "
          f"requests: {len(rows)} · over network: {sum(r['bytes_over_network'] for r in rows) / 1000:.1f} kB\n")
    print("| File | Type | Starts at | Total | Queued | DNS | Connect | Wait (TTFB) | Bytes | CDN cache | Cache-Control |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['file']} | {r['type']} | {r['starts_at_ms']} ms | {r['total_ms']} ms | {fmt(r['queued_ms'])} | {fmt(r['dns_ms'])} | "
              f"{fmt(r['connect_ms'])} | {fmt(r['wait_ttfb_ms'])} | {r['bytes_over_network']} | {r['cdn_cache'] or r['from_cache']} | {r['cache_control']} |")


if __name__ == "__main__":
    main()
