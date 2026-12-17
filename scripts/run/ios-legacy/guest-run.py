# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Native host collector, compatible with the installed Snow Leopard Python 2.6.
from __future__ import print_function
import hashlib
import glob
import json
import os
import plistlib
import re
import signal
import shutil
import subprocess
import sys
import time
import tempfile
import uuid

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')


root = os.path.abspath(os.path.dirname(__file__))
manifest = json.load(open(os.path.join(root, sys.argv[1] if len(sys.argv) == 2 else 'payload.json')))
assert manifest['apps'] and len(set(item['name'] for item in manifest['apps'])) == len(manifest['apps'])
for name, expected in manifest['files'].items():
    assert not name.startswith('/') and '..' not in name.split('/')
    path = os.path.join(root, name)
    assert hashlib.sha256(open(path, 'rb').read()).hexdigest() == expected, name
profile = manifest.get('simulator_profile', {})
sdk_version = profile.get('sdk_version', '4.3')
assert sdk_version in ['3.2', '4.0', '4.3', '5.0']
sdk = profile.get('sdk_path', '/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator4.3.sdk')
assert os.path.isabs(sdk)
developer_dir = profile.get('developer_directory', '/Developer')
assert os.path.isabs(developer_dir)
data_version = profile.get('application_data_version', sdk_version)
assert data_version in ['3.2', '4.0', '4.3', '5.0']
service_relative = 'System/Library/CoreServices/SpringBoard.app/SpringBoard'
service_path = os.path.join(sdk, service_relative)
service_expected = profile.get('runtime_service_sha256', {})
if sdk_version in ['3.2', '4.0', '5.0'] or service_expected:
    assert set(service_expected) == set(['SpringBoard'])
    assert hashlib.sha256(open(service_path, 'rb').read()).hexdigest() == service_expected['SpringBoard']
settings = plistlib.readPlist(os.path.join(sdk, 'SDKSettings.plist'))
assert settings['Version'] == sdk_version
assert settings['CanonicalName'] == 'iphonesimulator' + sdk_version
runtime = plistlib.readPlist(os.path.join(sdk, 'System/Library/CoreServices/SystemVersion.plist'))
assert runtime['ProductVersion'] == sdk_version
if sdk_version in ['3.2','4.0']:
    assert runtime['ProductBuildVersion'] == profile['runtime_build']
    assert profile['device_family'] == (2 if sdk_version=='3.2' else 1)
native_frameworks = {}
expected_frameworks = profile.get('runtime_framework_sha256', {})
required_frameworks = ['Foundation', 'CoreFoundation', 'UIKit', 'OpenGLES']
if sdk_version in ['3.2', '4.0', '5.0'] or expected_frameworks:
    assert set(expected_frameworks) == set(required_frameworks)
for name, digest in expected_frameworks.items():
    assert name in required_frameworks
    relative = 'System/Library/Frameworks/' + name + '.framework/' + name
    path = os.path.join(sdk, relative)
    actual = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    assert actual == digest, (name, actual, digest)
    native_frameworks[name] = {'path': path, 'sha256': actual}
for item in manifest['apps']:
    assert re.match(r'^[a-z0-9-]+$', item['name']) and item['bundle'] == item['name'] + '.app'
    info = plistlib.readPlist(os.path.join(root, item['bundle'], 'Info.plist'))
    assert info['CFBundleExecutable'] == item['name']
    assert info['CFBundleIdentifier'] == item['bundle_id']
    assert re.match('^' + re.escape('org.openkaryon.longreach-qt.qt' + str(manifest.get('qt_major', 4)) + '.') + r'[a-f0-9]{32}\.[a-z0-9-]+$', item['bundle_id'])
    assert info['CFBundleSupportedPlatforms'] == ['iPhoneSimulator'] and info['MinimumOSVersion'] == sdk_version
run_id = uuid.uuid4().hex
output = os.path.join(root, 'results-' + run_id)
os.mkdir(output)
launcher = os.path.join(output, 'legacy-session')
build = ['/usr/bin/gcc', '-arch', 'i386', '-std=gnu99', '-Wall', '-Wextra',
         os.path.join(root, 'legacy-session.m'), '-framework', 'Cocoa', '-o', launcher]
with open(os.path.join(output, 'launcher-build.log'), 'wb') as stream:
    build_exit = subprocess.call(build, stdout=stream, stderr=subprocess.STDOUT)
record = {'run_id': run_id, 'payload_id': manifest['payload_id'], 'sdk': sdk,
          'SDKSettings': settings, 'runtime_SystemVersion': runtime,
          'developer_directory': developer_dir, 'native_frameworks': native_frameworks,
          'application_data_version': data_version, 'runtime_service_sha256': service_expected,
          'launcher_build_command': build,
          'launcher_build_exit': build_exit, 'applications': [],
          'all_passed': False, 'application_OS_exit_code_available': False}
if build_exit != 0:
    json.dump(record, open(os.path.join(output, 'results.json'), 'w'), indent=2)
    print('Launcher build failed; results:', output)
    sys.exit(2)
record['launcher_sha256'] = hashlib.sha256(open(launcher, 'rb').read()).hexdigest()
monitor_source = os.path.join(root, 'exit-monitor-control.c')
monitor_passed = True
if os.path.isfile(monitor_source):
    monitor_binary = os.path.join(output, 'exit-monitor-control')
    with open(os.path.join(output, 'exit-monitor-build.log'), 'wb') as stream:
        monitor_build_exit = subprocess.call(['/usr/bin/gcc', '-arch', 'i386', '-std=gnu99', '-Wall', '-Wextra', monitor_source, '-o', monitor_binary], stdout=stream, stderr=subprocess.STDOUT)
    monitor_exit = None
    if monitor_build_exit == 0:
        with open(os.path.join(output, 'exit-monitor.log'), 'wb') as stream:
            monitor_exit = subprocess.call([monitor_binary], stdout=stream, stderr=subprocess.STDOUT)
    monitor_passed = monitor_build_exit == 0 and monitor_exit == 0
    record['exit_monitor_control'] = {'build_exit':monitor_build_exit, 'exit':monitor_exit, 'passed':monitor_passed}

def inspect_active_runtime_context(service_path, expected_sha256=None):
    """Allow an idle guest or one matching current-user SpringBoard.

    This is a bounded pre-launch observation, not a lock against another
    process changing the Simulator context after the snapshot. Never stop or
    change another session here. Keep the existing post-launch identity checks.
    """
    result = {'schema_version': 1, 'passed': False, 'uid': os.getuid(),
              'requested_path': os.path.realpath(service_path),
              'requested_sha256': expected_sha256, 'active_services': [],
              'observation': 'before_application_launch'}
    try:
        with open(service_path, 'rb') as stream:
            requested_sha = hashlib.sha256(stream.read()).hexdigest()
        if expected_sha256 is not None and requested_sha != expected_sha256:
            result['error'] = 'Requested SpringBoard changed before launch'
            return result
        result['requested_sha256'] = requested_sha
        command = ['/bin/ps', '-axww', '-o', 'uid=,pid=,ppid=,comm=']
        process = subprocess.Popen(command, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
        raw, errors = process.communicate()
        result['ps_exit'] = process.returncode
        result['ps_stdout_sha256'] = hashlib.sha256(raw).hexdigest()
        result['ps_stderr_sha256'] = hashlib.sha256(errors).hexdigest()
        if process.returncode != 0:
            result['error'] = 'Cannot inspect active Simulator services'
            return result
        for line in raw.decode('utf-8', 'replace').splitlines():
            if not line.strip():
                continue
            fields = line.strip().split(None, 3)
            if len(fields) != 4:
                raise ValueError('Incomplete ps process row')
            uid, pid, ppid = [int(value) for value in fields[:3]]
            path = fields[3]
            if uid != result['uid'] or not path.endswith('/SpringBoard.app/SpringBoard'):
                continue
            actual_path = os.path.realpath(path)
            with open(path, 'rb') as stream:
                digest = hashlib.sha256(stream.read()).hexdigest()
            result['active_services'].append({'uid': uid, 'pid': pid,
                'ppid': ppid, 'path': path, 'canonical_path': actual_path,
                'sha256': digest, 'matches_requested_sdk':
                    actual_path == result['requested_path'] and digest == requested_sha})
        active = result['active_services']
        result['passed'] = (not active or
                            (len(active) == 1 and active[0]['matches_requested_sdk']))
        if not result['passed']:
            result['error'] = 'An incompatible or duplicate Simulator context is active'
    except (IOError, OSError, ValueError) as error:
        result['error'] = str(error)
    return result


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError as error:
        import errno
        if error.errno == errno.ESRCH:
            return False
        raise

def crash_report_snapshot():
    paths = []
    for directory in ['~/Library/Logs/DiagnosticReports', '~/Library/Logs/CrashReporter']:
        paths += glob.glob(os.path.join(os.path.expanduser(directory), '*.crash'))
    result = {}
    for path in paths:
        try:
            with open(path, 'rb') as stream:
                result[path] = hashlib.sha256(stream.read()).hexdigest()
        except IOError:
            pass  # A report can be rotated between enumeration and opening.
    return result


def collect_new_crash_reports(before, pid, case):
    found = {}
    if not pid:
        return found
    # CrashReporter writes after process exit. Poll a bounded number of times;
    # guest wall-clock jumps must not extend this observation indefinitely.
    for attempt in range(15):
        for path, digest in crash_report_snapshot().items():
            if before.get(path) == digest:
                continue
            try:
                with open(path, 'rb') as stream:
                    raw = stream.read()
            except IOError:
                continue
            process = re.search(br'^Process:\s+.*?\[(\d+)\]\s*$', raw, re.M)
            if not process or int(process.group(1)) != pid:
                continue
            digest = hashlib.sha256(raw).hexdigest()
            filename = digest[:16] + '-' + os.path.basename(path)
            directory = os.path.join(case, 'crash-reports')
            if not os.path.isdir(directory):
                os.mkdir(directory)
            with open(os.path.join(directory, filename), 'wb') as stream:
                stream.write(raw)
            found[path] = {'file': filename, 'sha256': digest, 'pid': pid}
        if found:
            break
        time.sleep(0.2)
    return found


for item in manifest['apps']:
    context = inspect_active_runtime_context(service_path, service_expected.get('SpringBoard'))
    context['application'] = item['name']
    record.setdefault('runtime_context_preflights', []).append(context)
    if not context['passed']:
        record['runtime_context_failure'] = context['error']
        json.dump(record, open(os.path.join(output, 'results.json'), 'w'), indent=2)
        print('Simulator context preflight failed before', item['name'], ':', context['error'])
        print('Close the previous Simulator context before selecting another SDK; results:', output)
        sys.exit(2)
    name = item['name']
    assert re.match(r'^[a-z0-9-]+$', name)
    assert item['bundle'] == name + '.app'
    case = os.path.join(output, name)
    os.mkdir(case)
    # Darwin AF_UNIX paths are short. A results directory plus a UUID socket
    # name can exceed sun_path before any actual local-transport API is tested.
    # mkdtemp creates an owned 0700 directory; retain it and record its location.
    temporary = tempfile.mkdtemp(prefix='lrqt-', dir='/tmp')
    native_result = os.path.join(case, 'native-result.json')
    artifact_run_id = hashlib.sha256((run_id + ':' + name).encode('ascii')).hexdigest()[:32]
    stdout = os.path.join(case, 'application.stdout')
    stderr = os.path.join(case, 'application.stderr')
    launch_log = os.path.join(case, 'session.log')
    command = [launcher, sdk, os.path.join(root, item['bundle']), stdout, stderr, '180',
               '--longreach-native-result=' + native_result,
               '--longreach-artifact-run=' + artifact_run_id,
               '--longreach-temp-dir=' + temporary + '/'] + item['arguments']
    environment = dict(os.environ)
    environment['LONGREACH_NATIVE_RESULT'] = native_result
    environment['LONGREACH_ARTIFACT_RUN'] = artifact_run_id
    environment['TMPDIR'] = temporary + '/'
    environment['LONGREACH_DEVELOPER_DIR'] = developer_dir
    if expected_frameworks:
        environment['LONGREACH_TRACE_RUNTIME_LIBRARIES'] = '1'
    crashes_before = crash_report_snapshot()
    started = time.time()
    timed_out = False
    with open(launch_log, 'wb') as stream:
        process = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, env=environment)
        while process.poll() is None:
            if time.time() - started > 210:
                timed_out = True
                os.kill(process.pid, signal.SIGTERM)
                break
            time.sleep(0.2)
        if timed_out:
            for attempt in range(25):
                if process.poll() is not None:
                    break
                time.sleep(0.2)
            if process.poll() is None:
                os.kill(process.pid, signal.SIGKILL)
        process.wait()
    session_text = open(launch_log, 'rb').read()
    text = open(stdout, 'rb').read() if os.path.isfile(stdout) else ''
    final = re.findall(r'^SESSION_RESULT started=(\d+) ended=(\d+) pid_gone=(\d+) forced=(\d+) application_exit_code=UNKNOWN$', session_text, re.M)
    session_pids = re.findall(r'^SESSION_STARTED started=1 pid=(\d+) error=none$', session_text, re.M)
    native = json.load(open(native_result)) if os.path.isfile(native_result) else None
    pid = int(session_pids[0]) if len(session_pids) == 1 else None
    if pid and pid > 0:
        deadline = time.time() + 5
        while alive(pid) and time.time() < deadline:
            time.sleep(0.1)
    gone = bool(pid and pid > 0 and not alive(pid))
    counts = dict((status, len(re.findall('^' + status + ': ', text, re.M)))
                  for status in ['PASS', 'FAIL', 'SKIP'])
    summary_pattern = (r'^---- [^\n]+: (\d+) passed, (\d+) failed, (\d+) skipped ----$'
                       if item.get('summary_format') == 'smoke' else
                       r'^SUMMARY: (\d+) passed, (\d+) failed, (\d+) skipped$')
    summary = re.findall(summary_pattern, text, re.M)
    parsed_summary = [int(value) for value in summary[0]] if len(summary) == 1 else None
    expected = item['expected_counts']
    observed = [counts[status] for status in ['PASS', 'FAIL', 'SKIP']]
    named_rows = re.findall(r'^(PASS|FAIL|SKIP): ([^\n]+)$', text, re.M)
    named_checks = dict((line.split(' - ', 1)[0], status) for status, line in named_rows)
    named_ok = (len(named_checks) == len(named_rows)
                and ('expected_checks' not in item or named_checks == item['expected_checks']))
    artifacts = {}
    required_artifacts = item.get('required_artifacts', [])
    if required_artifacts:
        simulation_home = os.path.expanduser('~/Library/Application Support/iPhone Simulator/' + data_version)
        candidates = [os.path.join(simulation_home, 'Documents', 'longreach', artifact_run_id)]
        candidates += glob.glob(os.path.join(simulation_home, 'Applications', '*', 'Documents', 'longreach', artifact_run_id))
        existing = [path for path in candidates if os.path.isdir(path)]
        if len(existing) == 1:
            artifact_output = os.path.join(case, 'artifacts')
            os.mkdir(artifact_output)
            for filename in required_artifacts:
                assert os.path.basename(filename) == filename and filename.endswith('.png')
                source = os.path.join(existing[0], filename)
                if os.path.isfile(source):
                    destination = os.path.join(artifact_output, filename)
                    shutil.copyfile(source, destination)
                    artifacts[filename] = {'source': source, 'sha256': hashlib.sha256(open(destination, 'rb').read()).hexdigest()}
    runtime_identity = re.findall(r'^OBSERVE: runtime/qt-version - compiled=(\S+) runtime=(\S+)$', text, re.M)
    runtime_ok = 'qt_version' not in item or runtime_identity == [(item['qt_version'], item['qt_version'])]
    requests = re.findall(r'^SESSION_REQUEST sdk=(\S+) app=(.+)$', session_text, re.M)
    session_root_ok = requests == [(sdk_version, os.path.join(root, item['bundle']))]
    if sdk_version == '3.2':
        session_root_ok = session_root_ok and re.findall(r'^SESSION_DEVICE_FAMILY (\d+)$', session_text, re.M) == ['2']
    loaded_frameworks = {}
    loaded_ok = True
    if expected_frameworks:
        errors = open(stderr, 'rb').read() if os.path.isfile(stderr) else ''
        loaded = re.findall(r'^dyld: loaded: (.+)$', errors, re.M)
        for framework in required_frameworks:
            matches = [path for path in loaded if '/' + framework + '.framework/' in path]
            main_binary = os.path.realpath(os.path.join(sdk, 'System/Library/Frameworks', framework + '.framework', framework))
            okay = (main_binary in [os.path.realpath(path) for path in matches]
                    and all(os.path.realpath(path).startswith(os.path.realpath(sdk) + os.sep) for path in matches))
            loaded_frameworks[framework] = {'paths': matches, 'from_requested_sdk': okay}
            loaded_ok = loaded_ok and okay
    service_record = {}
    service_ok = True
    if service_expected:
        ps = subprocess.Popen(['/bin/ps', '-ax', '-o', 'uid=,pid=,command='], stdout=subprocess.PIPE)
        ps_text = ps.communicate()[0]
        matches = []
        for line in ps_text.splitlines():
            match = re.match(r'^\s*(\d+)\s+(\d+)\s+' + re.escape(service_path) + r'(?:\s|$)', line)
            if match and int(match.group(1)) == os.getuid():
                matches.append(int(match.group(2)))
        service_ok = ps.returncode == 0 and len(matches) == 1
        service_record = {'path': service_path, 'pids': matches,
                          'sha256': service_expected['SpringBoard'], 'matches_requested_sdk': service_ok}
    crashes = collect_new_crash_reports(crashes_before, pid, case)
    passed = (named_ok and service_ok and session_root_ok and loaded_ok and not crashes and runtime_ok and not timed_out and process.returncode == 0 and len(final) == 1
              and final[0][0] == '1' and final[0][3] == '0' and gone
              and native is not None and native['application_main_return'] == 0
              and native['pid'] == pid and observed == expected and parsed_summary == expected
              and len(artifacts) == len(required_artifacts))
    result = {'name': name, 'command': command, 'launcher_exit': process.returncode,
              'launcher_timed_out': timed_out, 'application_main_return_record': native,
              'application_OS_exit_code': None, 'session_application_pid': pid,
              'observed_process_gone_without_collector_kill': gone,
              'counts': counts, 'summary': parsed_summary, 'expected_counts': expected,
              'named_checks': named_checks, 'named_checks_match': named_ok,
              'passed': bool(passed), 'artifact_run_id': artifact_run_id, 'artifacts': artifacts,
              'crash_reports': crashes, 'crash_observation_limit_seconds': 3,
              'temporary_directory': temporary,
              'compiled_runtime_qt_identity': runtime_identity, 'runtime_identity_matches': runtime_ok,
              'session_root_matches': session_root_ok, 'loaded_native_frameworks': loaded_frameworks,
              'runtime_frameworks_from_requested_sdk': loaded_ok,
              'runtime_SpringBoard': service_record, 'files': {}}
    for filename in ['application.stdout', 'application.stderr', 'session.log', 'native-result.json']:
        path = os.path.join(case, filename)
        if os.path.isfile(path):
            result['files'][filename] = hashlib.sha256(open(path, 'rb').read()).hexdigest()
    for filename, artifact in artifacts.items():
        result['files']['artifacts/' + filename] = artifact['sha256']
    for crash in crashes.values():
        result['files']['crash-reports/' + crash['file']] = crash['sha256']
    record['applications'].append(result)
    json.dump(record, open(os.path.join(output, 'results.json'), 'w'), indent=2)
    print(name, 'PASS' if passed else 'FAIL', observed, 'main=', native, 'pid_gone=', gone)
    if not passed and (not manifest.get('continue_after_failure') or not gone
                       or timed_out or len(final) != 1 or final[0][3] != '0'):
        break
record['all_passed'] = monitor_passed and len(record['applications']) == len(manifest['apps']) and all(item['passed'] for item in record['applications'])
json.dump(record, open(os.path.join(output, 'results.json'), 'w'), indent=2)
print('Native results:', output)
sys.exit(0 if record['all_passed'] else 1)
