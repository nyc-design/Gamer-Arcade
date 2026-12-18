"""Report capture and encoder evidence from a single isolated guest stream, never raw journal text."""

import json
import re
import subprocess

# Use a fresh boot for this control. A later capture rebuild must not hide a previous CPU upload.
journal = subprocess.run(['journalctl', '--user', '--boot', '--unit=punktfunk-host.service', '--no-pager',
                          '--output=cat', '--quiet'], capture_output=True, text=True, errors='replace', timeout=15)
lines = re.sub(r'\x1b\[[0-9;]*m', '', journal.stdout).splitlines()
paths = set()
reports = []
for line in lines:
    if 'direct wayland capture: the compositor fills our dmabufs' in line:
        paths.add('wayland-dmabuf')
    if 'capture pipeline resolved:' in line:
        match = re.search(r'capture pipeline resolved: (dmabuf-passthrough|dmabuf-to-encoder|cuda-import|cpu)\b', line)
        paths.add(match[1] if match else 'unknown')
    if 'capture wire-pts provenance' in line:
        reports.extend(int(count) for count in re.findall(r'\bcpu_fallbacks=(\d+)\b', line))
    if re.search(r'\bcapture="?cpu\b|\bconsumer="?software\b|using CPU path|CPU capture path|'
                 r'capturing CPU frames instead|falling back to the CPU copy path|SHM download path', line):
        paths.add('cpu')

# A VA-API session can encode CPU-staged input. Never count an open session as proof of GPU capture.
result = {
    'journal_ok': journal.returncode == 0 and bool(lines),
    'capture_paths': sorted(paths),
    'vaapi_opens': sum('native VAAPI encode session open' in line for line in lines),
    'cpu_fallbacks_peak': max(reports, default=None),
    'fallback_reports': len(reports),
    # Punktfunk also increments cpu_fallbacks for frames it drops instead of mapping.
    'cpu_path_reported': 'cpu' in paths,
}
print('::result:: ' + json.dumps(result))
