#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
"""Exercise the same target-24 APKs on a disposable Android 15 emulator."""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'build'))
import android_pair as pair
from android_targets import QT_VERSIONS

common = pair.common
gate = pair.load('coverage35', HERE / 'android-baselines.py')
modern = pair.load('cpp35', HERE.parents[1] / 'tests/require-modern-cpp.py')
gallery = pair.load('gallery35', HERE / 'android-gallery.py')
process = pair.load('exit35', HERE / 'android-process-exit.py')
TARGETS = {k: v for k, v in pair.TARGETS.items() if v.abi == 'x86_64'}
SPEECH = 'speech/platform-backend-and-voices'
VULKAN = 'vulkan/instance-window-and-functions'


def scenarios(qt):
    if qt == 4:
        return {name: name + '.apk' for name in pair.qt4.PROFILES if name not in ('bootstrap', 'core', 'quick')}
    cases = {name: 'apk/' + name + '.apk' for name in common.APPS}
    cases.update({'strict-cxx23': cases['qt-selftest'], 'widgets-gui': cases['widgets-gallery'],
                  'qml-gui': cases['quick-qml-gallery']})
    if qt == 5:
        cases['strict-cxx23-extended'] = cases['qt-selftest-extended'] = 'apk/extended/qt-selftest.apk'
    return cases


def outcomes(case, text):
    # adb shell may supply CRCRLF. Do not lose duplicate outcomes.
    text = text.replace('\r', '')
    checks = re.findall(r'^(PASS|SKIP|FAIL): (.+?)(?: - .*)?$', text, re.M)
    totals = re.findall(r'^(?:SUMMARY: |---- [^:\n]+: )(\d+) passed, (\d+) failed, (\d+) skipped(?: ----)?$', text, re.M)
    counts = tuple(sum(s == status for s, _ in checks) for status in ('PASS', 'FAIL', 'SKIP'))
    if len(totals) != 1 or tuple(map(int, totals[0])) != counts or not counts[0] or counts[1]:
        raise ValueError(f'{case}: failed or inconsistent native results')
    if case.startswith('strict'):
        modern.require_modern_cpp(text)
    return Counter((name, status) for status, name in checks), counts


def validate(qt, case, floor, current):
    if qt != 4 or case not in ('strict', 'painting'):
        version = QT_VERSIONS[qt]
        line = f'OBSERVE: runtime/qt-version - compiled={version} runtime={version}'
        for log in (floor, current):
            if [s for s in log.splitlines() if s.startswith('OBSERVE: runtime/qt-version')] != [line]:
                raise ValueError(f'{case}: expected Qt {version}')
    previous, _ = outcomes(case, floor)
    observed, counts = outcomes(case, current)
    if not (qt == 4 and case == 'strict'):
        gate.require(qt, 21, 'x86_64', case, floor)
    removed, added = previous - observed, observed - previous
    changes = {}
    if qt in (5, 6) and case == 'multimedia-lab' and (
            'SKIP: ' + SPEECH + ' - no usable platform speech backend') in current.splitlines():
        changes[SPEECH] = ('PASS', 'SKIP')
    if qt == 5 and case == 'qt-selftest':
        changes[VULKAN] = ('SKIP', 'PASS')
    for name, (old, new) in changes.items():
        if removed[name, old] == added[name, new] == 1:
            del removed[name, old]
            del added[name, new]
    if removed or added:
        raise ValueError(f'{case}: unexpected API 21 to 35 changes: {removed} / {added}')
    if case == 'qml-gui':
        if 'OBSERVE: qml/gallery-renderer - backend=graphics' not in current.splitlines():
            raise ValueError('Missing graphics backend')
        gate.require(qt, 21, 'x86_64', case, current)
    return dict(counts=counts, removed=sorted((previous - observed).elements()),
                added=sorted((observed - previous).elements()))


def floor_reports(root, qt, variant):
    report = common.read_json(root / 'final-results.json')
    marker = 'apk_generation_manifest_sha256' if qt == 4 else 'apk_manifest_sha256'
    expected = scenarios(qt)
    if (report['api'] != 21 or report['abi'] != 'x86_64' or report['all_required_passed'] is not True
            or report['all_host_process_trees_exited'] is not True or report['apk_sdk'] != variant['apk_sdk']
            or report[marker] != variant['apk_manifest_sha256'] or report['sdk_image_id'] != variant['sdk_image_id']
            or report['examples_manifest_sha256'] != variant['examples_manifest_sha256']
            or (qt != 4 and report['all_process_exits_confirmed'] is not True)):
        raise ValueError('Expected a complete API 21 control of this exact target 24 generation')
    run = (root / report['run']).resolve()
    if run.parent != root:
        raise ValueError('Invalid floor evidence location')
    records = {row['profile' if qt == 4 else 'name']: row for row in report['cases']}
    if (len(records) != len(report['cases']) or len(records) != report['required_cases']
            or set(records) != (set(pair.qt4.PROFILES) if qt == 4 else set(expected))):
        raise ValueError('Incomplete floor inventory')
    result = {}
    for case, row in records.items():
        apk = case + '.apk' if qt == 4 else expected[case]
        if row['apk_sha256'] != variant['files'][apk] or row[marker] != report[marker]:
            raise ValueError(f'{case}: mismatched APK')
        if case not in expected:
            continue  # Qt4 bootstrap, core and interactive Quick are control-only.
        name = ('strict-cxx23.log' if case == 'strict' else 'suite.log') if qt == 4 else 'selftest.stdout'
        path = run / case / 'files' / name
        if common.digest(path) != row['stdout_sha256']:
            raise ValueError(f'{case}: floor log changed')
        text = path.read_text(encoding='utf-8-sig')
        validate(qt, case, text, text)
        result[case] = text
    return result, report


def package_name(qt, name):
    if qt == 4:
        return 'org.longreachqt.donut'
    suffix = 'qt6.' + name.replace('-', '_') if qt == 6 else name.replace('-', '')
    return 'org.longreachqt.examples.' + suffix


def filenames(case):
    if case == 'widgets-gui':
        return ['widgets-gallery-pages.png', 'widgets-gallery-compact.png']
    if case == 'qml-gui':
        return ['quick-gallery.png'] + [f'quick-gallery-{k:02}.png' for k in range(1, 14)]
    return []


def dialog_action(xml, focus, label, pkg, activities):
    """Recognize only the standard notices for the foreground test app."""
    if '<hierarchy' not in xml or '</hierarchy>' not in xml:
        return
    tree = ET.fromstring(xml[xml.index('<hierarchy'):xml.index('</hierarchy>') + 12])
    if 'DeprecatedTargetSdkVersionDialog' in focus:
        nodes = [n for n in tree.iter('node') if n.get('package') == 'android']
        texts = {n.get('resource-id'): n.get('text', '') for n in nodes}
        if (texts.get('android:id/alertTitle') != label or not texts.get('android:id/message', '').startswith(
                'This app was built for an older version of Android.')):
            return
        buttons = [n for n in nodes if n.get('resource-id') == 'android:id/button1' and n.get('text') == 'OK']
        action = 'old-target-notice'
    elif 'GrantPermissionsActivity' in focus and label in ('multimedia-lab', 'qt-selftest'):
        owner = 'com.android.permissioncontroller'
        nodes = [n for n in tree.iter('node') if n.get('package') == owner]
        if (not any(('launchedFromPackage=' + pkg + ' ') in line + ' ' for line in activities.splitlines())
                or not any(n.get('text', '').startswith('Allow ' + label + ' ') for n in nodes)):
            return
        buttons = [n for n in nodes if n.get('resource-id') == owner + ':id/permission_deny_button'
                   and re.fullmatch("deny|don.t allow", n.get('text', ''), re.I)]
        action = 'deny'
    else:
        return
    if len(buttons) == 1 and buttons[0].get('enabled') == 'true':
        bounds = re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', buttons[0].get('bounds', ''))
        if bounds:
            x, y, right, bottom = map(int, bounds.groups())
            return action, str((x + right) // 2), str((y + bottom) // 2)


class Emulator:
    def __init__(self, sdk, serial, name):
        if not re.fullmatch(r'emulator-\d+', serial) or not name:
            raise ValueError('Specify a local disposable emulator and its exact AVD name')
        self.name = name
        self.adb = [str(sdk / 'platform-tools' / ('adb.exe' if os.name == 'nt' else 'adb')), '-s', serial]
        self.boot = self.shell('cat', '/proc/sys/kernel/random/boot_id')
        self.check()

    def call(self, *args, allow=(), binary=False):
        result = subprocess.run([*self.adb, *args], capture_output=True, timeout=120)
        if result.returncode not in (0, *allow):
            details = (result.stderr + result.stdout).decode(errors='replace')
            raise RuntimeError(f'adb {args[0]} failed: ' + (details if args[0] == 'install' else details[-500:]))
        return result.stdout if binary else result.stdout.decode('utf-8', 'replace').replace('\r', '').strip()

    def shell(self, *args, **kw):
        return self.call('shell', *args, **kw)

    def dialog(self, pkg, label):
        def foreground():
            return next((s for s in self.shell('dumpsys', 'window').splitlines() if 'mCurrentFocus=' in s), '')

        focus = foreground()
        if 'DeprecatedTargetSdkVersionDialog' not in focus and 'GrantPermissionsActivity' not in focus:
            return
        path = '/sdcard/longreach-' + uuid.uuid4().hex + '.xml'
        try:
            if 'dumped to' not in self.shell('uiautomator', 'dump', path, allow=(1,)):
                return
            xml = self.shell('cat', path)
        finally:
            self.shell('rm', '-f', path)
        activities = self.shell('dumpsys', 'activity', 'activities') if 'GrantPermissionsActivity' in focus else ''
        action = dialog_action(xml, focus, label, pkg, activities)
        if action and foreground() == focus:
            self.shell('input', 'tap', *action[1:])
            return action[0]

    def check(self):
        if (not re.fullmatch(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}', self.boot)
                or self.call('emu', 'avd', 'name').splitlines()[:1] != [self.name]
                or self.shell('cat', '/proc/sys/kernel/random/boot_id') != self.boot
                or self.shell('getprop', 'sys.boot_completed') != '1'
                or self.shell('getprop', 'ro.build.version.sdk') != '35'
                or self.shell('getprop', 'ro.product.cpu.abi') != 'x86_64'):
            raise RuntimeError('Expected the same fully booted API 35 x86_64 emulator')

    def probe(self, qt, case, apk, folder, floor):
        pkg = package_name(qt, apk.stem)
        self.check()
        packages = self.shell('pm', 'list', 'packages', '-u').splitlines()
        if 'package:android' not in packages:
            raise RuntimeError('Could not establish installed package inventory')
        if 'package:' + pkg in packages:
            raise RuntimeError(f'{pkg} already exists. Use a disposable clean AVD.')
        marker = 'BEGIN-' + uuid.uuid4().hex
        self.shell('log', '-t', 'LongreachCase', marker)
        receipt = folder / 'install.txt'
        try:
            install = self.call('install', str(apk))
        except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
            receipt.write_text(str(exc), encoding='utf-8')
            raise
        if 'Success' not in install.splitlines():
            receipt.write_text(install, encoding='utf-8')
            raise RuntimeError(f'{case}: ordinary install failed')
        try:
            receipt.write_text(install, encoding='utf-8')
            installed = self.shell('pm', 'path', pkg).splitlines()
            if len(installed) != 1 or not installed[0].startswith('package:/data/app/'):
                raise RuntimeError('Expected exactly one installed base APK')
            path = installed[0].removeprefix('package:')
            digest = self.shell('sha256sum', path).split()
            if not digest or digest[0] != common.digest(apk):
                raise RuntimeError('Installed APK bytes differ')
            try:
                result = self.launch(qt, case, folder, floor, pkg)
            except Exception:
                self.capture(marker, folder)
                raise
            result['installed_sha256'] = digest[0]
            result['lifecycle'] = self.confirm_process(qt, pkg, marker, folder)
            return result
        finally:
            self.check()
            if self.call('uninstall', pkg) != 'Success':
                raise RuntimeError(f'{pkg}: cleanup failed')

    def capture(self, marker, folder):
        raw = self.call('logcat', '-d', '-v', 'brief')
        lines = process.scoped(raw.splitlines(), marker)
        (folder / 'logcat.log').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return lines

    def confirm_process(self, qt, pkg, marker, folder):
        # Observe termination before uninstall can kill a still-running app.
        for attempt in range(16):
            if attempt:
                time.sleep(1)
            lines = self.capture(marker, folder)
            if any(re.search(r'UnsatisfiedLinkError|Native probe failed|ANR in ' + re.escape(pkg), line)
                   for line in lines):
                raise RuntimeError(f'{pkg}: fatal diagnostic in scoped log')
            proof = process.lifecycle(lines, pkg)
            if not proof:
                continue
            pid = proof['process_id']
            if qt == 4:
                if proof['death_line'] or self.shell('pidof', pkg) != str(pid):
                    raise RuntimeError(f'{pkg}: expected the original resident process')
                return proof
            exits = [line for line in lines if re.search(
                rf'^[VDIWEF]/Zygote\s*\(\s*\d+\):\s*Process {pid} (?:exited|terminated|was killed)', line)]
            if exits and (len(exits) != 1 or not exits[0].rstrip().endswith(' exited cleanly (0)')):
                raise RuntimeError(f'{pkg}: invalid Zygote exit for PID {pid}')
            if not proof['death_line'] or not exits:
                continue
            snapshot = self.shell('ps', '-A', '-o', 'PID,NAME')
            if process.present(snapshot.splitlines(), pkg, pid):
                raise RuntimeError(f'{pkg}: process remains after recorded exit')
            path = folder / 'processes.txt'
            path.write_text(snapshot, encoding='utf-8')
            return dict(proof, exit_line=exits[0], ps_sha256=common.digest(path))
        raise RuntimeError(f'{pkg}: no complete lifecycle in the launch log')

    def launch(self, qt, case, folder, floor, pkg):
        activity = '.ProbeActivity' if qt == 4 else 'org.longreachqt.examples.SmokeActivity'
        option = '--modern-cpp' if case.startswith('strict') else '--gallery-selftest' if filenames(case) else '--selftest'
        args = [] if qt == 4 else ['--es', 'applicationArguments', option]
        msg = self.shell('am', 'start', '-n', pkg + '/' + activity, *args)
        if 'Starting:' not in msg or 'Error' in msg:
            raise RuntimeError(msg)
        code = 'probe-result.txt' if qt == 4 else 'selftest-result.txt'
        end = time.monotonic() + 175
        dialogs = []
        while time.monotonic() < end:
            value = self.shell('run-as', pkg, 'cat', 'files/' + code, allow=(1,))
            if re.fullmatch(r'-?\d+', value):
                break
            if qt > 4 and len(dialogs) < 12:
                decision = self.dialog(pkg, Path(scenarios(qt)[case]).stem)
                if decision:
                    dialogs.append(decision)
            time.sleep(1)
        else:
            raise RuntimeError(f'{case}: no native result')
        if value != '0':
            raise RuntimeError(f'{case}: native result {value}')
        log = 'selftest.stdout'
        if qt == 4:
            log = {'strict': 'strict-cxx23.log', 'painting': 'painting-selftest.log'}.get(case, 'suite.log')
        text = self.shell('run-as', pkg, 'cat', 'files/' + log)
        path = folder / 'stdout.txt'
        path.write_text(text, encoding='utf-8')
        result = validate(qt, case, floor, text)
        pics = {}
        for file in filenames(case):
            data = self.call('exec-out', 'run-as', pkg, 'cat', 'files/' + file, binary=True)
            (folder / file).write_bytes(data)
            width, height, pixels = gallery.decode_gallery_png(data)
            channels = len(pixels) // (width * height)
            if min(width, height) < 200 or all(
                    pixels[i::channels].count(pixels[i]) == width * height for i in range(3)):
                raise ValueError(f'{file}: blank capture')
            pics[file] = dict(width=width, height=height, sha256=common.digest(folder / file))
        return dict(result, native_exit=0, dialogs=dialogs, process='resident' if qt == 4 else 'exited',
                    stdout_sha256=common.digest(path), pictures=pics)


def run(args):
    target = TARGETS[args.target]
    root = Path(args.root or pair.REPO / target.artifacts).resolve(strict=True)
    alt = pair.sibling_of(root)
    sdk = args.android_sdk.resolve(strict=True)
    with common.artifact_lease(root), common.artifact_lease(alt):
        variant = pair.verify(root, target, sdk)['target24']
        floor, control = floor_reports(alt, target.qt, variant)
        bridge = common.digest(alt / 'apk-pair.json')
        control_sha = common.digest(alt / 'final-results.json')
        adb = Emulator(sdk, args.serial, args.avd)
        gpu = [line.strip() for line in adb.shell('dumpsys', 'SurfaceFlinger').splitlines() if 'GLES:' in line]
        if len(gpu) != 1 or args.renderer not in gpu[0]:
            raise RuntimeError(f'Unexpected emulator renderer: {gpu}')
        args.output.mkdir(parents=True)
        dst = args.output / 'api35.json'
        report = dict(schema_version=1, api=35, abi=target.abi, target=args.target, gpu=gpu[0],
                      serial=args.serial, avd=args.avd, boot_id=adb.boot, apk_pair_sha256=bridge,
                      apk_sdk=variant['apk_sdk'], sdk_image_id=variant['sdk_image_id'],
                      floor_results_sha256=control_sha, floor_diagnostics=control.get('diagnostic_reasons', []),
                      qualification=False, status='INCOMPLETE', cases={})
        common.write_json(dst, report)
        try:
            for case, name in scenarios(target.qt).items():
                directory = args.output / case
                directory.mkdir()
                apk = alt / name
                if common.digest(apk) != variant['files'][name]:
                    raise ValueError(f'{name} changed')
                print(case, flush=True)
                evidence = adb.probe(target.qt, case, apk, directory, floor[case])
                report['cases'][case] = dict(evidence, apk=name, apk_sha256=variant['files'][name],
                                             logcat_sha256=common.digest(directory / 'logcat.log'))
                common.write_json(dst, report)
            adb.check()
            if (pair.verify(root, target, sdk)['target24'] != variant or common.digest(alt / 'apk-pair.json') != bridge
                    or common.digest(alt / 'final-results.json') != control_sha):
                raise ValueError('Inputs changed during verification')
        except Exception as exc:
            common.write_json(dst, dict(report, status='FAIL', error=str(exc)))
            raise
        report['status'] = 'PASS'
        common.write_json(dst, report)
        print(f"API 35 target 24 comparison: {len(report['cases'])} cases passed. Floor qualification unchanged.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', required=True, choices=sorted(TARGETS))
    parser.add_argument('--root', type=Path, help='Original target 21 package root')
    parser.add_argument('--android-sdk', type=Path, default=os.environ.get('ANDROID_HOME'))
    parser.add_argument('--serial', required=True)
    parser.add_argument('--avd', required=True, help='Exact name of the disposable test AVD')
    parser.add_argument('--renderer', required=True, choices=['NVIDIA', 'SwiftShader'])
    parser.add_argument('--output', type=Path, required=True, help='New evidence directory')
    args = parser.parse_args()
    if not args.android_sdk:
        parser.error('Set ANDROID_HOME or pass --android-sdk')
    run(args)


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ET.ParseError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f'API 35 comparison failed: {exc}')
