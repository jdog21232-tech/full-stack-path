# Project 1 — Trace a real website

**Site traced:** [justgreentechnology.com](https://justgreentechnology.com) (my own business site)
**Date:** December 2026 · **Result:** Lighthouse mobile 100 / 96 / 100 / 100 → **100 / 100 / 100 / 100** after one fix · **Tools:** Chrome DevTools (Network panel + HAR export), DNS lookups, PageSpeed Insights / Lighthouse 13.9

> **In one line:** I followed one page load of my own site from the DNS lookup to the last font file, timed every step, and found where the time actually goes.

## What happens when you type the address

| Step | What I found | Time (no cache) |
|---|---|---|
| 1. DNS | Name servers are Google Cloud DNS (`ns-cloud-d1…d4.googledomains.com`). The A record points to `216.24.57.1`, which is Render's network. | 45 ms |
| 2. Connect + TLS | HTTPS over **HTTP/3**. The TLS handshake was 13.6 ms of a 59 ms connect. | 59 ms |
| 3. Server wait (TTFB) | The request goes through Cloudflare (`cf-ray …-OMA`, the Omaha edge) to Render, where a Python `BaseHTTP` server answers. | 101 ms |
| 4. HTML download | 4.8 kB over the wire, 13.1 kB uncompressed (brotli). | under 10 ms |
| 5. CSS, JS and images | 11 files requested at about 185 ms. Three low-priority files waited about 172 ms in the queue before they started. | 150–285 ms |
| 6. Fonts | Two fonts (Inter 48.7 kB, JetBrains Mono 40.7 kB) are the heaviest files and are found last, at about 355 ms. | 130 ms |
| **Page ready** | DOMContentLoaded **472 ms**, load **509 ms**; 15 requests, about 153 kB. | |

With a warm browser cache, the same page needed only the HTML from the network: **4.7 kB, DOMContentLoaded 137 ms, load 162 ms**, about 3.4× faster.

## Lighthouse baseline (mobile, emulated Moto G Power, Slow 4G)

| Performance | Accessibility | Best Practices | SEO |
|---|---|---|---|
| **100** | **96** | **100** | **100** |

FCP 0.9 s · LCP 1.3 s · TBT 0 ms · CLS 0.008 · Speed Index 1.0 s

What Lighthouse flagged:
- **Accessibility:** the "Cookie details" link in the cookie banner is shown only by its color (no underline).
- **Cache lifetimes:** CSS and JS are cached for only 10 minutes, so about 47 KiB is downloaded again on repeat visits.
- **Render-blocking CSS:** about 100 ms that could be saved.
- **Security (unscored):** no Content-Security-Policy header.

## The 3 things I found and would fix

1. **The CDN isn't caching anything.** Every file shows `cf-cache-status: DYNAMIC`, so each request goes all the way to the origin (100–140 ms of server wait per file). Caching static files at the edge, with long cache times and versioned filenames, should cut that to roughly 10–30 ms.
2. **The fonts are found too late.** The browser doesn't see the two fonts until the CSS has loaded. Preloading them in the `<head>` lets them start at the same time as the CSS, about 170 ms sooner. See [`fix/font-preload.html`](fix/font-preload.html).
3. **Harden the server.** Python's `BaseHTTP` is a development server. A production server (or a Render Static Site) is better, and a Content-Security-Policy header should be added alongside the HSTS, nosniff and X-Frame-Options headers the site already sends.

## Stretch goal — one fix, before and after

**The fix:** underline the cookie-banner link so it doesn't rely on color alone ([`fix/cookie-link-underline.css`](fix/cookie-link-underline.css)).

| | Accessibility | Performance |
|---|---|---|
| Before (Dec 23, 2026, 18:00 UTC) | 96 | 100 |
| After (Dec 23, 2026, 21:12 UTC) | **100** | 100 |

The change was one CSS property, `text-decoration: underline`, on `.jg-cookie__txt a` in `/static/jg-shell.css`. The site's global `a { text-decoration: none; }` rule had removed the underline; the old rule only set an underline offset, so nothing showed. After it deployed, the "Links rely on color" audit passed and the mobile scores went to **100 / 100 / 100 / 100**. Performance stayed the same (FCP 0.9 s, LCP 1.3 s, TBT 0 ms, CLS 0.007, SI 1.0 s), as expected for a style-only change.

Lesson learned: my first deploy didn't reach the live site. I caught it by opening the live CSS file and checking it, not by assuming the deploy had worked.

![Before](screenshots/lighthouse-mobile-before-fix.jpg) ![After](screenshots/lighthouse-mobile-after-fix.jpg)

## Explained for a non-technical person

When you type my website's address, your phone first asks a directory where the site lives, and that lookup takes about a twentieth of a second. It then opens a secure, encrypted line to the server and asks for the page, and the page is ready in about half a second. Most of that time isn't spent downloading; it's spent waiting for the server to answer each file one by one, because the delivery network in front of my site isn't keeping copies close to visitors. Google's own speed test still scores the site 100 out of 100 for performance on a phone, so it's already fast, and visitors who come back load it about three times faster. The fixes I found are small: keep copies of the files closer to visitors, start loading the fonts sooner, and underline one link so people with low vision can see it. I made that last fix, and Google's test now scores the site 100 out of 100 in all four categories.

## What was hardest

Reading the timing waterfall correctly. Three files looked slow (about 280 ms), but most of that was "blocked", which is the browser choosing to wait on low-priority files, not the server being slow. Separating queue time from server wait changed which fix mattered most.

## Files

| Path | What it is |
|---|---|
| `data/har-no-cache.sanitized.har` | Network recording with the cache disabled. Response bodies and cookies were removed, and an extension ID was masked. |
| `data/har-cached.sanitized.har` | The same, on a repeat visit. |
| `data/timings-*.csv` | Per-request timing tables made by the script. |
| `scripts/har_summary.py` | Turns any HAR file into a timing table (Python standard library only). |
| `screenshots/` | DNS checks, DevTools Network panels, Lighthouse results. |
| `fix/` | The two fixes as copy-paste snippets. |

Reproduce the tables:

```bash
cd scripts
python3 har_summary.py ../data/har-no-cache.sanitized.har --csv ../data/timings-no-cache.csv
```
