<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Maintaining the loopback TLS fixture

`tests/common/tls-loopback-fixture.h` contains **public test-only** material.
Qt5/Qt6 use a dedicated CA, a localhost leaf and a matching server key. The
common selftest keeps VerifyPeer and hostname verification enabled. This does
not qualify system trust stores or production TLS. The separate Qt4 fixture
is unchanged by this maintenance procedure.

Repository CI runs `scripts/tests/tls-loopback-fixture.py`: both certificates
must be valid now, with more than 180 days remaining. It also checks the
localhost server chain and leaf/key match. A CI failure requires rotation;
this is a push/PR check, not a scheduled reminder. Run this security check in
CI, not in the local lab. Native functional application tests remain separate.

The current leaf is valid from 2026-11-01 through 2028-11-01 UTC. A guest with
an earlier or expired UTC date must have its clock corrected before testing.
Do not bypass peer verification, ignore date errors, or reinterpret a failed
handshake as a successful run. Record the guest time in new qualification evidence.

## Qt4 certificate and hostname rejection

The common Qt4 selftest runs only the positive, explicitly trusted loopback
exchange. Its two rejection checks report named CI-only SKIP outcomes in the
local lab. `scripts/tests/qt4-tls-security-host.py` builds the pinned Qt4.8.7
QtCore/QtNetwork sources with the complete common patch stack and pinned static
OpenSSL3.5.7. It then executes `qt4-tls-security.py` using that actual Qt4 qmake
and backend. Trusted exchange, untrusted certificate and wrong hostname must
each pass their own contract; the unchanged legacy certificate/key bytes are
used directly. Qt5 is not a substitute for this backend regression.

This is a genuine shared Qt4/OpenSSL backend test on the CI Linux host, not
qualification of iOS SDKs, Simulator, system trust stores or physical devices.
The workflow runs it on every push/PR. Do not build or execute it locally.
Enabling TLS in a new Qt4 iOS SDK still requires separate native positive
exchange, source/SDK/app/runtime binding and updated independent inventories;
the two explicit CI-only SKIP outcomes must not become native PASS claims.

## Rotation

Rotate the CA, leaf and server key together: the old CA private key was
deliberately not retained. Work in a temporary directory outside the repository
using OpenSSL; the following generates new public test material:

```sh
openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 3650 \
  -subj '/CN=Longreach loopback test CA' \
  -addext 'basicConstraints=critical,CA:TRUE' \
  -addext 'keyUsage=critical,keyCertSign,cRLSign' \
  -keyout ca.key -out ca.pem
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -subj '/CN=localhost' -keyout server.key -out server.csr
cat > server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1,IP:::1
EOF
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial \
  -sha256 -days 730 -extfile server.ext -out server.pem
```

Encode ca.pem, server.pem and server.key as C string literals in the three
`kTlsVerifiedLoopback*` arrays. Keep the Qt4 arrays intact. Update validity dates
in the header and documentation, review the complete diff, and let CI check the
new material. Remove temporary CA private material after the new fixture is
recorded; it is not needed for subsequent rotations.

Rebuild and run the common `qt-selftest` with a Qt5 and a Qt6 SDK: require
`net/tls-loopback-handshake` PASS with VerifyPeer, explicit fixture CA, hostname
verification and ping/pong exchange. Record source, SDK, executable, UTC date
and native result identities. Rotating fixtures does not retroactively qualify
historical SDKs/apps. Keep original results and certificates identified by their
original producer hashes.
