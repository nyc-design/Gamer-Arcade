"""Check the storage candidate in a private gamer-build directory, never the user's live arcade."""

import argparse
import csv
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import time
import tempfile
import unicodedata
import urllib.request
from collections import Counter
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from pathlib import Path

TESTING = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTING))
from host_storage import MIN_FREE, measure
FIELDS = (TESTING / 'results.csv').read_text().strip().split(',')
WINDOWS = sys.platform == 'win32'
MAC = sys.platform == 'darwin'
BUILD = Path.home() / 'gamer-build'
ROOT = BUILD / 'matrix-tree'
BASE = BUILD / 'baseline-21'
# Keep the storage2 image and runtime pins while testing verified upgrades and interrupted boots.
CANDIDATE = '21-upgrades2'
PROCEDURE_DIGEST = '01af1b4d97415af5aead7788809c4628f24d3b6c5cac3a53f6e9e8c45124c197'
TARGETS = json.loads((TESTING / '21-storage2.json').read_text())['targets']
DEFAULT_RUNTIME = BUILD / 'runtimes' / TARGETS['windows-x86_64']['runtime']['version'] if WINDOWS else BASE / 'runtime'
RUNTIME = Path(os.environ.get('GAMER_TEST_RUNTIME_DIR', DEFAULT_RUNTIME)).resolve()
SOURCE = TESTING.parent
STATE = BASE / 'matrix-state'
MIN_FREE_GIB = MIN_FREE // 2**30
SPACE_WARNING = f'need at least {MIN_FREE_GIB} GiB free on the guest state volume'
DOLPHIN_DIR = BUILD / 'native/Dolphin-2609b'
NATIVE_DOLPHIN = Path(os.environ.get('MATRIX_DOLPHIN', DOLPHIN_DIR / 'Dolphin.app/Contents/MacOS/Dolphin' if MAC else
                                    DOLPHIN_DIR / 'Dolphin-x64/Dolphin.exe' if WINDOWS else '/usr/bin/dolphin-emu'))
# Pin the native executable and Linux AppImage separately. A filename alone does not identify a build.
DOLPHIN_HASHES = {
    'darwin-arm64': {'native': 'a06846482064e354eec8cd94fbaaef435feaa9cc65ac2f6aff6ca62c3a97da72',
                     'gamer': '2cab10ca69276370fc3744cf1409fa9f038ee6014f1d482009f22dd67a97c3be'},
    'windows-x86_64': {'native': '7d686bbe88539a0373ec2f0c29d6a810263ecd23a06ace89df9ed02101f3a2a2',
                       'gamer': '13e43bef88014e87611ac972420ba8ad1a9d5c64a4ff1eb9693a73a66fec8022'},
}
FRAME_READER = Path(__file__).with_name('dolphin.py')
STEAM_CHECK = Path(__file__).with_name('steamcmd.py')
CONSOLE_SETUP = Path(__file__).with_name('console_setup.py')
TOOLS = Path.home() / 'gamer-shader-test'
APP = BASE / 'source/agent/target/package/dmg/Gamer Arcade.app/Contents/MacOS'
AGENT = BASE / 'agent/gamer-arcade-agent-windows-x86_64.exe' if WINDOWS else APP / 'gamer-arcade-agent'
UV = TOOLS / 'arcade-tools/uv.exe' if WINDOWS else APP / 'uv'
PROBE = TOOLS / 'winq/pfprobe/punktfunk-probe.exe' if WINDOWS else BUILD / 'punktfunk/target/release/punktfunk-probe'
BACKEND = 'http://127.0.0.1:18780'
SESSION = 'matrix21'
MOUNT = f'/var/lib/gamer/sessions/{SESSION}/mount/'
FIRMWARE = 'Firmware/Switch Firmware and Keys/'
SWITCH = [FIRMWARE + 'Keys-23.5.0/' + name for name in ('prod.keys', 'title.keys')]
STEAM_APP_ID = '1042550'
STEAM_EXECUTABLE = 'app_digister/Digimon Story CS.exe'
STEAM_LIBRARIES = {
    'glibc.pkg.tar.zst': 'ab5dd83028d075aa3ea0a03eab1f01121aaf77d1f7e4b606d7cc6c9dab5aa963',
    'gcc.pkg.tar.zst': '21fde8d5c5fda174b0277515fb6e49a450763a9c8a05f1956f719779e459465a',
}
STEAM_TOOLS = {'steamcmd_linux.tar.gz': 'cebf0046bfd08cf45da6bc094ae47aa39ebf4155e5ede41373b579b8f1071e7c', **STEAM_LIBRARIES}
STEAM_CLIENT = {'bootstraplinux_ubuntu12_32.tar.xz': 'fba17e3c7550bfcd35bc7f60e04a0f7ba4dad21ce8c8a5704d257c37ce1c9c36', **STEAM_LIBRARIES}
STEAM_CONTROLS = {'steamcmd': STEAM_TOOLS, 'steam-libs': STEAM_CLIENT}
DUAL = ('vulkan', 'opengl')
BLUE = 'Pokemon - Blue Version (USA, Europe) (SGB Enhanced).gb'
PLATINUM = 'Pokemon - Platinum Version (USA).nds'
STADIUM = 'Pokemon Stadium (USA) (Rev 2).z64'
# These are test fixtures, not platform routing rules. Require an exact base game, never DLC.
CASES = {
    'sameboy': ('E01', BLUE), 'mgba': ('E02', 'Pokemon - Ruby Version (USA, Europe).gba'),
    'mupen64plus': ('E03', STADIUM), 'dolphin': ('E04', 'Pokemon Colosseum (USA).iso'),
    'cemu': ('E05', 'POKKÉN TOURNAMENT (USA) (v64).wua'), 'melonds': ('E06', PLATINUM),
    'desmume': ('E07', PLATINUM), 'azahar': ('E08', 'Pokemon X (USA) (En,Ja,Fr,De,Es,It,Ko).3ds'),
    'citra': ('E09', 'Pokemon X (USA) (En,Ja,Fr,De,Es,It,Ko).3ds'),
    'eden': ('E10', 'Pokemon Legends Z-A.nsp'), 'ryujinx': ('E11', 'Pokemon Legends Z-A.nsp'),
    'duckstation': ('E12', 'Digimon World (USA).cue'), 'pcsx2': ('E13', 'Digimon World 4 (USA).iso'),
    'rpcs3': ('E14', 'Digimon All-Star Rumble (USA) (En,Fr,Es,Pt).iso'),
    'ppsspp': ('E15', 'Digimon Adventure (Japan).iso'), 'vita3k': ('E16', 'Digimon Cyber Sleuth for Vita/PCSE00755/eboot.bin'),
    'flycast': ('E17', 'Sonic Adventure.cdi'), 'ares': ('E18', STADIUM),
    'retroarch': ('E19', BLUE), 'retroarch32': ('E19', BLUE),
    'steam': ('G01', ''), 'repack': ('G02', ''), 'control': ('P01', ''),
}
# Keep opt-in builds out of the default runs and give each its own checkpoint identity.
ALL_CASES = {**CASES, 'mgba-dev': CASES['mgba']}
GUEST_GL_FIXTURES = {'mgba-dev'}
FAST = {'control': DUAL, 'dolphin': DUAL, 'eden': ('vulkan',), 'azahar': ('opengl',)}
SINGLE = {'sameboy': 'opengl', 'mgba': 'opengl', 'mgba-dev': 'opengl', 'melonds': 'opengl', 'ares': 'opengl', 'ryujinx': 'vulkan',
          'mupen64plus': 'opengl', 'desmume': 'opengl'}
EDEN_HASHES = {
    'aarch64': '39cf550de230dd9c5d3a3098e7d91cd62bb0b0b933dddfc30f83525f6cd16718',
    'amd64': '8de81388d027f34e97f870639869a52d9b211fbd00827a5fa610d3f746e81650',
}
# The Vita3K continuous filenames are reused. These digests identify the 7546104e builds.
ARM64_FIXTURES = {
    'rpcs3': ('rpcs3-v0.0.44-20769-33afa21f_linux_aarch64.AppImage', '1d964746b8cebf4781341c9d3a9d62970312805b5226d39a7c10a1f14a59de8c'),
    'vita3k': ('Vita3K-7546104e-aarch64.AppImage', '2267f683e184b9716faf66cab80f4ca37142d30f6752ef5e732039de131c9730'),
    'cemu': ('Cemu_Nightly-2a7f632d2-anylinux-aarch64.AppImage', 'eccc91ffc8df773ccb5f55a8aa72cc0c15b618d9c44ba9ffb62693e6026c7a27'),
    'mgba': ('mGBA-0.10.5-appimage-arm64.appimage', 'de3cbf437be1d5324c3853baba0dafea3311322a23829355d583308947e058e8'),
    'mgba-dev': ('mGBA-0.11-9234-d1ffd5840-arm64.appimage', '4219046c1eb6654d0aeb0b5ed47f86ace6add62db8dbb8e69ccc81038d160ab2'),
}
MUPEN_BUNDLE = 'mupen64plus-bundle-linux64-2.6.0'
AMD64_FIXTURES = {
    'rpcs3': ('rpcs3-v0.0.44-20769-33afa21f_linux64.AppImage', 'cc909abb22212567910f169816b6cfbeee79f8c902da32ee04239f58af80e352'),
    'vita3k': ('Vita3K-7546104e-x86_64.AppImage', '0c464a27ab6a10bb02fa5b5df7e745693c1f3e1e284dc698b75f12ad4c9a79aa'),
    'mgba-dev': ('mGBA-0.11-9234-d1ffd5840-x64.AppImage', '8b426aa532addf97bd9c9d1960af8d2da7e5a2855f148b09295fcb5e152ba2e2'),
    'mupen64plus': (MUPEN_BUNDLE + '.tar.gz', '37675357fb85f62e0875a75248437a211e8b89a4ce286826ef287ab750d13e3b'),
    'desmume': ('DeSmuME-0.9.13-2-anylinux-x86_64.AppImage', '87f91fac1701706a010b7e961c27da316e968a0b0e333ff99998e64464712149'),
}
CORES = {'retroarch': 'Cores/gambatte_libretro.so', 'retroarch32': 'Cores/sameboy-1.0.5_libretro.so'}
RETROARCH_HASHES = {
    'darwin-arm64': {
        'Emulators': '230eb9c61379c4907755009d8ada316777045dde7b9f7d3315b29b0abc6cf479',
        'retroarch': 'd8684c5d1b40cfae7ce6a80650e0aa2e267f1c83a7fe3fcc863e2b6e000b7427',
        'retroarch32': '7b6e9bf4674cea4f8e11fe18f9a983bae51d9cf0a703a27e8d65927fd021ad44',
    },
    'windows-x86_64': {
        'Emulators': '542d41f951f7433cf254bbef17926b6654f397fd6ced84a5155f0cd08d86a869',
        'retroarch': '98534fa471d9487684a72137424e6bae51e56aee5ee8364e7304dfaabf50ae68',
        'retroarch32': 'c73d6ac30245034012160629c7263e9a3945599d8ed78cca3c4751c02a488757',
    },
}
REQUIRED = {
    'eden': SWITCH, 'ryujinx': SWITCH, 'duckstation': ['Firmware/Playstation BIOS/scph5501.bin', 'Games/Digimon World (USA).bin'],
    'pcsx2': ['Firmware/PS2 BIOS/ps2-0230a-20080220.bin'], 'azahar': ['Firmware/3DS Keys/aes_keys.txt'],
    'melonds': ['Firmware/NDS Firmware/' + name for name in ('bios9.bin', 'bios7.bin', 'firmware.bin')],
    **{name: [path] for name, path in CORES.items()},
}
CONSOLE_FIRMWARE = {
    'rpcs3': ['Firmware/PS3 Firmware/PS3UPDAT.PUP'],
    'vita3k': ['Firmware/PS Vita Firmware/PSVUPDAT.PUP', 'Firmware/PS Vita Firmware/PSP2UPDAT.PUP'],
}
# Use an existing, verified emulator package for each architecture. Do not guess between variants.
PACKAGES = {
    'sameboy': 'SameBoy-1.0.5-1-anylinux-{arch}', 'mgba': 'mGBA-0.10.5-appimage-{short}',
    'dolphin': 'dolphin-2609b-arm64' if MAC else 'Dolphin_Emulator-2609b-anylinux-x86_64',
    'cemu': 'Cemu-2.6-4-anylinux-x86_64', 'melonds': 'melonDS-{arch}',
    'azahar': 'Azahar-2127.1-anylinux-{arch}', 'eden': 'Eden-Linux-3726c5790d-{cpu}-gcc-standard',
    'ryujinx': 'ryujinx-1.4.0-{short}', 'duckstation': 'DuckStation-{short}',
    'pcsx2': 'ARMSX2-nightly-20261214-2eb73a3455-Linux-arm64' if MAC else 'pcsx2-v2.8.2-linux-appimage-x64-Qt',
    'ppsspp': 'PPSSPP-v2.0-anylinux-{arch}', 'flycast': 'Flycast-2.7-anylinux-{arch}',
    'ares': 'ares-v148-anylinux-{arch}', **{name: 'RetroArch-1.22.2-anylinux-{arch}' for name in CORES},
}


def digest(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def present(path):
    return path.is_file() and path.stat().st_size > 0


def available(port):
    with socket.socket() as connection:
        connection.settimeout(1)
        return connection.connect_ex(('127.0.0.1', port)) == 0


def storage_ready():
    # A private trial can place its writable disk on a different volume from the image.
    volume = STATE if STATE.exists() else STATE.parent
    return volume.is_dir() and shutil.disk_usage(volume).free >= MIN_FREE_GIB * 2**30


# IMPLEMENTED: check_console_inputs
def check_console_inputs(name, cpu, fixture, locations, problems):
    """Check the package for name and cpu. Record checksums in locations and append blockers to problems. A missing fixture means no build is pinned."""
    # Match the exact Linux package and digest for the guest CPU. Keep unverified Citra and ARM builds blocked rather than choosing a different emulator or architecture.
    if not fixture:
        problems.append(f'no verified {name} package for {cpu}')
        problems.append('validated launch recipe required')
    elif 'Emulators' in locations:
        locations['sha256'] = fixture[1]
        if digest(locations['Emulators']) != fixture[1]:
            problems.append(f'wrong {cpu} fixture package')
    if name not in CONSOLE_FIRMWARE:
        return

    # Check the selected game layout, including the Vita title directory and metadata. Reject incomplete inputs before booting the guest.
    if name == 'vita3k' and 'Games' in locations:
        metadata = locations['Games'].parent / 'sce_sys/param.sfo'
        if not present(metadata):
            problems.append('missing Vita title metadata (sce_sys/param.sfo)')

    # Check the authorized firmware and separate Vita font package. Keep their identities private so guest preparation can reject changes after preflight.
    firmware = locations['firmware'] = {}
    for relative in CONSOLE_FIRMWARE[name]:
        path = ROOT / relative
        label = 'Vita font package (PSP2UPDAT.PUP)' if path.name == 'PSP2UPDAT.PUP' else path.name
        if not present(path):
            problems.append('missing ' + label)
            continue
        # Both installers read SCEUF packages, but the PS3 and Vita use different byte orders and file tables.
        with path.open('rb') as source:
            header = source.read(128)
            size = path.stat().st_size
            if name == 'rpcs3':
                count = int.from_bytes(header[24:32], 'big')
                table_end = int.from_bytes(header[32:40], 'big')
                payload = int.from_bytes(header[40:48], 'big')
                complete = (header.startswith(b'SCEUF\0\0\0') and count and table_end >= 48 + 64 * count
                            and payload and table_end + payload <= size)
            else:
                count = int.from_bytes(header[24:28], 'little')
                complete = header.startswith(b'SCEUF') and count and 128 + 32 * count < size
            if not complete:
                problems.append('invalid ' + label)
                continue
            source.seek(0)
            checksum = hashlib.file_digest(source, 'sha256').hexdigest()
        if checksum in firmware.values():
            problems.append('Vita firmware and font packages must be different')
        firmware[relative] = checksum


# IMPLEMENTED: preflight
def preflight(host, cases):
    """Return readiness for each case in `cases` using the local paths and candidate selected by `host`."""
    # Check the candidate, active agent, mock, measurement tools and free space before spending time on a boot.
    shared = []
    if (ROOT / 'Repack').exists():
        shared.append('move Repack outside the WebDAV tree before boot')
    if not (MAC or WINDOWS):
        shared.append('Linux isolated environment not provisioned')
    else:
        manifest = TARGETS[host]
        pins = {BASE / 'image' / entry['name']: entry.get('sha256') or (
            'f346122e892cb338d46db011c91c95433685b07461736625335c255d1a8f7180' if MAC else entry['parts'][0]['sha256'])
            for entry in manifest['image']['files']}
        pins[AGENT] = ('c65614c87be03fa14d11f8e6df4fb4ad9ab93793621d1d4382daf9895441a332' if MAC else
                       '366e734e29cd220f8277b77db405b89cda14bf75b11b82b118d42b4992574ee4')
        pins[RUNTIME / 'bin' / ('OmacVM' if MAC else 'qemu-system-x86_64.exe')] = (
            'c5dcc24ee66b14d487de70f2064daa7b1f8f717870d5155b7cfaa6047f3b36df' if MAC else
            'd94fcc25751236791212ffaec8fc38bfd1b68403e8728fb611dd1d73f93822d3')
        for path, expected in pins.items():
            if not present(path) or digest(path) != expected:
                shared.append('missing or wrong baseline ' + path.name)
        subprocess.run([sys.executable, '-X', 'utf8', SOURCE / 'procedures/build.py'], check=True, capture_output=True, timeout=15)
        scripts = sorted((SOURCE / 'procedures/dist').glob('*.py'))
        listing = ''.join(hashlib.sha256(path.read_text(encoding='utf8').encode()).hexdigest() + '  ' + path.name + '\n' for path in scripts)
        if hashlib.sha256(listing.encode()).hexdigest() != PROCEDURE_DIGEST:
            shared.append(f'wrong procedure set for {CANDIDATE}; rebuild with UTF-8')
        if not all(present(path) for path in [UV, SOURCE / 'testing/mock_backend/server.py', SOURCE / 'testing/mock_webdav/server.py']):
            shared.append('missing uv or mocks')
        if not available(6399):
            shared.append('test Redis offline on port 6399')
        if any(map(available, (18780, 18791, 18783))) or (STATE / 'environment.json').exists():
            shared.append('matrix state busy; inspect prior session')
        with socket.socket(type=socket.SOCK_DGRAM) as stream_port:
            try:
                stream_port.bind(('127.0.0.1', 9777))
            except OSError:
                shared.append('stream port busy; check for an existing VM')
        if not storage_ready():
            shared.append(SPACE_WARNING)

    # Compare each case with the private inventory under gamer-build/matrix-tree and report missing, ambiguous or incompatible inputs together.
    inventory = {}
    files = [path for folder in ('Games', 'Emulators') for path in (ROOT / folder).glob('*') if present(path)]
    for name in cases:
        game = '' if name in STEAM_CONTROLS else ALL_CASES[name][1]
        problems = []
        locations = {}
        # Pin exact executable, firmware and game revisions rather than taking the first filename match or confusing an update with a base game.
        if game:
            arm = host.endswith(('-arm64', '-aarch64'))
            cpu = 'aarch64' if arm else 'amd64'
            package = PACKAGES.get(name, name).format(arch='aarch64' if arm else 'x86_64', short='arm64' if arm else 'x64', cpu=cpu)
            fixture = ARM64_FIXTURES.get(name) if arm else None
            if host.endswith(('-x86_64', '-amd64')):
                fixture = AMD64_FIXTURES.get(name)
            for folder, expected in [('Games', game), ('Emulators', fixture[0] if fixture else package + '.AppImage')]:
                matches = [path for path in files if path.parent.name == folder and unicodedata.normalize('NFC', path.name).casefold() == expected.casefold()]
                if '/' in expected and present(ROOT / folder / expected):
                    matches = [ROOT / folder / expected]
                if len(matches) != 1:
                    problems.append('missing or ambiguous ' + folder)
                else:
                    locations[folder] = matches[0]
            if name == 'dolphin' and 'Emulators' in locations and host in DOLPHIN_HASHES:
                if digest(locations['Emulators']) != DOLPHIN_HASHES[host]['gamer']:
                    problems.append('wrong Dolphin 2609b guest package')
            if name == 'eden' and 'Emulators' in locations:
                locations['sha256'] = EDEN_HASHES[cpu]
                if digest(locations['Emulators']) != locations['sha256']:
                    problems.append('wrong Eden nightly guest package')
            if fixture or name not in PACKAGES:
                check_console_inputs(name, cpu, fixture, locations, problems)
        for relative in REQUIRED.get(name, []):
            if not present(ROOT / relative):
                problems.append('missing ' + Path(relative).name)
        if name in ('eden', 'ryujinx'):
            firmware = sorted((ROOT / FIRMWARE / 'Firmware.23.5.0').glob('*.nca'))
            if len(firmware) != 238 or not all(map(present, firmware)):
                problems.append('Switch firmware 23.5.0 incomplete')
        if name in CORES and host in RETROARCH_HASHES:
            expected = RETROARCH_HASHES[host]
            if 'Emulators' in locations and digest(locations['Emulators']) != expected['Emulators']:
                problems.append('wrong RetroArch 1.22.2 package')
            core = ROOT / CORES[name]
            if present(core) and digest(core) != expected[name]:
                problems.append('wrong RetroArch core build')

        # Check the Steam app manifest, selected title, compatibility runtime and local package readiness without downloading games or exposing private values.
        if name == 'steam' or name in STEAM_CONTROLS:
            tools = STEAM_CONTROLS.get(name, STEAM_TOOLS | STEAM_CLIENT)
            for name_in_bundle, checksum in tools.items():
                archive = ROOT / 'Tools/Steam' / name_in_bundle
                if not present(archive) or digest(archive) != checksum:
                    problems.append('missing or wrong ' + name_in_bundle)
        if (name in STEAM_CONTROLS or name in ('steam', 'repack')) and MAC:
            problems.append('x86 translation unverified')
        if name in ('steam', 'repack'):
            if name == 'steam':
                library = Path.home() / ('Library/Application Support/Steam' if MAC else '.local/share/Steam')
                steamapps = Path(os.getenv('MATRIX_STEAM', 'C:/Program Files (x86)/Steam' if WINDOWS else str(library))) / 'steamapps'
                manifest = steamapps / f'appmanifest_{STEAM_APP_ID}.acf'
                if not present(manifest):
                    problems.append(f'Steam app {STEAM_APP_ID} not installed in selected library')
                else:
                    fields = dict(re.findall(r'"(appid|StateFlags|installdir|buildid)"\s*"([^"]+)"', manifest.read_text(encoding='utf8', errors='replace')))
                    folder = fields.get('installdir', '')
                    if fields.get('appid') != STEAM_APP_ID or fields.get('StateFlags') != '4' or not fields.get('buildid', '').isdigit():
                        problems.append('Steam game manifest incomplete')
                    if not folder or folder in ('.', '..') or re.search(r'[/\\:]', folder) or not present(steamapps / 'common' / folder / STEAM_EXECUTABLE):
                        problems.append('Digimon Story CS executable not verified')
                problems.append('guest Steam and Digimon launch unverified')
            else:
                if not any(path.suffix.lower() in ('.exe', '.7z', '.rar', '.zip', '.iso') and present(path) for path in (BUILD / 'matrix-quarantine/Repack').glob('*')):
                    problems.append('local authorized repack missing')
                problems.append('isolated installer and launch selection unverified')
            if not present(ROOT / 'Tools/Proton/proton'):
                problems.append('guest Proton not staged')

        # Block only dependent tests and give one actionable reason per missing prerequisite, including missing native controls.
        inventory[name] = (locations, problems)
    return shared, inventory


# IMPLEMENTED: select_cases
def select_cases(profile, inventory, previous, lane='gamer'):
    """Select cases for `profile` from `inventory`, reusing matching samples in `previous` only on explicit resume."""
    # For fast runs, select one graphics control per API, Dolphin on both APIs and Eden on Vulkan with a short stream sample.
    timed = profile in ('benchmark', 'exhaustive')
    seconds = {'check': 0, 'fast': 12, 'full': 20, 'benchmark': 20, 'exhaustive': 60}[profile]
    for name in inventory:
        if name in STEAM_CONTROLS:
            pair = f'{CANDIDATE}-{profile}-{name}'
            if (pair, 1) not in previous:
                yield dict(pair_id=pair, workload_id='P02' if name == 'steamcmd' else 'P03', fixture_id=name, requested_api='', preset='plain',
                           mode='local', speed_limit='', refresh_hz='', sample=1, seconds=0)
            continue
        workload = ALL_CASES[name][0]
        apis = ('default',) if name in ('steam', 'repack') else DUAL
        if profile == 'fast':
            apis = FAST.get(name, apis)
        # For full runs, cover every workload briefly. Expand speeds, refresh rates and repetitions in benchmark and exhaustive runs.
        for api in apis:
            presets = ['plain']
            if workload.startswith('E') and (profile != 'fast' or name == 'dolphin') and profile != 'check':
                presets.append('top-half')
                if timed or profile == 'full':
                    presets.append('scanline')
                if profile == 'exhaustive':
                    presets.append('disabled')
            # Keep unavailable combinations visible and require application evidence before classifying an API as unsupported.
            for preset in presets:
                modes = [0, 60, 165] if timed else [60]
                if not timed and lane == 'native':
                    modes = [0]
                if not timed and name == 'dolphin' and (lane == 'both' or (lane == 'gamer' and profile == 'full')) and preset == 'plain':
                    modes = [0, 60]
                headroom = profile == 'full' and name == 'dolphin' and preset == 'plain'
                if headroom and lane != 'native':
                    modes.append(165)
                for refresh in modes:
                    speeds = ['normal', 'uncapped'] if profile == 'exhaustive' or (timed and name == 'dolphin') else ['normal']
                    if headroom and refresh != 60:
                        speeds = ['uncapped'] if refresh else ['normal', 'uncapped']
                    for speed in speeds:
                        # Group runs by environment and stream mode, estimate the sample time and skip only completed samples with identical inputs and settings.
                        for sample in range(1, 4 if timed and preset != 'top-half' else 2):
                            pair = f'{CANDIDATE}-{profile}-{name}-{api}-{preset}-{refresh}-{speed}'
                            if (pair, sample) not in previous:
                                yield dict(pair_id=pair, workload_id=workload, fixture_id=name, requested_api=api,
                                           preset=preset, mode='stream' if refresh else 'local', speed_limit=speed,
                                           refresh_hz=refresh or '', sample=sample, seconds=seconds)


class InvalidRun(Exception):
    """A controlled test failure whose fixed message is safe to export."""


RUN_ERRORS = (OSError, InvalidRun, subprocess.SubprocessError, ValueError, KeyError)


def diagnostic(error):
    return str(error) if isinstance(error, InvalidRun) else type(error).__name__


def call(path, body=None):
    request = urllib.request.Request(BACKEND + '/admin/' + path, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)


def queue(kind, parameters, **extra):
    host = kind in ('boot', 'shutdown')
    return call('commands', dict(arcade_id=SESSION, session_id=None if host else SESSION, kind=kind, procedure=kind+'@1',
                                 runs_on='host' if host else 'environment', parameters=parameters, **extra))['command_id']


def wait(command, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        record = call('commands/' + command)
        if record['finished'] is not None:
            return record
        time.sleep(0.4)
    raise InvalidRun('command deadline; inspect isolated state')


def run(kind, parameters=None, timeout=90, *, phase=None, **extra):
    # Only report known test operations, never a command payload, guest error or private log.
    label = kind
    if kind == 'action':
        operation = phase or (parameters or {}).get('action')
        if operation in ('list_windows', 'screenshot', 'shader_state', 'render_ready', 'render_log', 'pixel_format', 'steamcmd', 'steam-libs'):
            label += ' ' + operation
    started = time.monotonic()
    try:
        record = wait(queue(kind, parameters or {}, **extra), timeout)
        if record['status'] != 'succeeded':
            raise InvalidRun('failed')
        result = next((marker['data'] for marker in reversed(record['markers']) if marker['kind'] == 'result'), None)
        if result is None:
            raise InvalidRun('missing result')
        return result
    except RUN_ERRORS as error:
        raise InvalidRun(f'{label} {diagnostic(error)} after {time.monotonic() - started:.1f} s') from None


def stop_child(process):
    if process.poll() is None:
        if WINDOWS:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(process.pid)], capture_output=True, timeout=10)
        else:
            os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=4)
        except subprocess.TimeoutExpired:
            # Only the child we started, never the VM or an existing emulator.
            process.kill()
            process.wait(timeout=5)


def start(stack, arguments, environment, output=subprocess.DEVNULL):
    process = subprocess.Popen(arguments, env=environment, stdout=output, stderr=subprocess.STDOUT, start_new_session=not WINDOWS)
    stack.callback(stop_child, process)
    return process


def connect(stack, environment):
    if not storage_ready():
        raise InvalidRun(SPACE_WARNING)
    for service, arguments in [('backend', ['--redis', 'redis://127.0.0.1:6399', '--port', '18780']),
                               ('webdav', ['--root', str(ROOT), '--port', '18791', '--synced', '/outputs'])]:
        start(stack, [UV, 'run', SOURCE / f'testing/mock_{service}/server.py', *arguments], environment)
    for _ in range(120):
        if available(18780) and available(18791):
            break
        time.sleep(0.5)
    else:
        raise InvalidRun('mock startup timeout')
    code = call('codes', {'arcade_id': SESSION})['code']
    key = (SOURCE / 'testing/keys/test-1.pub').read_text().strip()
    (STATE / 'config.json').write_text(json.dumps({'test_keys': {'test-1': key}}))
    agent = [AGENT, '--state-dir', STATE]
    enrolled = subprocess.run([*agent, 'enrol', '--backend', BACKEND, '--code', code, '--name', SESSION], capture_output=True, env=environment, timeout=30)
    if enrolled.returncode:
        raise InvalidRun('test agent enrollment failed')
    start(stack, [*agent, 'run'], environment)
    for _ in range(40):
        if call('online/' + SESSION)['online']:
            break
        time.sleep(0.5)
    else:
        raise InvalidRun('isolated agent offline')
    boot = run('boot', {'image_dir': str(BASE / 'image'), 'runtime_dir': str(RUNTIME),
                        'local_stream_only': True}, timeout=300)
    stack.callback(run, 'shutdown', timeout=120)
    run('mount', {'webdav_url': 'http://10.0.2.2:18791', 'synced_folders': ['/outputs/captures']}, secrets={'webdav_token': 'test-token'})
    stack.callback(run, 'unmount')
    stack.callback(run, 'flush', timeout=150)
    return boot['stream_address']


def probe(stack, session, refresh, seconds, log):
    stream = run('stream')
    address = f"{session['address']}:{stream['port']}"
    client = [PROBE, '--connect', address]
    paired = subprocess.run([*client, '--pair', '-'], input=stream['pin'], capture_output=True, text=True, env=session['env'], timeout=30)
    fingerprint = re.search(r'--pin ([0-9a-f]{64})', paired.stdout + paired.stderr)
    if not fingerprint or paired.returncode:
        raise InvalidRun('probe pairing failed')
    return start(stack, [*client, '--pin', fingerprint[1], '--mode', f'2400x1504x{refresh}', '--codec', 'hevc',
                         '--seconds', str(seconds), '--out', os.devnull], session['env'], log)


def recipe(name, api, speed):
    vulkan = api == 'vulkan'
    graphics = 'Vulkan' if vulkan else 'OpenGL'
    ds_firmware = MOUNT + 'Firmware/NDS Firmware/'
    ps2 = 'ARMSX2' if MAC else 'PCSX2'
    configs = {
        'melonds': ('.config/melonDS/melonDS.toml', '[Emu]\nExternalBIOSEnable = true\n[DS]\n'
                    f'BIOS9Path = "{ds_firmware}bios9.bin"\nBIOS7Path = "{ds_firmware}bios7.bin"\n'
                    f'FirmwarePath = "{ds_firmware}firmware.bin"\n[Screen]\nUseGL = true\n[3D]\nRenderer = 1\n'),
        # SDLC uses logical SDL controller buttons, not the raw joystick indices in 0.10.5's SDLB section.
        'mgba-dev': ('.config/mgba/config.ini', '[gba.input.SDLC]\nkeyA=0\nkeyB=1\nkeySelect=4\nkeyStart=6\n'
                     'keyL=9\nkeyR=10\nkeyUp=11\nkeyDown=12\nkeyLeft=13\nkeyRight=14\n'),
        'rpcs3': ('renderer.yml', f'Video:\n  Renderer: {graphics}\n'),
        'desmume': ('.config/desmume/config.cfg', '[Config]\nCore3D=2\n'),
        'eden': ('.config/eden/qt-config.ini', f'[Renderer]\nbackend\\default=false\nbackend={int(vulkan)}\n'),
        'azahar': ('.config/azahar-emu/qt-config.ini', f'[Renderer]\ngraphics_api={2 if vulkan else 1}\ngraphics_api\\default=false\n'),
        'ppsspp': ('.config/ppsspp/PSP/SYSTEM/ppsspp.ini', '[General]\nFirstRun = False\n[Graphics]\nGraphicsBackend = ' + ('3 (VULKAN)' if vulkan else '0 (OPENGL)') + '\n'),
        'retroarch': ('.config/retroarch/retroarch.cfg', 'video_driver = "' + ('vulkan' if vulkan else 'gl') + '"\n'),
        'flycast': ('.config/flycast/emu.cfg', f'[config]\npvr.rend = {4 if vulkan else 0}\n'),
        # The test profile sets XDG_CONFIG_HOME. A fresh profile must decline desktop integration before unattended launch.
        'duckstation': ('.config/duckstation/settings.ini', f'[Main]\nSetupWizardIncomplete = false\nConfirmPowerOff = false\nNoDesktopFile = true\n[BIOS]\nSearchDirectory = {MOUNT}Firmware/Playstation BIOS\n[GPU]\nRenderer = {graphics}\n'),
        'cemu': ('.config/Cemu/settings.xml', f'<content><Graphic><api>{int(vulkan)}</api></Graphic></content>'),
        'pcsx2': (f'.config/{ps2}/inis/PCSX2.ini', f'[UI]\nSettingsVersion = 1\nSetupWizardIncomplete = false\n[Folders]\nBios = {MOUNT}Firmware/PS2 BIOS\n[Filenames]\nBIOS = ps2-0230a-20080220.bin\n[EmuCore/GS]\nRenderer = {14 if vulkan else 12}\n'),
    }
    arguments = {
        'dolphin': ['-b', '-C', 'Dolphin.Analytics.PermissionAsked=True', '-C', 'Dolphin.Core.GFXBackend=' + ('Vulkan' if vulkan else 'OGL'),
                    '-C', 'Dolphin.Core.EmulationSpeed=' + ('0' if speed == 'uncapped' else '1'), '-C', 'Graphics.Settings.LogRenderTimeToFile=True', '-e'],
        'duckstation': ['-batch', '-fullscreen'], 'ppsspp': ['--fullscreen'], 'cemu': ['-f', '-g'], 'eden': ['-f', '-g'],
        'ryujinx': ['--fullscreen'], 'ares': ['--system', 'Nintendo 64', '--fullscreen', '--no-file-prompt'],
        'pcsx2': ['-fullscreen', '-batch', '--'],
    }
    if name in CORES:
        return ['-f', '-L', MOUNT + CORES[name]], configs['retroarch']
    return arguments.get(name, []), configs.get(name)


# Only locally defined paths and fixed test settings enter this signed test procedure.
PREPARE = '''# /// script
# requires-python = ">=3.12"
# ///
import json, shutil, filecmp, platform
from pathlib import Path
profile, mount, name, required, config, guest_gl = json.loads(PARAMETERS)
home = Path(profile)
root = Path(mount)
home.mkdir(parents=True, exist_ok=False)
destinations = {'eden': '.local/share/eden/keys', 'ryujinx': '.config/Ryujinx/system',
                'azahar': '.local/share/azahar-emu/sysdata', 'mgba-dev': '.'}
for relative in required:
    source = root / relative
    if not source.is_file() or not source.stat().st_size:
        raise ValueError('missing guest input')
    if name in destinations:
        destination = home / destinations[name] / source.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        if not filecmp.cmp(source, destination, shallow=False):
            raise ValueError('guest input staging mismatch')
if name in ('eden','ryujinx'):
    files = list((root / 'Firmware/Switch Firmware and Keys/Firmware.23.5.0').glob('*.nca'))
    if len(files) != 238:
        raise ValueError('incomplete firmware')
    for source in files:
        target = (home / '.local/share/eden/nand/system/Contents/registered' / source.name if name == 'eden' else
                  home / '.config/Ryujinx/bis/system/Contents/registered' / source.name.replace('.cnmt','') / '00')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(source)
        if not target.stat().st_size:
            raise ValueError('empty firmware')
# The x86-64 Cemu 2.6 build crashes during E05 registration with its default multi-core recompiler.
# Use the numeric single-core recompiler setting. The ARM64 nightly keeps its own default.
if name == 'cemu' and platform.machine() == 'x86_64':
    game_profile = home / '.config/Cemu/gameProfiles/00050000101df400.ini'
    game_profile.parent.mkdir(parents=True, exist_ok=True)
    game_profile.write_text('[CPU]\\ncpuMode = 1\\n')
if config:
    path = home / config[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(config[1])
if name == 'mgba-dev':
    (home / '.config/mgba/qt.ini').write_text('[General]\\ndisplayDriver=1\\n')
if guest_gl:
    # Expose only matching GL frontends. Adding all of /usr/lib also replaces unrelated bundled libraries.
    directory = Path(guest_gl)
    directory.mkdir(mode=0o700)
    for library in ('libGL.so.1', 'libGLX.so.0', 'libEGL.so.1', 'libGLESv2.so.2', 'libGLESv1_CM.so.1', 'libGLdispatch.so.0', 'libOpenGL.so.0'):
        source = Path('/usr/lib') / library
        if source.is_file():
            (directory / library).symlink_to(source)
        elif library in ('libEGL.so.1', 'libGLESv2.so.2', 'libGLdispatch.so.0'):
            raise ValueError('missing guest GL frontend: ' + library)
print('::result:: {"status":"ready"}')
'''


RENDER_READY = '''
import json
from pathlib import Path
log = Path(PROFILE) / 'Logs/render_times.txt'
print('::result:: ' + json.dumps({'ready': log.is_file() and log.stat().st_size > 0}))
'''

# A core's source format is not the compositor or video encoder format.
PIXEL_FORMAT = r'''
import json, re
from pathlib import Path
log = Path(PROFILE) / 'retroarch.log'
text = log.read_text(errors='replace') if log.is_file() else ''
formats = set(re.findall(r'^(?:\[INFO\]\s*)?\[Environ\] SET_PIXEL_FORMAT: (XRGB8888|RGB565|0RGB1555)\.$', text, re.MULTILINE))
print('::result:: ' + json.dumps({'format': formats.pop() if len(formats) == 1 else None}))
'''


# Report only whether the shader thread acknowledged this preset. Keep socket paths and logs private.
SHADER_STATE = '''
renderer, preset, enabled, work = EXPECTED_STATE
confirmed = False
owner = json.loads((Path(work) / 'emulator.json').read_text())['pid']
launch_group = (Path('/proc') / str(owner) / 'cgroup').read_bytes()
for layer in shader_layers():
    try:
        # An AppImage can start child processes. Only accept a socket in this launch's systemd unit.
        pid = layer.stem.rsplit('-', 1)[-1]
        if not pid.isdecimal() or (Path('/proc') / pid / 'cgroup').read_bytes() != launch_group:
            continue
        state = shader_request(layer, cmd='status')
    except (OSError, ValueError):
        continue
    if (state.get('renderer') == renderer and state.get('presets') == [preset] and state.get('enabled') is enabled
            and state.get('ok') and state.get('applied') and (not enabled or state.get('status') == 'running ' + Path(preset).name)):
        confirmed = True
        break
mark('result', confirmed=confirmed)
'''


def probe_metrics(text):
    lines = text.splitlines()
    summary = next((line for line in lines if 'stream complete' in line and 'screen stream complete' not in line), '')
    # The message itself contains the example “skew_corrected=true”. Only trust the structured field.
    fields = re.sub(r'stream complete \([^)]*\)', '', summary)
    metrics = {field: int(value) for field, value in re.findall(r'\b(frames|mismatched|lat_p50_us|lat_p95_us)=(\d+)', fields)}
    # Host durations use one clock. The transport estimate also depends on the client's clock.
    for line in lines:
        if 'host/network latency split' in line or 'host stage split' in line:
            metrics.update((key, int(value)) for key, value in re.findall(
                r'\b((?:host|net|queue|encode|xfer|pace)_p(?:50|95)_us|timing_samples|stage_samples)=(\d+)', line))
    if not re.search(r'\bskew_corrected=true\b', fields):
        for key in ('lat_p50_us', 'lat_p95_us', 'net_p50_us', 'net_p95_us'):
            metrics.pop(key, None)
    return metrics


# IMPLEMENTED: prepare_console
@contextmanager
def prepare_console(name, paths, profile, executable, api, session):
    """Yield launch arguments for name using the verified paths, private profile, cached executable and requested api. Only clean up after session confirms the application stopped."""
    # Use the signed guest configuration step to recheck firmware bytes and run the cached emulator's own installer without writing to the source tree.
    game = paths['Games'].relative_to(ROOT).as_posix()
    package = paths['sha256'] + '/' + paths['Emulators'].name
    settings = (name, profile, MOUNT, package, game, paths['firmware'])
    script = CONSOLE_SETUP.read_text(encoding='utf8')
    session['clean'] = False
    result = run('configure', script=script.replace('SETTINGS', repr((*settings, False))), timeout=600)
    session['clean'] = True

    # Check the installed PS3 system library or Vita system files and fonts. Stop before connecting a stream if setup failed, even if the installer returned zero.
    if result.get('status') != 'ready':
        reasons = {'package': 'cached emulator changed after preflight', 'changed': 'firmware changed after preflight',
                   'system': 'Vita system files missing',
                   'fonts': 'Vita fonts missing after installation'}
        raise InvalidRun(reasons.get(result.get('status'), f'{name} firmware or game setup failed'))

    # Keep the title and its metadata together under the Vita title ID. Give RPCS3 the selected game path and keep renderer settings and writes in the private profile.
    try:
        if name == 'vita3k':
            yield [executable, '--config-location', profile + '/vita.yml', '--frontend', 'sdl', '--fullscreen',
                   '--backend-renderer', 'Vulkan' if api == 'vulkan' else 'OpenGL', '--installed-path', paths['Games'].parent.name]
        else:
            yield [executable, '--no-gui', '--fullscreen', '--config', profile + '/renderer.yml', MOUNT + game]
    finally:
        # Release temporary installation data after the application stops or setup fails. Never remove original files, saves or another session's data.
        if session['clean']:
            session['clean'] = False
            released = run('configure', script=script.replace('SETTINGS', repr((*settings, True))), timeout=90)
            if released.get('status') != 'released':
                raise InvalidRun('console setup cleanup failed')
            session['clean'] = True


# OUTLINED: run_case
def run_case(case, session):
    """Collect one `case` in `session`, which owns the native or guest processes and measurement tools."""
    # Prepare a fresh test profile and verify required inputs at their final destination before any plain or shaded launch.
    name, api = case['fixture_id'], case['requested_api']
    identifier = case['pair_id'] + '-' + str(case['sample'])
    profile = MOUNT.removesuffix('mount/') + 'work/' + identifier + '-' + os.urandom(4).hex()
    paths = session['inventory'][name][0]
    arguments, config = recipe(name, api, case['speed_limit'])
    warmup = 30 if '-exhaustive-' in identifier else 5 if '-benchmark-' in identifier else 2
    if case['lane'] == 'native':
        with tempfile.TemporaryDirectory(prefix='native-dolphin-', dir=BUILD) as home, ExitStack() as native:
            case['application_build'] = digest(NATIVE_DOLPHIN)
            process = start(native, [NATIVE_DOLPHIN, '--user', home, *arguments, paths['Games']], os.environ.copy())
            deadline = time.monotonic() + 35
            while not present(Path(home) / 'Logs/render_times.txt'):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise InvalidRun('no native render log before deadline')
                time.sleep(0.25)
            try:
                process.wait(timeout=warmup + case['seconds'] + 1)
            except subprocess.TimeoutExpired:
                pass
            else:
                raise InvalidRun('native application exited during sample')
            measured = subprocess.run([sys.executable, FRAME_READER, home, str(warmup), str(case['seconds'])], capture_output=True, text=True, timeout=10)
            if measured.returncode:
                raise InvalidRun('native render log unreadable')
            frames = json.loads(measured.stdout.removeprefix('::result:: '))
            if frames.pop('status') != 'measured':
                raise InvalidRun('native frame log incomplete')
            case.update(frames, status='UNMATCHED', notes='local render sample only; confirm gameplay and API')
        return
    if name in STEAM_CONTROLS:
        tools = STEAM_CONTROLS[name]
        packages = [dict(path='/Tools/Steam/' + filename, sha256=checksum, extract=True) for filename, checksum in tools.items()]
        run('cache', {'packages': packages}, timeout=150)
        script = STEAM_CHECK.read_text(encoding='utf8').replace('PACKAGE_HASHES', repr(list(tools.values())))
        result = run('action', phase=name, script=script.replace('CHECK_LINKAGE', repr(name == 'steam-libs')), timeout=160)
        if name == 'steam-libs':
            if result['status'] != 'linked':
                raise InvalidRun('Steam desktop bootstrap linkage incomplete')
            missing = [key for key in ('vulkan32', 'venus32', 'gl32') if not result[key]]
            note = '32-bit Steam bootstrap linked only; no client startup, graphics or Proton test'
            if missing:
                note += '; absent at standard paths: ' + ', '.join(missing)
            case.update(status='PASS', notes=note)
            return
        if result['status'] != 'ready':
            raise InvalidRun('SteamCMD bootstrap incomplete')
        case.update(status='PASS', notes='SteamCMD bootstrap only; no account, game or Proton test')
        return
    if name == 'control':
        argv = ['vkcube', '--wsi', 'wayland'] if api == 'vulkan' else ['glxgears']
    else:
        package = paths['Emulators']
        if package not in session['cached']:
            checksum = digest(package)
            expected = paths['sha256'] if name in AMD64_FIXTURES else paths.get('sha256')
            if expected and checksum != expected:
                raise InvalidRun('fixture changed after preflight')
            delivery = {'extract': True} if name == 'mupen64plus' else {'executable': True}
            run('cache', {'packages': [{'path': '/Emulators/' + package.name, 'sha256': checksum, **delivery}]}, timeout=600)
            session['cached'][package] = checksum
        case['application_build'] = session['cached'][package]
        executable = '{package:' + case['application_build'] + '}'
        if name == 'mupen64plus':
            bundle = executable + '/' + MUPEN_BUNDLE
            executable = bundle + '/mupen64plus'
            arguments = ['--corelib', bundle + '/libmupen64plus.so.2', '--datadir', bundle, '--plugindir', bundle,
                         '--gfx', bundle + '/mupen64plus-video-rice.so', '--fullscreen']
        argv = [executable, *arguments, MOUNT + 'Games/' + paths['Games'].name]
    if name == 'dolphin':
        argv[1:1] = ['--user', profile]
    elif name in CORES:
        argv[1:1] = ['--verbose', '--log-file=' + profile + '/retroarch.log']
    required = REQUIRED.get(name, [])
    if name == 'mgba-dev':
        # mGBA saves next to the game. Keep that write in the fresh profile, not on the shared mount.
        required = ['Games/' + paths['Games'].name]
        argv[-1] = profile + '/' + paths['Games'].name
    guest_gl = profile + '/guest-gl' if name in GUEST_GL_FIXTURES else None
    settings = [profile, MOUNT, name, required, config, guest_gl]
    run('configure', script=PREPARE.replace('PARAMETERS', repr(json.dumps(settings))), timeout=180)
    params = {'argv': argv, 'environment': {'HOME': profile, 'XDG_CONFIG_HOME': profile + '/.config', 'XDG_DATA_HOME': profile + '/.local/share', 'XDG_CACHE_HOME': profile + '/.cache'}}
    if guest_gl:
        params['environment']['LD_LIBRARY_PATH'] = guest_gl
    if case['preset'] != 'plain':
        preset = 'scanline' if case['preset'] == 'scanline' else 'top-half'
        params['appearance'] = {'preset': MOUNT + 'presets/' + session['presets'][preset], 'opengl': api == 'opengl'}
    # Connect the requested stream first and launch through the pinned agent or the equivalent native application without global driver overrides.
    refresh = case['refresh_hz']
    launch_timeout = 15 if '-fast-' in identifier else 45
    with ExitStack() as stack:
        if name in CONSOLE_FIRMWARE:
            params['argv'] = stack.enter_context(prepare_console(name, paths, profile, executable, api, session))
        if refresh:
            log = stack.enter_context(tempfile.TemporaryFile())
            # The probe clock includes display setup and launch time. Neither is part of the sample.
            startup = session['probe_allowance']
            # Leave the display connected for the shader query and screenshot after the sample.
            probe_seconds = startup + warmup + case['seconds'] + (8 if case['preset'] == 'top-half' else 0)
            client = probe(stack, session, refresh, probe_seconds, log)
            probe_started = time.monotonic()
            case.update(resolution='2400x1504', codec='hevc')
            for _ in range(8):
                screens = run('action', {'action': 'list_windows'})['screens']
                if len(screens) == 1 and screens[0]['width'] == 2400 and screens[0]['height'] == 1504:
                    break
                if client.poll() is not None:
                    break
                time.sleep(0.5)
            else:
                raise InvalidRun('probe display not ready')
            if client.poll() is not None:
                raise InvalidRun('probe exited before launch')
        session['clean'] = False
        launch = queue('launch', params)
        command = 'commands/' + launch
        try:
            # Wait for the requested renderer, correct display and gameplay evidence, ending early on a crash, setup dialog or deadline.
            # Without a stream Dolphin can render without a visible window. Wait for the fresh profile's log as in the native lane.
            local_dolphin = name == 'dolphin' and not refresh
            deadline = time.monotonic() + (35 if local_dolphin else launch_timeout)
            while time.monotonic() < deadline:
                if call(command)['finished'] is not None:
                    raise InvalidRun('launch ended before render log' if local_dolphin else 'launch ended before window')
                if local_dolphin:
                    ready = run('action', phase='render_ready', script=RENDER_READY.replace('PROFILE', repr(profile)), timeout=5)
                    if ready['ready'] and time.monotonic() < deadline:
                        break
                    time.sleep(0.25)
                    continue
                windows = run('action', {'action': 'list_windows'})['windows']
                if any(re.search('error|missing keys|setup wizard|failed', window['title'], re.I) for window in windows):
                    case.update(status='INVALID', notes='setup or error dialog')
                    return
                visible = any(not refresh or window['screen'] == 0 for window in windows)
                if visible:
                    break
                time.sleep(1)
            else:
                if local_dolphin:
                    raise InvalidRun('no guest render log before deadline')
                case.update(status='INVALID', notes='no window on selected display')
                return
            if case['preset'] == 'disabled':
                run('apply', {'appearance': {'enabled': False}})
            # Collect only observed counters for the timed interval and keep the application's rendering rate separate from delivered stream frames.
            sample_start = time.monotonic()
            if refresh and sample_start - probe_started > startup:
                raise InvalidRun(f'startup {sample_start - probe_started:.1f} s exceeded probe allowance {startup} s; retry with --resume')
            deadline = sample_start + warmup + case['seconds']
            if not refresh:
                deadline += 1 if local_dolphin else 5
            while time.monotonic() < deadline:
                if refresh and client.poll() is not None:
                    raise InvalidRun(f'probe exit {client.returncode} before sample completed; startup {sample_start - probe_started:.1f} s; warmup and sample {time.monotonic() - sample_start:.1f} s')
                if call(command)['finished'] is not None:
                    raise InvalidRun('launch ended during sample')
                time.sleep(0.5)
            if call(command)['finished'] is not None:
                raise InvalidRun('launch ended during sample')
            if case['preset'] != 'plain':
                expected = (api, params['appearance']['preset'], case['preset'] != 'disabled', profile.rsplit('/', 1)[0])
                library = (SOURCE / 'procedures/gamer_lib.py').read_text(encoding='utf8')
                shader = run('action', phase='shader_state', script=library + '\n' + SHADER_STATE.replace('EXPECTED_STATE', repr(expected)))
                if shader['confirmed']:
                    case['present_api'] = api
                else:
                    case['gap_id'] = 'G3'
            if refresh:
                if case['preset'] == 'top-half':
                    if client.poll() is not None:
                        raise InvalidRun('probe exited before screenshot')
                    capture = run('action', {'action': 'screenshot'})['file']
                    case['evidence_id'] = Path(capture).stem
                client.wait(timeout=max(0, probe_started + probe_seconds - time.monotonic()) + 10)
                if call(command)['finished'] is not None:
                    raise InvalidRun('launch ended before probe summary')
                log.seek(0)
                metrics = probe_metrics(log.read().decode(errors='replace'))
                if client.returncode or not metrics.get('frames') or metrics.get('mismatched') != 0:
                    raise InvalidRun('missing or inconsistent probe summary')
                case['notes'] = f"startup {sample_start - probe_started:.1f} s; {probe_seconds} s probe including startup: {metrics['frames']} frames; "
                # The probe reports the entire connection. Keep these values out of steady-state comparisons.
                # The probe discards nonpositive receipt times and clamps negative transport estimates to zero.
                if metrics.get('net_p50_us') == 0:
                    case['notes'] += 'Check clock drift before using transport or capture-to-receipt times. '
                for stage, label in (('host', 'host'), ('queue', 'queue'), ('encode', 'encode'), ('xfer', 'transfer'),
                                     ('pace', 'pacing'), ('net', 'transport estimate'), ('lat', 'capture to receipt')):
                    median = metrics.get(f'{stage}_p50_us')
                    tail = metrics.get(f'{stage}_p95_us')
                    if median is not None and tail is not None:
                        case['notes'] += f'whole-probe {label} p50/p95 {median/1000:.2f}/{tail/1000:.2f} ms; '
                for count in ('timing_samples', 'stage_samples'):
                    if count in metrics:
                        case['notes'] += f'{count}={metrics[count]}; '
            # Check shader placement when requested and flag unproven gameplay or visual quality for review instead of inferring success from a live process.
            if case['preset'] == 'top-half':
                case['visual_input_check'] = 'review tint placement'
                if refresh:
                    image = ROOT / 'outputs/captures' / Path(capture).name
                    try:
                        from PIL import Image
                        with Image.open(image) as shot:
                            small = shot.convert('RGB').resize((160, 100))
                            # A red top half is evidence for manual review, not proof of correct game bounds.
                            pixels = [red >= 126 and green <= 129 and blue <= 129 and red - green >= 40
                                      for red, green, blue in (small.get_flattened_data() if hasattr(small, 'get_flattened_data') else small.getdata())]
                            case['visual_input_check'] = f'tint candidates top {sum(pixels[:8000])/80:.1f}% bottom {sum(pixels[8000:])/80:.1f}%; review'
                    except (ImportError, OSError):
                        case['visual_input_check'] = 'image analysis unavailable; review'
            if name == 'control' and refresh:
                case.update(status='PASS', present_api=api, notes=case['notes'] + 'control window and stream only')
            else:
                case['status'] = 'UNMATCHED'
                if case.get('gap_id') == 'G3':
                    case.update(status='INVALID', notes=case.get('notes', '') + 'active shader and requested API not confirmed')
                else:
                    case['notes'] = case.get('notes', '') + ('shader state confirmed; verify gameplay' if case.get('present_api') else 'confirm gameplay and API')
        except RUN_ERRORS as error:
            case.update(status='INVALID', notes=diagnostic(error))
            if refresh and case['notes'].startswith(('action ', 'probe exited before screenshot')):
                state = 'running' if client.poll() is None else f'exit {client.returncode}'
                case['notes'] += f'; probe {state} at {time.monotonic() - probe_started:.1f}/{probe_seconds} s'
        finally:
            # Always stop this test's application and verify cleanup before reusing the environment, including after a timeout or interruption.
            cleanup = []
            try:
                if call(command)['finished'] is None:
                    run('stop', {'timeout_seconds': 3}, timeout=25)
            except RUN_ERRORS as error:
                cleanup.append('stop: ' + diagnostic(error))
            finally:
                # The mock accepts cancellation even if the launch finished between the status check and the request.
                try:
                    call(command + '/cancel', {})
                except RUN_ERRORS as error:
                    cleanup.append('cancel: ' + diagnostic(error))
                try:
                    record = wait(launch, 35)
                    if record['finished']['reason'] not in ('exited', 'cancelled'):
                        raise InvalidRun('launch termination unconfirmed')
                    if run('action', {'action': 'list_windows'})['windows']:
                        raise InvalidRun('window survived cleanup')
                    session['clean'] = not cleanup
                    if case.get('status') == 'INVALID':
                        exit_code = next((marker['data'].get('exit_code') for marker in record['markers'] if marker['kind'] == 'result'), None)
                        if isinstance(exit_code, int):
                            case['notes'] += f'; application exit {exit_code}'
                except RUN_ERRORS as error:
                    cleanup.append('verify: ' + diagnostic(error))
            if cleanup:
                case.update(status='INVALID', notes='; '.join([case.get('notes', 'interrupted'), *cleanup]))
            if name == 'mupen64plus':
                case['notes'] = case.get('notes', '') + '; requested Rice video plugin'
        if name == 'dolphin' and case['status'] == 'UNMATCHED':
            reader = FRAME_READER.read_text(encoding='utf8').replace('sys.argv[1]', repr(profile)).replace('sys.argv[2:]', repr([warmup, case['seconds']]))
            frames = run('action', phase='render_log', script=reader)
            if frames.pop('status') == 'measured':
                case.update(frames)
            else:
                case.update(status='INVALID', notes=case['notes'] + '; insufficient Dolphin frame log')
        # Check the negotiated core format after the application closes its private log.
        if name in CORES and session['clean'] and case['status'] == 'UNMATCHED':
            observed = run('action', phase='pixel_format', script=PIXEL_FORMAT.replace('PROFILE', repr(profile)))['format']
            if observed in ('XRGB8888', 'RGB565', '0RGB1555'):
                case['notes'] += '; core format ' + observed
            else:
                observed = None
            if not observed or (name == 'retroarch32' and observed != 'XRGB8888'):
                case.update(status='INVALID', gap_id='G3', notes=case['notes'] + '; expected core format not confirmed')


# IMPLEMENTED: report
def report(sample, output):
    """Save one `sample` in the private run directory `output` and refresh the export."""
    # Append a sanitized row matching testing/results.csv immediately, leaving unknown counters empty and keeping raw evidence private.
    with output.open('a', newline='', encoding='utf8') as stream:
        writer = csv.DictWriter(stream, FIELDS)
        if not stream.tell():
            writer.writeheader()
        writer.writerow(sample)
    # Summarize failures, blocked inputs, unmatched controls and review items by workload and reason without printing secrets or private paths.
    rate = f"{sample['app_fps']} app fps" if sample.get('app_fps') else ''
    print(sample['status'], sample['lane'], sample['pair_id'], rate, sample['notes'], flush=True)

    # Compare only complete matched full samples, reporting median performance ratios and latency differences separately from fast smoke results.
    if sample['sample'] == 3 and sample['status'] == 'PASS':
        with output.open(newline='', encoding='utf8') as stream:
            matched = [row for row in csv.DictReader(stream) if row['pair_id'] == sample['pair_id'] and row['status'] == 'PASS']
        for metric in ('app_fps', 'unique_received_fps', 'capture_to_receipt_ms_p50', 'capture_to_receipt_ms_p95'):
            groups = [{row['sample']: float(row[metric]) for row in matched if row['lane'] == lane and row[metric]} for lane in ('native', 'gamer')]
            if all(set(group) == {'1', '2', '3'} for group in groups):
                native, gamer = [statistics.median(group.values()) for group in groups]
                if native > 0:
                    print(metric, f'{gamer - native:+.2f} ms' if '_ms_' in metric else f'{100 * gamer / native:.1f}% of native')


# OUTLINED: main
def main():
    with measure(STATE, 'matrix', STATE / 'data.img'):
        return run_matrix()


def run_matrix():
    """Run check, fast, full or timed samples and return a status suitable for unattended use."""
    # Discover the host and default test folders, select the requested scope and run the same preflight for all profiles.
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('profile', choices=['check', 'fast', 'full', 'benchmark', 'exhaustive'])
    parser.add_argument('--only', choices=[*ALL_CASES, *STEAM_CONTROLS])
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--lane', choices=['native', 'gamer', 'both'])
    options = parser.parse_args()
    profile = options.profile
    names = [options.only] if options.only else list(FAST if profile == 'fast' else CASES)
    lane = options.lane or ('gamer' if profile == 'fast' or options.only in STEAM_CONTROLS else 'both')
    if options.only in STEAM_CONTROLS and (profile not in ('check', 'fast') or lane != 'gamer'):
        parser.error(f'Use check or fast --only {options.only} with the gamer lane.')
    host = 'darwin-arm64' if MAC else 'windows-x86_64' if WINDOWS else 'linux-' + platform.machine()
    shared, inventory = preflight(host, names)
    directory = BUILD / 'matrix-results'
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    prefix = directory / f'{CANDIDATE}-{host}-{profile}-{lane}-{options.only or "all"}'
    output = prefix.with_suffix('.csv')
    signature = hashlib.sha256()
    for source in (Path(__file__), FRAME_READER, STEAM_CHECK, CONSOLE_SETUP):
        signature.update(source.read_bytes())
    native_digest = None
    if lane != 'gamer' and 'dolphin' in names and present(NATIVE_DOLPHIN):
        native_digest = digest(NATIVE_DOLPHIN)
        signature.update(native_digest.encode())
    for folder in ('Games', 'Emulators', 'Firmware', 'presets', 'Cores', 'Tools'):
        for path in sorted((ROOT / folder).rglob('*')):
            info = path.stat()
            signature.update(str((path, info.st_size, info.st_mtime_ns)).encode())
    signature.update(platform.platform().encode())
    identity = prefix.with_suffix('.sha256')
    previous = set()
    incomplete = False
    if options.resume:
        if not identity.exists() or identity.read_text() != signature.hexdigest() or not output.exists() or profile == 'check' or shared:
            parser.error('No matching checkpoint. Start a new run without --resume.')
        with output.open(newline='', encoding='utf8') as stream:
            for row in csv.DictReader(stream):
                if row['status'] in ('PASS', 'UNMATCHED'):
                    previous.add((row['lane'], row['pair_id'], int(row['sample'])))
                    incomplete |= row['status'] == 'UNMATCHED'
    else:
        if output.exists():
            output.rename(directory / f'{prefix.name}-{time.time_ns()}.csv')
        identity.write_text(signature.hexdigest())
    # For check, export the readiness report and estimated duration without booting a guest or launching an application.
    presets = {}
    folder = ROOT / 'presets'
    for label, shader, preset_hash, shader_hash in (
        ('top-half', 'top-half.slang', 'e78b88093f02b7713a2d26f1122be35f74086522d210adce093b09d276c9a709', 'f26c09abb174b753fdf1de3d2e6bea64554ba8a61ea627769538997b31da5b9d'),
        ('scanline', 'gamer-scanline.slang', '3ea0afc53fc8b5c6297f2d261623a2b93e5b3c38cf087d8a3147a721bd5d6282', '5cd9a44e03707846e5764d0896f95e878df3641d823df7c67e0db79bc6797972'),
    ):
        paths = [folder / (prefix + Path(shader).stem + '.slangp') for prefix in ('', 'TESTAID-')]
        presets[label] = next((path.name for path in paths if present(path) and digest(path) == preset_hash
                               and present(folder / shader) and digest(folder / shader) == shader_hash), '')
        if profile == 'check':
            print(label, 'verified' if presets[label] else 'missing or wrong preset or shader')
    pending = []
    readiness = Counter()
    failed = incomplete
    for selected in (['native', 'gamer'] if lane == 'both' else [lane]):
        done = {(pair, number) for previous_lane, pair, number in previous if previous_lane == selected}
        for data in select_cases(profile, inventory, done, lane):
            case = dict(data, candidate=CANDIDATE, date_utc=datetime.now(timezone.utc).date().isoformat(), host_id=host,
                        host_os=platform.system(), host_arch=platform.machine(), lane=selected)
            name = case['fixture_id']
            # E10 accepts Vulkan only on these hosts. Keep the failed OpenGL path visible without launching it.
            if selected == 'gamer' and (MAC or WINDOWS) and name == 'eden' and case['requested_api'] == 'opengl':
                case.update(status='BLOCKED', notes='E10: Eden 3726c5790d renders a black or banded station on OpenGL', seconds=0)
                report(case, output)
                readiness['blocked'] += 1
                continue
            errors = []
            if selected == 'native':
                if name != 'dolphin' or case['mode'] != 'local' or case['preset'] != 'plain':
                    errors.append('native scene and telemetry not configured')
                elif not native_digest or 'Games' not in inventory[name][0]:
                    errors.append('native Dolphin or base game missing')
                elif host not in DOLPHIN_HASHES or native_digest != DOLPHIN_HASHES[host]['native']:
                    errors.append('unverified native Dolphin 2609b build')
            else:
                errors.extend(shared + inventory[name][1])
                if case['mode'] == 'stream' and not present(PROBE):
                    errors.append('missing Punktfunk probe')
                if name in SINGLE and case['requested_api'] != SINGLE[name]:
                    errors.append('no validated backend recipe for this build')
                if case['speed_limit'] == 'uncapped' and name != 'dolphin':
                    errors.append('uncapped recipe unverified')
                if case['preset'] in ('top-half', 'scanline', 'disabled') and not presets['scanline' if case['preset'] == 'scanline' else 'top-half']:
                    errors.append('preset missing')
            if errors or profile == 'check':
                case.update(status='BLOCKED' if errors else 'UNMATCHED', notes='; '.join(errors) or 'preflight ready; not run', seconds=0)
                report(case, output)
                readiness['blocked' if errors else 'ready'] += 1
                failed |= bool(errors)
            else:
                pending.append(case)
    if profile == 'check':
        print(f'Preflight only: {readiness["ready"]} ready, {readiness["blocked"]} blocked. Host total: {time.monotonic() - started:.1f} s. Export: {output.name}')
    else:
        print(f'{len(pending)} runnable samples; minimum sample time {sum(case["seconds"] for case in pending)} s. Export: {output.name}', flush=True)
    for case in [sample for sample in pending if sample['lane'] == 'native']:
        try:
            with measure(BUILD, f"native {case['pair_id']} {case['sample']}"):
                run_case(case, {'inventory': inventory})
        except RUN_ERRORS as error:
            case.update(status='INVALID', notes=diagnostic(error))
        report(case, output)
        failed |= case['status'] != 'PASS'
    pending = [sample for sample in pending if sample['lane'] == 'gamer']
    if not pending:
        if profile != 'check':
            print(f'Host total: {time.monotonic() - started:.1f} s. Export: {output.name}')
        return int(failed)
    # Reuse a verified boot and probe where safe, isolate trial state and checkpoint every result so an interruption does not lose a batch.
    STATE.mkdir(mode=0o700, exist_ok=True)
    environment = dict(os.environ, PYTHONUTF8='1', NO_COLOR='1', PUNKTFUNK_CONFIG_DIR=str(STATE / 'probe'), PATH=str(UV.parent) + os.pathsep + os.environ['PATH'])
    with ExitStack() as stack:
        # Only a retry pays for the full launch deadline, not every successful case in the first pass.
        allowance = (23 if profile == 'fast' else 53) if options.resume else (20 if WINDOWS else 10)
        session = dict(env=environment, inventory=inventory, cached={}, clean=True, presets=presets, probe_allowance=allowance)
        try:
            session['address'] = connect(stack, environment)
        except RUN_ERRORS as error:
            session['clean'] = False
            print('Startup failed:', diagnostic(error))
        # Continue independent cases after a failure and stop the affected group if cleanup or measurement integrity fails.
        for case in sorted(pending, key=lambda row: (row['preset'] != 'plain', row['refresh_hz'] or 0)):
            if not session['clean'] or not storage_ready():
                case.update(status='BLOCKED', notes=SPACE_WARNING if session['clean'] else 'environment unavailable', seconds=0)
            else:
                try:
                    with measure(STATE, f"guest {case['pair_id']} {case['sample']}", STATE / 'data.img'):
                        run_case(case, session)
                except RUN_ERRORS as error:
                    case.update(status='INVALID', notes=diagnostic(error))
            report(case, output)
            failed |= case['status'] != 'PASS'
    # Release only resources this run started and report the export location and a nonzero exit for failed or incomplete required checks.
    print(f'Host total: {time.monotonic() - started:.1f} s. Export: {output.name}')
    return int(failed or (STATE / 'environment.json').exists())


if __name__ == '__main__':
    sys.exit(main())
