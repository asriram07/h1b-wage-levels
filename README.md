# H-1B wage levels, 2026-27 vs. Feb 9, 2027 (estimated)

Static site in `docs/` (served by GitHub Pages). Pick a wage area and job to see the current OFLC
levels next to estimated levels under DOL's rule effective Feb 9, 2027.

The 2027 figures are estimates, not official DOL wage determinations.

Rebuild the data (needs pandas and openpyxl):

    python -I tools/build.py <OFLC_Wages_2026-27 dir> <oesm25ma dir> docs <counties-10m.json from us-atlas@3.0.1>

Sources: OFLC Wage Year 2026-27 export; BLS OEWS May 2025 (MSA and nonmetro files).
