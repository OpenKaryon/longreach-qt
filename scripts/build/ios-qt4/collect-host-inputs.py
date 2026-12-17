# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Python 2.6; run on the licensed Snow Leopard/Xcode3.2.6 host. OS inputs only.
import hashlib, json, os, plistlib, subprocess, sys, tarfile

if not __debug__:
    raise SystemExit('iOS validation requires Python assertions enabled')

assert len(sys.argv) == 2, 'usage: collect-host-inputs.py FRESH_OUTPUT_DIRECTORY'
root = os.path.abspath(sys.argv[1])
assert not os.path.exists(root)
os.makedirs(root)
sdk = '/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator4.3.sdk'
def command(args):
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = process.communicate()[0]
    return dict(command=args, exit_code=process.returncode, output=output)
def sha(path):
    digest = hashlib.sha256()
    stream = open(path, 'rb')
    try:
        while True:
            data = stream.read(1024 * 1024)
            if not data: break
            digest.update(data)
    finally: stream.close()
    return digest.hexdigest()
assert os.path.isdir(sdk), sdk
assert not os.path.exists(os.path.join(root, 'snow-host-inputs.tar.bz2'))
report = dict(scope='Original Snow Leopard host libraries required by its bridged iOS4.3 Simulator SDK; no native Qt result',
              system=command(['/usr/bin/sw_vers']), xcode=command(['/Developer/usr/bin/xcodebuild', '-version']),
              architecture=command(['/usr/bin/uname', '-m']), python=sys.version,
              SDKSettings=plistlib.readPlist(os.path.join(sdk, 'SDKSettings.plist')),
              SDK_symlink_providers=[], files=[], native_Qt_execution=False)
queue = ['/usr/lib/libSystem.B.dylib', '/usr/lib/libobjc.A.dylib',
         '/usr/lib/libgcc_s.1.dylib', '/usr/lib/libstdc++.6.dylib']
def allowed(path): return path.startswith('/usr/lib/') or path.startswith('/System/Library/Frameworks/')
for directory, dirs, names in os.walk(sdk):
    for name in dirs + names:
        path = os.path.join(directory, name)
        if os.path.islink(path):
            provider = os.readlink(path)
            if os.path.isabs(provider) and allowed(provider) and os.path.isfile(provider):
                queue.append(provider)
                report['SDK_symlink_providers'].append(dict(sdk_path=path[len(sdk)+1:], host_path=provider))
seen = set()
archive = os.path.join(root, 'snow-host-inputs.tar.bz2')
tar = tarfile.open(archive, 'w:bz2')
raw_bytes = 0
try:
    while queue:
        path = queue.pop(0)
        if path in seen: continue
        seen.add(path)
        assert allowed(path), path
        if not os.path.isfile(path):
            report.setdefault('missing_host_paths', []).append(path)
            continue
        real = os.path.realpath(path)
        assert allowed(real), real
        size = os.path.getsize(real)
        raw_bytes += size
        assert len(report['files']) < 256 and raw_bytes < 800 * 1024 * 1024
        # Materialize the exact provider bytes under their original install path.
        # The original SDK/archive is never edited.
        tar.add(real, arcname=path.lstrip('/'), recursive=False)
        record = dict(path=path, real_path=real, bytes=size, sha256=sha(real))
        if not path.endswith('.a'):
            record['dependencies'] = command(['/Developer/usr/bin/otool', '-L', real])
            assert record['dependencies']['exit_code'] == 0
            for line in record['dependencies']['output'].splitlines()[1:]:
                dependency = line.strip().split(' (', 1)[0]
                if os.path.isabs(dependency) and allowed(dependency): queue.append(dependency)
        report['files'].append(record)
finally: tar.close()
report['archive_bytes'] = os.path.getsize(archive)
report['archive_sha256'] = sha(archive)
assert report['archive_bytes'] < 128 * 1024 * 1024
report_path = os.path.join(root, 'snow-host-inputs.json')
stream = open(report_path, 'w')
json.dump(report, stream, indent=2)
stream.close()
print('Collected %d original host providers; archive SHA256 %s' % (len(report['files']), report['archive_sha256']))
