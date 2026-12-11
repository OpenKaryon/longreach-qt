#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# LLVM's real IEEE half conversions are absent from the original ARM libgcc.
set -euo pipefail
source /repo/scripts/build/ios-qt4/target.sh
test "$IOS_TARGET_PLATFORM" = device
builtins=/build/llvm-source/compiler-rt/lib/builtins
out=/build/runtime/lib
objects=/build/arm-builtins
mkdir -p "$out" "$objects"
for name in extendhfsf2 truncsfhf2 truncdfhf2; do
    /build/bin/ios4-c -O2 -ffreestanding -fno-stack-protector \
        -c "$builtins/$name.c" -o "$objects/$name.o"
done
/opt/llvm-21/bin/llvm-ar rcs "$out/liblongreach-builtins.a" \
    "$objects/extendhfsf2.o" "$objects/truncsfhf2.o" "$objects/truncdfhf2.o"
/opt/llvm-21/bin/llvm-ranlib "$out/liblongreach-builtins.a"
python3 - <<'PY'
from pathlib import Path
import hashlib,json,os
source=Path('/build/llvm-source/compiler-rt/lib/builtins')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
files={p.relative_to(source).as_posix():sha(p) for p in source.rglob('*') if p.is_file()}
record={'LLVM_archive_sha256':'4633a23617fa31a3ea51242586ea7fb1da7140e426bd62fc164261fe036aa142',
        'architecture':os.environ['IOS_TARGET_ARCH'],'source_files':files,
        'objects':['extendhfsf2','truncsfhf2','truncdfhf2'],
        'archive_sha256':sha(Path('/build/runtime/lib/liblongreach-builtins.a')),
        'target_execution':'NOT_RUN'}
Path('/build/runtime/arm-builtins.json').write_text(json.dumps(record,indent=2)+'\n')
PY
echo "Built original LLVM21 IEEE half conversion builtins for $IOS_TARGET_ARCH; target execution NOT_RUN"
