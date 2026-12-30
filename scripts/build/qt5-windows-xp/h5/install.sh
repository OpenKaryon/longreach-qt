#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
bin=/opt/llvm-runtime-xp/bin
mkdir -p "$bin"
src=$(dirname "$(realpath "$0")")
cd "$bin"
source "$src/profile.sh"
install -m755 "$src/driver.sh" "$cross-clang"
for tool in clang++ cc; do ln -sfn "$cross-clang" "$cross-$tool";done
for tool in ar ranlib nm strip objdump objcopy;do ln -sfn "/opt/llvm-21/bin/llvm-$tool" "$cross-$tool";done
cat > "$cross-windres" <<EOF
#!/bin/bash
exec /opt/llvm-21/bin/llvm-windres --target=$pe --include-dir /opt/sysroot-xp/include --define _WIN32_WINNT=$level --define WINVER=$level "\$@"
EOF
chmod +x "$cross-windres"
