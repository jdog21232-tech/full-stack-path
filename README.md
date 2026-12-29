# Full Stack Path: learning in public

I'm teaching myself full-stack development, one real project at a time.
Each folder is a project with its data, code, and a short write-up.

| # | Project | What I did |
|---|---|---|
| 01 | [Trace a real website](01-trace-a-real-website/) | Traced one page load of my own site, justgreentechnology.com, from DNS to the last font: 509 ms to load, 3 fixes found; shipped one and took Lighthouse mobile from 100/96/100/100 to 100/100/100/100. |

The trainer app I'm learning with is in [`app/`](app/).

**Curriculum sources:** developer-roadmap, system-design-primer, coding-interview-university,
free-for-dev and public-apis. This repo has none of their content.

## How this repo was written

I did Project 1, the trace of justgreentechnology.com, myself with help from Claude. The case study in [`01-trace-a-real-website/`](01-trace-a-real-website/) keeps my own voice, measurements, screenshots, and results.

The trainer in [`app/`](app/) was written with AI using Claude. It started as a Claude artifact on claude.ai. That includes `app/index.html`, its questions, and the short notes in `app/README.md`.

This cleanup pull request added the scan script, the GitHub Actions workflow, and these README notes with Grok.

## Checks

`python3 scripts/scan_sensitive.py` fails if the tree contains local home paths, Tailscale hostnames, known internal machine names, private or CGNAT addresses, personal contact details, secrets, chat-log or transcript files, internal-note phrases, or unsanitized network-capture fields. GitHub Actions runs the same scan on pushes and pull requests.

Reviewed by Grok, December 28, 2026
