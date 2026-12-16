# /// script
# requires-python = ">=3.11"
# ///
"""Summarize Dolphin's own frame intervals in milliseconds, not video packets or vblank ticks."""

import json
import math
from pathlib import Path
import statistics
import sys

profile = Path(sys.argv[1])
warmup, duration = map(float, sys.argv[2:])
elapsed = 0.0
intervals = []
log = profile / 'Logs/render_times.txt'
if log.is_file():
    for line in log.read_text().splitlines():
        if elapsed >= warmup + duration:
            break
        milliseconds = float(line)
        if not math.isfinite(milliseconds) or milliseconds < 0:
            sys.exit('Invalid frame interval')
        if elapsed >= warmup:
            intervals.append(milliseconds)
        elapsed += milliseconds / 1000

result = {'status': 'insufficient frames'}
if elapsed >= warmup + duration and len(intervals) >= 20 and sum(intervals) > 0:
    result = dict(status='measured', app_fps=round(1000 / statistics.mean(intervals), 2),
                  frame_ms_p50=round(statistics.median(intervals), 3),
                  frame_ms_p95=round(statistics.quantiles(intervals, n=100, method='inclusive')[94], 3))
print('::result:: ' + json.dumps(result))
