#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Run a test suite on a target machine and record the result.

    run.py --suite artifacts/tests-<image> --host <name> [--out DIR] [--json FILE]

One flow for every backend: pack the suite with SHA256SUMS, deliver it, check
it on the target, run smoke-runner, collect the logs, and write a runtime
result (schema 1, the format of docs/results/).

Hosts are named in scripts/run/hosts.local.json, which is not tracked (copy
hosts.example.json). Built in, without any configuration:

    docker:<distro>     a stock container: centos-7, ubuntu-16.04,
                        ubuntu-18.04, ubuntu-24.04, debian-13, fedora-latest,
                        arch-latest; ubuntu-10.04-i386 (a local image,
                        scripts/run/lucid-i386-image.sh), ubuntu-16.04-i386,
                        debian-12-i386 for i386 suites and centos-7-arm64,
                        ubuntu-14.04-arm64, ubuntu-16.04-arm64, debian-12-arm64
                        for arm64 ones (Xvfb inside; the runtime libraries
                        a desktop has are installed first)
    qemu:<distro>       an old distribution's userland booted in QEMU under a
                        current kernel, for systems a container host cannot
                        run (64-bit glibc before 2.14 needs the vsyscall
                        page): centos-5-x86_64, debian-4-amd64
    local               this machine, in the current session

Backends in hosts.local.json:

    ssh       {"backend": "ssh", "os": "linux"|"macos", "target": "user@host",
               "ssh_options": ["-i", "key", ...]}
    vmware    {"backend": "vmware", "os": "linux"|"windows", "vmx": "...",
               "user": "...", "password_env": "VAR"}; "direct": true on
               Windows 9x and NT 4 starts smoke-runner.exe without a shell;
               "encrypted": true, "vm_password_env": "VAR" for a VM
               encrypted in VMware (a Windows 11 guest with a virtual TPM)
    virtualbox{"backend": "virtualbox", "os": "linux", "vm": "name",
               "user": "...", "password_env": "VAR"}

A guest or VM password is never stored: it is read from the environment
variable password_env (vm_password_env) names, or asked for on the terminal.
"""
import argparse
import datetime
import getpass
import hashlib
import io
import json
import os
import platform
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/build'))
sys.path.insert(0, str(ROOT / 'scripts/run'))
from desktop_targets import BIN_TARGETS, TARGETS, image_of
import desktop_release
from desktop_report import expected_apps, parse_report

HOSTS = Path(__file__).with_name('hosts.local.json')
SKIP_SUFFIXES = ('.log', '.json', '.gz', '.sha256')
SKIP_NAMES = ('runner-exit.txt', 'checksums-result.txt', 'files.lst', 'smoke-report.txt', 'SHA256SUMS', 'README.txt', 'build-inputs.json')

DOCKER = {
    'centos-7': ('centos:7.9.2009', 'rhel'),
    'ubuntu-16.04': ('ubuntu:16.04', 'debian'),
    'ubuntu-18.04': ('ubuntu:18.04', 'debian'),
    'ubuntu-24.04': ('ubuntu:24.04', 'debian'),
    'debian-13': ('debian:trixie', 'debian'),
    'fedora-latest': ('fedora:latest', 'fedora'),
    'arch-latest': ('archlinux:latest', 'arch'),
    # 32-bit userlands for the i386 suites (run with --platform linux/386).
    'ubuntu-16.04-i386': ('i386/ubuntu:16.04', 'debian', 'linux/386'),
    # Lucid itself: a local image (scripts/run/lucid-i386-image.sh), since
    # Docker Hub's ubuntu:10.04 is in a format containerd no longer reads.
    'ubuntu-10.04-i386': ('longreach/ubuntu:10.04-i386', 'lucid', 'linux/386'),
    'debian-12-i386': ('i386/debian:12', 'debian', 'linux/386'),
    # The arm64 floors, emulated on an x86 host (binfmt/QEMU).
    'centos-7-arm64': ('arm64v8/centos:7', 'rhel', 'linux/arm64'),
    'ubuntu-14.04-arm64': ('arm64v8/ubuntu:14.04', 'trusty', 'linux/arm64'),
    'ubuntu-16.04-arm64': ('arm64v8/ubuntu:16.04', 'debian', 'linux/arm64'),
    'debian-12-arm64': ('arm64v8/debian:12', 'debian', 'linux/arm64'),
}
# The libraries a desktop has: Xlib for Qt 4, xcb for Qt 5/6. Installing both
# costs little and keeps the backend independent of the suite.
PACKAGES = {
    'debian': ('libgl1 libx11-6 libxext6 libxrender1 libsm6 libice6 libfontconfig1 libfreetype6 '
               'libx11-xcb1 libxcb1 libxcb-glx0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-randr0 '
               'libxcb-render-util0 libxcb-render0 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-xfixes0 '
               'libxcb-xkb1 libxkbcommon0 libxkbcommon-x11-0 fonts-dejavu-core xvfb xauth ca-certificates'),
    'rhel': ('mesa-libGL mesa-libEGL mesa-dri-drivers libX11 libXext libXrender libSM libICE fontconfig freetype libX11-xcb libxcb '
             'xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm libxkbcommon libxkbcommon-x11 '
             'dejavu-sans-fonts xorg-x11-server-Xvfb'),
    'fedora': ('mesa-libGL mesa-libEGL libglvnd-opengl libX11 libXext libXrender libSM libICE fontconfig freetype '
               'libX11-xcb libxcb xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil '
               'xcb-util-wm libxkbcommon libxkbcommon-x11 dejavu-sans-fonts xorg-x11-server-Xvfb'),
    # Ubuntu 10.04 and 14.04: older names, and no xkbcommon-x11 (the kit builds
    # xkbcommon statically for both).
    'lucid': ('libgl1-mesa-glx libx11-6 libxext6 libxrender1 libsm6 libice6 libfontconfig1 libfreetype6 '
              'libx11-xcb1 libxcb1 ttf-dejavu-core xvfb xauth ca-certificates'),
    'trusty': ('libgl1-mesa-glx libegl1-mesa libx11-6 libxext6 libxrender1 libsm6 libice6 libfontconfig1 '
               'libfreetype6 libx11-xcb1 libxcb1 libxcb-glx0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 '
               'libxcb-randr0 libxcb-render-util0 libxcb-render0 libxcb-shape0 libxcb-shm0 libxcb-sync1 '
               'libxcb-xfixes0 libxcb-xkb1 fonts-dejavu-core xvfb xauth ca-certificates'),
    'arch': ('mesa libglvnd libx11 libxext libxrender libsm libice fontconfig freetype2 libxcb '
             'xcb-util-cursor xcb-util-image xcb-util-keysyms xcb-util-renderutil xcb-util-wm '
             'libxkbcommon libxkbcommon-x11 ttf-dejavu xorg-server-xvfb'),
}
INSTALL = {
    # Libraries whose names differ between releases (libegl1 and libwayland-egl1
    # from Ubuntu 18.04 on, the -mesa packages before) or that only newer ones
    # have are installed one by one where they exist.
    'debian': ('apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends {p} >/dev/null'
               ' && for x in libegl1 libegl1-mesa libgbm1 libdrm2 libxcb-cursor0 libbrotli1'
               ' libwayland-client0 libwayland-cursor0 libwayland-server0 libwayland-egl1 libwayland-egl1-mesa; do'
               ' DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends $x >/dev/null 2>&1 || true; done'),
    'rhel': ("sed -i -e 's|^mirrorlist=|#mirrorlist=|' -e 's|^#baseurl=http://mirror.centos.org|baseurl=http://vault.centos.org|' "
             '/etc/yum.repos.d/CentOS-*.repo && yum install -y -q {p} >/dev/null'),
    'lucid': 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends {p} >/dev/null',
    'trusty': 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends {p} >/dev/null',
    'fedora': 'dnf install -y -q {p} >/dev/null',
    'arch': 'pacman -Sy --noconfirm --needed {p} >/dev/null',
}

# qemu guests: the image whose userland is booted, and the setup the guest
# runs with networking up. CentOS 5's own vault redirects to HTTPS, which its
# SSL cannot reach any more, so the packages come from kernel.org's copy; the
# image's libselinux is the centosplus build, so that repository is needed for
# the policy tools Xvfb's fonts pull in.
QEMU = {
    'centos-5-x86_64': ('centos:5', 'rhel5'),
    'debian-4-amd64': ('debian/eol:etch', 'debian-old'),
}
QEMU_SETUP = {
    'rhel5': r'''set -e
rm -f /etc/yum.repos.d/*.repo
v=http://archive.kernel.org/centos-vault/5.11
cat > /etc/yum.repos.d/vault.repo <<EOF
[base]
name=CentOS 5.11 base
baseurl=$v/os/\$basearch/
gpgcheck=0
exclude=*.i386 *.i686
[updates]
name=CentOS 5.11 updates
baseurl=$v/updates/\$basearch/
gpgcheck=0
exclude=*.i386 *.i686
[centosplus]
name=CentOS 5.11 centosplus
baseurl=$v/centosplus/\$basearch/
gpgcheck=0
includepkgs=libselinux*
EOF
yum -y -q install mesa-libGL libX11 libXext libXrender libSM libICE fontconfig freetype \
    xorg-x11-server-Xvfb xorg-x11-fonts-base xorg-x11-fonts-misc dejavu-lgc-fonts
''',
    # The image's sources already point at archive.debian.org, whose signing
    # keys have long expired. etch's coreutils has no sha256sum; the guest
    # checks the suite with Perl's shasum instead.
    'debian-old': r'''set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --force-yes libgl1-mesa-glx libx11-6 libxext6 libxrender1 libsm6 libice6 \
    libfontconfig1 libfreetype6 xvfb xfonts-base ttf-dejavu libdigest-sha-perl
''',
}

# Run in a Linux guest from the suite directory: find the user's X session,
# run the suite on it, keep the reports.
LINUX_RUN = r'''
set -u
session=$(pgrep -u "$(id -u)" -n -x gnome-session || pgrep -u "$(id -u)" -n -x xfce4-session \
          || pgrep -u "$(id -u)" -n -x cinnamon-session || pgrep -u "$(id -u)" -n -x mate-session || true)
if [ -n "$session" ]; then
    eval "$(tr '\0' '\n' < /proc/$session/environ | grep -E '^(DISPLAY|XAUTHORITY)=' | sed 's/^/export /')"
fi
export DISPLAY=${DISPLAY:-:0}
{ uname -a; cat /etc/os-release 2>/dev/null || cat /etc/lsb-release; ldd --version 2>&1 | head -1; } > system.txt 2>&1
./smoke-runner {args} > runner.log 2>&1; echo "$?" > runner-exit.txt
'''
MACOS_RUN = r'''
{ sw_vers; uname -a; } > system.txt 2>&1
runner=./smoke-runner
[ -x "$runner" ] || runner=./smoke-runner.app/Contents/MacOS/smoke-runner
"$runner" {args} > runner.log 2>&1; echo "$?" > runner-exit.txt
'''


def suite_files(suite):
    for path in sorted(suite.iterdir()):
        if path.name in SKIP_NAMES or path.name.endswith(SKIP_SUFFIXES) or path.name.startswith('smoke-'):
            if path.name != 'smoke-runner' and not path.name.startswith('smoke-runner.'):
                continue
        yield path


def suite_path(suite, manifest):
    if (manifest or {}).get('image') in {image_of(name, 'qt4-fixed') for name in BIN_TARGETS}:
        if suite.name != 'bin':
            child = suite / 'bin'
            if child.is_symlink() or not child.is_dir() or child.resolve().parent != suite.resolve():
                raise ValueError('Missing or linked Qt4 suite directory')
            return child
    return suite


def pack(suite, manifest=None):
    """Hash the bytes sent to each guest, including regular files inside bundles."""
    suite = suite_path(suite, manifest)
    sums = []
    buffer = io.BytesIO()
    if (manifest or {}).get('image') in desktop_release.LEGACY_ARCHIVES:
        entries = desktop_release.legacy_bundles(suite, manifest)
        with tarfile.open(fileobj=buffer, mode='w:gz') as tar:
            for name, data in sorted(entries.items()):
                info = tarfile.TarInfo(name)
                info.mode, info.size = 0o755, len(data)
                tar.addfile(info, io.BytesIO(data))
                sums.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
            data = ''.join(sums).encode()
            info = tarfile.TarInfo('SHA256SUMS')
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        return buffer.getvalue(), ''.join(sums)
    records = (manifest or {}).get('artifact', {}).get('files')
    recorded = None
    if records is not None:
        prefix = 'bin/' if suite.name == 'bin' else ''
        selected = [(r['path'][len(prefix):], r['sha256']) for r in records if r['path'].startswith(prefix)]
        recorded = dict(selected)
        if not recorded or len(selected) != len(recorded):
            raise ValueError('Missing or duplicate payload records')
    with tarfile.open(fileobj=buffer, mode='w:gz') as tar:
        for entry in suite_files(suite):
            paths = [entry]
            if entry.is_dir() and not entry.is_symlink():
                paths.extend(sorted(entry.rglob('*')))
            for path in paths:
                name = path.relative_to(suite).as_posix()
                if recorded is not None and name not in recorded:
                    continue
                info = tar.gettarinfo(str(path), arcname=name)
                if info is None or any(c in name for c in '\r\n\\'):
                    raise ValueError(f'Unsupported suite entry: {name}')
                info.mode = 0o755
                if info.isfile():
                    data = path.read_bytes()
                    info.size = len(data)
                    sums.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
                    tar.addfile(info, io.BytesIO(data))
                elif info.isdir() or info.issym() or info.islnk():
                    tar.addfile(info)
                else:
                    raise ValueError(f'Unsupported suite entry: {name}')
        if recorded is not None and recorded != {line[66:-1]: line[:64] for line in sums}:
            raise ValueError('Guest payload does not match the export manifest')
        data = ''.join(sums).encode()
        info = tarfile.TarInfo('SHA256SUMS')
        info.size = len(data)
        info.mtime = int(time.time())
        tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue(), ''.join(sums)


def payload(host, suite):
    return host['_payload'] if '_payload' in host else pack(suite)[0]


def save_exit(out, code):
    (out / 'runner-exit.txt').write_text(str(code) + '\n', encoding='ascii')


def password(host, key='password_env', prompt=None):
    name = host.get(key)
    if name and os.environ.get(name):
        return os.environ[name]
    if not sys.stdin.isatty():
        raise SystemExit(f'set {name or f"the {key} variable"} or run on a terminal')
    return getpass.getpass(prompt or f"password of {host.get('user')} in the guest: ")


def container_image(image, platform_args):
    # Preserve the normal pull-if-missing behavior, then run the immutable
    # local object even if the tag moves before docker run.
    inspect = ['docker', 'image', 'inspect', image]
    result = subprocess.run(inspect, capture_output=True, text=True)
    if result.returncode:
        subprocess.run(['docker', 'pull', *platform_args, image], check=True)
        result = subprocess.run(inspect, capture_output=True, text=True, check=True)
    metadata, = json.loads(result.stdout)
    image_id = metadata['Id']
    if not re.fullmatch('sha256:[0-9a-f]{64}', image_id):
        raise ValueError(f'Cannot resolve container image {image}')
    return dict(tag=image, image_id=image_id, repo_digests=metadata.get('RepoDigests') or [],
                platform=platform_args[-1] if platform_args else None)


def run_docker(host, suite, out, runner_args):
    image, family, *platform = DOCKER[host['distro']]
    data = payload(host, suite)
    (out / 'suite.tar.gz').write_bytes(data)
    packages = ' '.join([PACKAGES[family]] + host.get('packages', []))
    script = (INSTALL[family].format(p=packages) + ' || { echo INSTALL FAILED; exit 3; }\n'
              '[ -s /etc/machine-id ] || tr -d - < /proc/sys/kernel/random/uuid > /etc/machine-id\n'
              'mkdir /tmp/run && cd /tmp/run && tar -xzf /out/suite.tar.gz && rm /out/suite.tar.gz\n'
              'sha256sum -c SHA256SUMS > /out/checksums.log 2>&1 || { echo CHECKSUM FAILED; exit 4; }\n'
              'cp SHA256SUMS /out/smoke-checksums.log && chmod -R u+x . || exit 4\n'
              '{ cat /etc/os-release /etc/lsb-release 2>/dev/null; ldd --version 2>&1 | head -1; } > /out/system.txt\n'
              'Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp > /out/xvfb.log 2>&1 &\n'
              # Under load Xvfb can take longer than a fixed pause to listen.
              'for i in $(seq 30); do [ -e /tmp/.X11-unix/X99 ] && break; sleep 1; done\n'
              f'DISPLAY=:99 ./smoke-runner {shlex.join(shlex.split(runner_args))} > /out/runner.log 2>&1; echo "$?" > /out/runner-exit.txt\n'
              'cp smoke-*.log smoke-*.txt /out/ || exit 5\n')
    platform_args = ['--platform', platform[0]] if platform else []
    identity = host['_container'] = container_image(image, platform_args)
    result = subprocess.run(['docker', 'run', '--rm', *platform_args, '-v', f'{out.resolve()}:/out',
                             identity['image_id'],
                             'bash', '-c', script],
                            capture_output=True, text=True)
    (out / 'docker.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        save_exit(out, result.returncode)
    extra = ' plus ' + ', '.join(host['packages']) if host.get('packages') else ''
    return (f'container {image}{extra}',
            'suite unpacked in a stock container and checked by SHA256; smoke-runner under Xvfb')


def run_qemu(host, suite, out, runner_args):
    image, family = QEMU[host['distro']]
    tools = 'longreach-run-qemu'
    # The base image and the apt snapshot as for the build images.
    args = [arg for name in ('BASE_REGISTRY', 'APT_SNAPSHOT') if os.environ.get(name)
            for arg in ('--build-arg', f'{name}={os.environ[name]}')]
    built = subprocess.run(['docker', 'build', '-q', *args, '--build-context',
                            f'build-scripts={ROOT / "scripts/build"}', '-t', tools,
                            str(Path(__file__).with_name('qemu'))], capture_output=True, text=True)
    if built.returncode:
        sys.exit(f'building the {tools} image failed:\n{built.stdout}{built.stderr}')
    data = payload(host, suite)
    (out / 'suite.tar.gz').write_bytes(data)
    (out / 'setup.sh').write_text(QEMU_SETUP[family], encoding='utf-8', newline='\n')
    (out / 'runner-args').write_text(runner_args + '\n', encoding='utf-8', newline='\n')
    container = subprocess.run(['docker', 'create', image], check=True, capture_output=True, text=True).stdout.strip()
    try:
        # The image's file system goes straight into the tools container.
        export = subprocess.Popen(['docker', 'export', container], stdout=subprocess.PIPE)
        result = subprocess.run(['docker', 'run', '--rm', '-i', '-v', f'{out.resolve()}:/out', tools,
                                 'bash', '/opt/qemu/boot.sh'], stdin=export.stdout, capture_output=True, text=True)
        export.stdout.close()
        export_status = export.wait()
    finally:
        subprocess.run(['docker', 'rm', container], capture_output=True)
    (out / 'docker.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode or export_status:
        save_exit(out, result.returncode or export_status)
    for name in ('suite.tar.gz', 'runner-args'):
        (out / name).unlink(missing_ok=True)
    return (f'QEMU, {image} userland under a current kernel',
            'suite unpacked in the guest and checked by SHA256; smoke-runner under Xvfb')


def guest_workspace(host):
    """Allocate a private child. The configured directory belongs to the user."""
    base = host.get('dir', '/tmp/qtkit-run')
    if (not base.startswith('/') or '..' in base.split('/') or not base.strip('/.')
            or any(c in base for c in '\r\n\0')):
        raise SystemExit('Guest dir must be an absolute, non-root Unix path without ..')
    token = uuid.uuid4().hex
    directory = base.rstrip('/') + '/run-' + token
    quoted = shlex.quote(directory)
    prepare = (f'umask 077 && mkdir -p {shlex.quote(base)} && mkdir {quoted} && '
               f'printf %s {token} > {quoted}/.run-id')
    enter = (f'cd {quoted} && test "$(cat .run-id)" = {token} || exit 1\n')
    return directory, prepare, enter


def verify_mac_readback(sent, received):
    # Old Mac OS X installations may lack both sha256sum and shasum.
    with tarfile.open(fileobj=io.BytesIO(sent), mode='r:gz') as archive:
        sums = archive.extractfile('SHA256SUMS').read()
    expected = {line[66:]: line[:64] for line in sums.decode().splitlines()}
    actual = {}
    with tarfile.open(fileobj=io.BytesIO(received), mode='r:') as archive:
        for entry in archive:
            name = entry.name.removeprefix('./')
            if entry.isdir() or name == '.run-id':
                continue
            if not entry.isfile() or name in actual:
                raise ValueError('unexpected legacy Mac readback entry')
            actual[name] = hashlib.sha256(archive.extractfile(entry).read()).hexdigest()
    if not expected or actual.pop('SHA256SUMS', None) != hashlib.sha256(sums).hexdigest() or actual != expected:
        raise ValueError('legacy Mac payload differs from export')
    return sums


def run_ssh(host, suite, out, runner_args):
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20', '-o', 'ServerAliveInterval=30',
           *host.get('ssh_options', []), host['target']]
    data = payload(host, suite)
    _, prepare, enter = guest_workspace(host)
    unpack = prepare + ' || exit 1\n' + enter + 'tar -xzf - && '
    readback = host.get('_legacy_mac') and host.get('os') == 'macos'
    if readback:
        subprocess.run(ssh + [unpack + 'chmod -R u+x .'], input=data, check=True)
        archive = subprocess.run(ssh + [enter + 'tar -cf - .'], capture_output=True, check=True).stdout
        sums = verify_mac_readback(data, archive)
    else:
        subprocess.run(ssh + [unpack +
                              '(sha256sum -c SHA256SUMS 2>/dev/null || shasum -a 256 -c SHA256SUMS) > checksums.log 2>&1 && '
                              'cp SHA256SUMS smoke-checksums.log && chmod -R u+x .'], input=data, check=True)
    body = (MACOS_RUN if host.get('os') == 'macos' else LINUX_RUN).replace('{args}', shlex.join(shlex.split(runner_args)))
    subprocess.run(ssh + [enter + 'sh -s'], input=body.encode(), check=True)
    logs = subprocess.run(ssh + [enter + 'tar -czf - *.log *.txt'], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(logs), mode='r:gz') as tar:
        tar.extractall(out, filter='data')
    if readback:
        (out / 'smoke-checksums.log').write_bytes(sums)
        return host.get('description', host['target']), 'SSH host SHA256 readback before smoke-runner'
    return host.get('description', host['target']), 'suite copied over SSH and checked by SHA256; smoke-runner over SSH'


def vmrun(host, *args, check=True):
    tool = host.get('vmrun', r'C:\Program Files\VMware\VMware Workstation\vmrun.exe')
    cmd = [tool, '-T', 'ws', *(['-vp', host['_vm_password']] if host.get('_vm_password') else []),
           '-gu', host['user'], '-gp', host['_password'], *args]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f'vmrun {args[0]} failed: {result.stdout.strip()} {result.stderr.strip()}')
    return result


def run_vmware(host, suite, out, runner_args):
    if host.get('encrypted'):
        host['_vm_password'] = password(host, 'vm_password_env', 'password of the encrypted VM: ')
    host['_password'] = password(host)
    vmx = host['vmx']
    if host.get('os') == 'windows':
        base = host.get('dir', r'C:\qtkit-run').rstrip('\\/')
        cmd = host.get('cmd', r'C:\WINDOWS\system32\cmd.exe')
        vmrun(host, 'createDirectoryInGuest', vmx, base, check=False)
        # A fresh 8.3-compatible directory also works on Windows 9x/NT4.
        # Never collect a previous run's report after a loader/Tools error.
        directory = base + '\\r' + uuid.uuid4().hex[:7]
        vmrun(host, 'createDirectoryInGuest', vmx, directory)
        with tempfile.TemporaryDirectory() as tmp:
            with tarfile.open(fileobj=io.BytesIO(payload(host, suite)), mode='r:gz') as tar:
                tar.extractall(tmp, filter='data')
            received = {}
            for path in suite_files(Path(tmp)):
                if path.is_file():
                    vmrun(host, 'copyFileFromHostToGuest', vmx, str(path), f'{directory}\\{path.name}')
                    if host.get('_release'):
                        copy = Path(tmp) / 'received' / path.name
                        copy.parent.mkdir(exist_ok=True)
                        vmrun(host, 'copyFileFromGuestToHost', vmx, f'{directory}\\{path.name}', str(copy))
                        received[path.name] = hashlib.sha256(copy.read_bytes()).hexdigest()
            if host.get('_release'):
                verify_received(Path(tmp), received, out)
        if host.get('direct'):
            # Windows 9x has COMMAND.COM (no && or cd /d), and NT 4's Tools
            # return early from cmd /c: start the runner itself, which writes
            # smoke-report.txt next to its executable.
            launched = vmrun(host, 'runProgramInGuest', vmx, f'{directory}\\smoke-runner.exe', *runner_args.split(),
                  check=False)  # a failed application is a non-zero exit, not a vmrun error
        else:
            launched = vmrun(host, 'runProgramInGuest', vmx, '-interactive', cmd,
                  f'/c cd /d "{directory}" && smoke-runner.exe {runner_args} > runner.log 2>&1', check=False)
        logs = ['smoke-report.txt', 'runner.log']
        if host.get('_release'):
            logs += ['smoke-release.txt', 'smoke-cpp23.log']
        for name in logs:
            vmrun(host, 'copyFileFromGuestToHost', vmx, f'{directory}\\{name}', str(out / name), check=False)
        save_exit(out, launched.returncode)
        (out / 'launch.log').write_text(
            f'exit={launched.returncode}\n{launched.stdout}{launched.stderr}', encoding='utf-8')
        if not (out / 'smoke-report.txt').is_file():
            raise SystemExit(f'No report from the new VMware run (launch exit {launched.returncode}); see {out}')
        return host.get('description', vmx), 'suite copied to a new guest directory with vmrun; smoke-runner.exe run in the logged-in session'
    data = payload(host, suite)
    directory, prepare, enter = guest_workspace(host)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'suite.tar.gz'
        archive.write_bytes(data)
        vmrun(host, 'runScriptInGuest', vmx, '/bin/sh', prepare)
        vmrun(host, 'copyFileFromHostToGuest', vmx, str(archive), f'{directory}/suite.tar.gz')
    vmrun(host, 'runScriptInGuest', vmx, '/bin/sh',
          enter + 'tar -xzf suite.tar.gz && rm suite.tar.gz && sha256sum -c SHA256SUMS > checksums.log 2>&1 && cp SHA256SUMS smoke-checksums.log && chmod -R u+x . && printf SHA256_OK > checksums-result.txt')
    # Require a copied positive result before launching any application,
    # independently of how VMware Tools propagates the guest exit status.
    verified = out / 'checksums-result.txt'
    vmrun(host, 'copyFileFromGuestToHost', vmx, f'{directory}/checksums-result.txt', str(verified))
    if verified.read_text().strip() != 'SHA256_OK':
        raise SystemExit('Guest SHA256 verification did not succeed; suite was not run')
    vmrun(host, 'runScriptInGuest', vmx, '/bin/sh',
          enter + 'test "$(cat checksums-result.txt)" = SHA256_OK || exit 1\n'
          + LINUX_RUN.replace('{args}', shlex.join(shlex.split(runner_args))), check=False)
    vmrun(host, 'runScriptInGuest', vmx, '/bin/sh', enter + 'ls *.log *.txt > files.lst')
    vmrun(host, 'copyFileFromGuestToHost', vmx, f'{directory}/files.lst', str(out / 'files.lst'))
    for name in (out / 'files.lst').read_text().split():
        vmrun(host, 'copyFileFromGuestToHost', vmx, f'{directory}/{name}', str(out / name), check=False)
    return host.get('description', vmx), 'suite copied with vmrun and checked by SHA256; smoke-runner on the logged-in X session'


def vbox(host, command, *args, check=True):
    # Common options must precede the -- introducing the guest's argv.
    cmd = ['VBoxManage', 'guestcontrol', host['vm'], command,
           '--username', host['user'], '--password', host['_password'], *args]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise SystemExit(f'VBoxManage {command} failed: {result.stderr.strip()}')
    return result


def run_virtualbox(host, suite, out, runner_args):
    if host.get('os', 'linux') != 'linux':
        raise SystemExit('The VirtualBox backend supports Linux guests; use VMware for Windows')
    host['_password'] = password(host)
    directory, prepare, enter = guest_workspace(host)
    data = payload(host, suite)
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'suite.tar.gz'
        archive.write_bytes(data)
        vbox(host, 'run', '--exe', '/bin/sh', '--', '/bin/sh', '-c', prepare)
        vbox(host, 'copyto', str(archive), f'{directory}/suite.tar.gz')
    vbox(host, 'run', '--exe', '/bin/sh', '--', '/bin/sh', '-c',
         enter + 'tar -xzf suite.tar.gz && sha256sum -c SHA256SUMS > checksums.log 2>&1 && cp SHA256SUMS smoke-checksums.log && chmod -R u+x . || exit 1\n'
         + LINUX_RUN.replace('{args}', shlex.join(shlex.split(runner_args))), check=False)
    for name in ('smoke-report.txt', 'runner.log', 'runner-exit.txt', 'system.txt', 'checksums.log',
                 'smoke-checksums.log', 'smoke-release.txt', 'smoke-cpp23.log'):
        vbox(host, 'copyfrom', f'{directory}/{name}', str(out / name), check=False)
    return host.get('description', host['vm']), 'suite copied with VBoxManage guestcontrol; smoke-runner on the X session'


def verify_received(directory, received, out):
    sums = (directory / 'SHA256SUMS').read_bytes()
    entries = sums.decode().splitlines()
    expected = {line[66:]: line[:64] for line in entries if line[64:66] == '  '}
    if not received or len(entries) != len(expected) or received != expected:
        raise ValueError('received payload differs before launch')
    (out / 'smoke-checksums.log').write_bytes(sums)


def run_local(host, suite, out, runner_args):
    """The suite on this machine, in a copy under the log directory."""
    data = payload(host, suite)
    work = out / 'suite'
    work.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as tar:
        tar.extractall(work, filter='data')
    runner = work / ('smoke-runner.exe' if os.name == 'nt' else 'smoke-runner')
    if not runner.is_file() and os.name != 'nt':
        runner = work / 'smoke-runner.app/Contents/MacOS/smoke-runner'
    if host.get('_release'):
        received = {p.relative_to(work).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in work.rglob('*') if p.is_file() and p != work / 'SHA256SUMS'}
        verify_received(work, received, out)
    with open(out / 'runner.log', 'w', encoding='utf-8', errors='replace') as log:
        launch = subprocess.run([str(runner), *shlex.split(runner_args)], cwd=work, stdout=log, stderr=subprocess.STDOUT)
        save_exit(out, launch.returncode)
    for path in work.glob('smoke-*'):
        if path.suffix in ('.txt', '.log'):
            shutil.copy2(path, out / path.name)
    if os.name == 'nt':
        info = subprocess.run(['cmd', '/c', 'ver'], capture_output=True, text=True).stdout.strip()
    else:
        info = subprocess.run(['uname', '-a'], capture_output=True, text=True).stdout.strip()
    (out / 'system.txt').write_text(info + '\n', encoding='utf-8')
    return f'this machine ({platform.platform()})', 'suite unpacked locally and smoke-runner run in the current session'


BACKENDS = {'docker': run_docker, 'qemu': run_qemu, 'ssh': run_ssh, 'vmware': run_vmware, 'virtualbox': run_virtualbox,
            'local': run_local}


def suite_manifest(suite):
    path = suite / 'manifest.json'
    if suite.name == 'bin' and not path.exists():
        path = suite.parent / 'manifest.json'
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}


def omit_gl_gallery(manifest, hashes):
    if manifest.get('licensing', {}).get('profile') != 'lgpl-friendly':
        return False
    images = {image_of(name, 'lgpl-friendly') for name in TARGETS
              if name.startswith(('qt5-linux-', 'qt6-linux-'))}
    if manifest.get('image') not in images:
        return False
    expected = expected_apps(omit_gl=True) | {'smoke-runner'}
    files = manifest.get('artifact', {}).get('binaries', [])
    recorded = {item['name']: item['sha256'] for item in files}
    return (len(files) == len(expected) and set(recorded) == expected
            and recorded == hashes)


def result(out, suite, sums, target, guest, method, runner_args='', manifest=None, release=False):
    report = out / 'smoke-report.txt'
    text = report.read_text(errors='replace') if report.is_file() else ''
    hashes = {}
    for line in sums.splitlines():
        digest, _, name = line.partition('  ')
        if not name or name in hashes or not re.fullmatch('[a-f0-9]{64}', digest):
            raise ValueError('Malformed suite checksum list')
        hashes[name] = digest
    omit_gl = omit_gl_gallery(manifest or {}, hashes)
    ok, summary, apps, missing = parse_report(text, runner_args, omit_gl)
    status = out / 'runner-exit.txt'
    exit_text = status.read_text().strip() if status.is_file() else ''
    code = int(exit_text) if re.fullmatch(r'-?\d+', exit_text) else None
    required = expected_apps(runner_args, omit_gl) | {'smoke-runner'}
    unhashed = sorted(name for name in required if not any(path in hashes for path in
                       (name, name + '.exe', f'{name}.app/Contents/MacOS/{name}')))
    manifest = manifest or {}
    proof = None
    if release:
        if desktop_release.validate_export(manifest, runner_args) != target:
            raise ValueError('release target differs from the SDK')
        if manifest['image'] in desktop_release.LEGACY_ARCHIVES:
            entries = desktop_release.legacy_bundles(suite, manifest)
            expected = {name: hashlib.sha256(data).hexdigest() for name, data in entries.items()}
        else:
            prefix = 'bin/' if suite.name == 'bin' else ''
            rows = [r for r in manifest['artifact']['files'] if r['path'].startswith(prefix)]
            expected = {r['path'][len(prefix):]: r['sha256'] for r in rows}
            if len(expected) != len(rows):
                raise ValueError('duplicate release inventory entries')
        if hashes != expected:
            raise ValueError('received inventory differs from manifest')
        proof = desktop_release.evidence(out, sums)
    ok = ok and code == 0 and not unhashed and (not release or proof['verified'])
    system = (out / 'system.txt').read_text(errors='replace').strip() if (out / 'system.txt').is_file() else ''
    return {'schema_version': 2, 'release': release, 'release_evidence': proof,
            'source': manifest.get('git'), 'sdk': {'image': manifest.get('image'), 'image_id': manifest.get('image_id')},
            'images': manifest.get('images', []), 'licensing': manifest.get('licensing'),
            'suite_sha256': hashlib.sha256(sums.encode()).hexdigest() if sums else None,
            'date': datetime.date.today().isoformat(), 'target': target,
            'status': 'PASS' if ok else 'FAIL', 'image': (manifest or {}).get('image', suite.name.removeprefix('tests-')),
            'runner_exit': code, 'missing_checksums': unhashed,
            'guest': {'os': system.splitlines()[0] if system else '', 'system': system, 'vm': guest, 'method': method},
            'summary': summary, 'applications': apps, 'missing_applications': missing,
            'executables_sha256': dict(sorted(hashes.items()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--suite', type=Path, required=True)
    parser.add_argument('--host', required=True)
    parser.add_argument('--out', type=Path, help='new directory for the logs (default build/runs/<suite>__<host>)')
    parser.add_argument('--json', type=Path, help='write the runtime result here as well')
    parser.add_argument('--target', default='', help='what was run, for the result (default: the suite name)')
    parser.add_argument('--runner-args', default='--timeout=900')
    parser.add_argument('--release', action='store_true',
                        help='require clean SDK provenance, guest receipts and a separate C++23 run')
    parser.add_argument('--packages', default='',
                        help='docker hosts: more packages to install, space-separated (for the optional '
                             'libraries, such as GStreamer or PulseAudio, that the suite then finds)')
    args = parser.parse_args()
    if args.host == 'local':
        host = {'backend': 'local'}
    elif args.host.startswith('docker:'):
        host = {'backend': 'docker', 'distro': args.host.split(':', 1)[1], 'packages': args.packages.split()}
        if host['distro'] not in DOCKER:
            parser.error('docker hosts: ' + ', '.join(sorted(DOCKER)))
    elif args.host.startswith('qemu:'):
        host = {'backend': 'qemu', 'distro': args.host.split(':', 1)[1]}
        if host['distro'] not in QEMU:
            parser.error('qemu hosts: ' + ', '.join(sorted(QEMU)))
    else:
        hosts = json.loads(HOSTS.read_text(encoding='utf-8')) if HOSTS.is_file() else {}
        if args.host not in hosts:
            parser.error(f'{args.host} is not in {HOSTS.name} (copy hosts.example.json)')
        host = dict(hosts[args.host])
    suite = args.suite.resolve()
    manifest = suite_manifest(suite)
    suite = suite_path(suite, manifest)
    if args.release:
        try:
            actual = desktop_release.validate_export(manifest, args.runner_args)
        except ValueError as exc:
            parser.error(str(exc))
        if args.target and args.target != actual:
            parser.error(f'Expected --target {actual} from the SDK identity')
        args.target = actual
        host['_release'] = True
        if args.json and args.json.exists():
            parser.error('Release JSON already exists, choose a fresh path')
    elif '--release' in shlex.split(args.runner_args):
        parser.error('Pass --release to run.py directly')
    out = (args.out or ROOT / 'build' / 'runs' / f'{args.suite.resolve().name}__{args.host.replace(":", "-")}').resolve()
    if out.exists() and any(out.iterdir()):
        parser.error(f'{out} exists; pass a new --out')
    out.mkdir(parents=True, exist_ok=True)
    host['_payload'], sums = pack(suite, manifest)
    host['_legacy_mac'] = (manifest or {}).get('image') in desktop_release.LEGACY_ARCHIVES
    runner_args = args.runner_args + (' --release' if args.release else '')
    guest, method = BACKENDS[host['backend']](host, suite, out, runner_args)
    doc = result(out, suite, sums, args.target or suite.name, guest, method, args.runner_args, manifest, args.release)
    if host['backend'] == 'docker':
        doc['guest']['container'] = host['_container']
    text = json.dumps(doc, indent=2) + '\n'
    (out / 'result.json').write_text(text, encoding='utf-8', newline='\n')
    if args.json:
        args.json.write_text(text, encoding='utf-8', newline='\n')
    s = doc['summary']
    print(f"{doc['status']}  {suite.name} on {args.host}: apps {s['apps_passed']}/{s['apps_failed']}, "
          f"checks {s['checks_passed']}/{s['checks_failed']}/{s['checks_skipped']}  ({out})")
    if doc['missing_applications']:
        print('missing from the report: ' + ', '.join(doc['missing_applications']))
    sys.exit(0 if doc['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
