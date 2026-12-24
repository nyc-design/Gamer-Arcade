"""Account for local Docker builds and retire disposable Gamer artifacts."""

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from host_storage import measure, trial


LABEL = 'io.gamer.disposable'
BUILDER = 'gamer-trials'
AGE = timedelta(days=7)


def output(*args):
    return subprocess.check_output(args, text=True, timeout=30).strip()


def memory():
    """Report Docker capacity separately from resident memory. Never treat RSS as Mac physical footprint."""
    report = {'docker_capacity_bytes': int(output('docker', 'info', '--format', '{{.MemTotal}}'))}
    if sys.platform == 'darwin':
        handles = output('lsof', '-nP', '-c', 'com.apple.Virt', '-Fpn')
        owners = set()
        for line in handles.splitlines():
            if line.startswith('p'):
                pid = int(line[1:])
            if line.startswith('n') and line.endswith('/Docker.raw'):
                owners.add(pid)
        if len(owners) != 1:
            raise RuntimeError('Cannot identify one Docker.raw owner.')
        summary = output('vmmap', '-summary', str(owners.pop()))
        match = re.search(r'^\s*Physical footprint:[ \t]*([^\n]+)', summary, re.MULTILINE)
        if not match:
            raise RuntimeError('Docker VM physical footprint is unavailable.')
        report['docker_vm_physical_footprint'] = match[1].strip()
    elif sys.platform == 'win32':
        report['shared_wsl_working_set_bytes'] = int(output(
            'powershell', '-NoProfile', '-Command',
            '(Get-Process -Name vmmemWSL -ErrorAction Stop | Measure-Object WorkingSet64 -Sum).Sum'))
    else:
        report['dockerd_rss_kib'] = sum(map(int, output('ps', '-C', 'dockerd', '-o', 'rss=').split()))
    return report


def disposable(kind):
    """Yield old, explicitly labelled images or stopped compiler containers of the specified kind."""
    role = 'image' if kind == 'image' else 'compiler'
    filters = ['--filter', f'label={LABEL}={role}']
    if kind == 'container':
        filters += ['--filter', 'status=exited']
    ids = output('docker', kind, 'ls', '-q', '--no-trunc', *filters).splitlines()
    cutoff = datetime.now(timezone.utc) - AGE
    for identifier in sorted(set(ids)):
        item, = json.loads(output('docker', kind, 'inspect', identifier))
        if (item['Config'].get('Labels') or {}).get(LABEL) != role:
            continue
        if kind == 'image':
            tags = item.get('RepoTags') or []
            if len(tags) != 1 or not re.fullmatch(r'gamer-image:trial-[0-9a-f]{7,40}', tags[0]):
                continue
            timestamp = item['Created']
        else:
            if item['State']['Status'] != 'exited' or not item['Name'].startswith('/gamer-compiler-'):
                continue
            timestamp = item['State']['FinishedAt']
        timestamp = re.sub(r'\.\d+Z$', 'Z', timestamp)
        if datetime.fromisoformat(timestamp.replace('Z', '+00:00')) < cutoff:
            yield ['docker', kind, 'rm', identifier]


def cache_commands():
    """Select only old reclaimable private records from the dedicated Gamer builder."""
    builders = output('docker', 'buildx', 'ls', '--format', '{{json .}}')
    if not any(row['Name'] == BUILDER and row['Driver'] == 'docker-container'
               for row in map(json.loads, builders.splitlines())):
        raise RuntimeError('No dedicated gamer-trials builder. Do not prune a shared builder.')
    filters = ['--builder', BUILDER, '--filter', 'until=168h']
    records = output('docker', 'buildx', 'du', *filters, '--format', 'json')
    for item in map(json.loads, records.splitlines()):
        if (item.get('Shared') is False and item.get('Reclaimable') is True
                and re.fullmatch('[a-z0-9]+', item['ID'])):
            yield ['docker', 'buildx', 'prune', *filters, '--filter', 'id=' + item['ID'], '--force']


# IMPLEMENTED: maintain
def maintain(options):
    """Run the requested build or retention action using the command line options."""
    # Measure the volume holding Docker data, not the checkout by default.
    volume = options.volume.resolve(strict=True)
    if not volume.is_dir():
        raise ValueError('Supply a directory on the Docker data volume.')
    endpoint = None if os.environ.get('DOCKER_CONTEXT') else os.environ.get('DOCKER_HOST')
    endpoint = endpoint or output('docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}')
    if not endpoint.startswith(('unix://', 'npipe://')):
        raise RuntimeError('Host accounting requires a local Docker engine.')
    if options.action == 'memory':
        print(json.dumps(memory()))
        return 0
    try:
        if options.action == 'run':
            with measure(volume, 'local build'):
                return subprocess.call(options.command)
        # Only explicitly disposable Gamer artifacts qualify for removal. Preview the selection unless the operator opts in.
        if options.action == 'retire':
            commands = [*disposable('container'), *disposable('image')]
            if options.cache:
                commands.extend(cache_commands())
            if not commands:
                print('No eligible Gamer artifacts.')
                return 0
            with measure(volume, 'build retention', cleanup=options.apply):
                for command in commands:
                    print(' '.join(command), flush=True)
                    if options.apply:
                        subprocess.run(command, check=True)
        return 0
    finally:
        # Report memory after failures too. Never restart Docker or change its limit.
        try:
            print(json.dumps(memory()), file=sys.stderr)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            print(f'Docker memory check unavailable: {error}', file=sys.stderr)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--volume', type=Path, required=True, help='Directory on the local Docker data volume.')
    actions = parser.add_subparsers(dest='action', required=True)
    actions.add_parser('memory')
    run = actions.add_parser('run')
    run.add_argument('command', nargs=argparse.REMAINDER)
    retire = actions.add_parser('retire')
    retire.add_argument('--cache', action='store_true', help='Include private gamer-trials cache records.')
    retire.add_argument('--apply', action='store_true', help='Remove eligible artifacts instead of previewing.')
    options = parser.parse_args()
    if options.action == 'run' and not options.command:
        parser.error('Supply a build command.')
    if options.action != 'run':
        sys.exit(maintain(options))
    with trial(options.volume, 'local build'):
        status = maintain(options)
        if status:
            sys.exit(status)
