#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Build the XP GNU startup and support libraries with LLVM on Linux.
set -euo pipefail
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=0
unset CPATH C_INCLUDE_PATH CPLUS_INCLUDE_PATH OBJC_INCLUDE_PATH
die() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 4 ]] || die "usage: LLVM_BIN=... bash $0 MINGW_TARBALL SYSROOT CLANG_RESOURCE_DIR NEW_OUTPUT_DIR"
bin=$(realpath -e "${LLVM_BIN:?set LLVM_BIN to the LLVM 21.1.8 bin directory}")
archive=$(realpath -e "$1")
sysroot=$(realpath -e "$2")
resource=$(realpath -e "$3")
case ${H5_PROFILE:-xp-x86} in
    xp-x86) cpu=i686; arch=i386; level=0x0501; abi=(-march=i686 -msse2 -D_USE_32BIT_TIME_T)
        dlltool=(-m i386 -k); defs=lib32; stack=__alloca; wpextra=() ;;
    xp-x64) cpu=x86_64; arch=x86_64; level=0x0502; abi=(-march=x86-64)
        dlltool=(-m i386:x86-64); defs=lib64; stack=___chkstk_ms
        # The SEH handler references a local label in the same section.
        wpextra=(-fno-function-sections) ;;
    *) die "unknown XP profile" ;;
esac
builtins=$resource/lib/windows/libclang_rt.builtins-$arch.a
for tool in clang llvm-ar llvm-nm llvm-readobj llvm-objdump llvm-dlltool; do
    [[ -x $bin/$tool ]] || die "missing tool: $bin/$tool"
done
version=$("$bin/clang" --version)
[[ $version == *"clang version 21.1.8"* ]] || die "expected Clang 21.1.8"
for header in windows.h _mingw.h pthread.h pthread_{compat,signal,time,unistd}.h sched.h semaphore.h; do
    [[ -s $sysroot/include/$header ]] || die "missing header: $header"
done
[[ -s $builtins && -s $resource/include/stddef.h ]] || die "missing XP compiler-rt or Clang resource headers"
digest=6102b5f9a1a3dbd622bca4aaa4d0c7e13c7921a76a86280b8c76129681b8e171
[[ $(sha256sum < "$archive") == "$digest  -" ]] || die "expected the pinned mingw-w64 v5.0.3 source archive"
mkdir -- "$4"
out=$(realpath -e "$4")
cd "$out"
mkdir -p lib evidence obj/{crt,wp,uuid,ex} src
printf '%s\n' "$version" > evidence/clang.txt
sha256sum "$archive" "$builtins" > evidence/inputs.sha256
(cd "$sysroot/include" && find -L . -type f -print0 | sort -z | xargs -0 sha256sum) > evidence/headers.sha256
tar -xzf "$archive" --strip-components=1 -C src \
    mingw-w64-5.0.3/mingw-w64-crt mingw-w64-5.0.3/mingw-w64-libraries/winpthreads
cd src/mingw-w64-crt
wp=../mingw-w64-libraries/winpthreads/src
obj=$out/obj
lib=$out/lib
ev=$out/evidence

# LLD sorts the initializer and TLS subsections by suffix. The directory
# describes the raw template and must never be embedded in the template.
sed 's/"\.tls\$AAA"/".tls$!AAA"/;s/"\.tls"/".rdata$T"/' crt/tlssup.c > "$obj/tlssup.c"
# The upstream thread routine is cdecl. Give _beginthreadex a real stdcall
# entry rather than reinterpreting a cdecl function pointer.
python3 - "$wp/thread.c" "$obj/thread.c" <<'PY'
from pathlib import Path
import sys
src = Path(sys.argv[1]).read_text(encoding="utf-8")
decl = "int\npthread_create (pthread_t *th,"
cast = "(unsigned int (__stdcall *)(void *))pthread_create_wrapper"
if src.count(decl) != 1 or src.count(cast) != 1:
    raise SystemExit("unexpected winpthreads entry point")
entry = """static unsigned int __stdcall winpthread_thread_entry(void *arg)
{
  return (unsigned int)pthread_create_wrapper(arg);
}

"""
Path(sys.argv[2]).write_text(src.replace(decl, entry + decl).replace(cast, "winpthread_thread_entry"), encoding="utf-8")
PY
flags=(--no-default-config --target=$cpu-w64-windows-gnu --sysroot="$sysroot"
       -resource-dir="$resource" -nostdinc -isystem "$sysroot/include" -isystem "$resource/include"
       "${abi[@]}" -D_WIN32_WINNT=$level -DWINVER=$level -D_WIN32_WINNT_WIN10=0x0a00
       -D_FILE_OFFSET_BITS=64 -D_POSIX_THREAD_SAFE_FUNCTIONS=200112L
       -std=gnu99 -Os -ffunction-sections -fdata-sections -pthread -Qunused-arguments
       -ffile-prefix-map="$out"=. -ffile-prefix-map="$sysroot"=/sysroot -ffile-prefix-map="$resource"=/resource)
legacy=(-Wno-ignored-attributes -Wno-deprecated-declarations -Wno-incompatible-pointer-types
        -Wno-implicit-function-declaration -Wno-int-conversion -Wno-deprecated-non-prototype)
compile() {
    local dest=$1 source=$2
    shift 2
    local args=("$bin/clang" "${flags[@]}" "$@" -c "$source" -o "$dest")
    printf '%q ' "${args[@]}" >> "$ev/compile.log"
    printf '\n' >> "$ev/compile.log"
    "${args[@]}"
}
crt=(-Iinclude -D_CRTBLD -U__CRTDLL__ -D__MSVCRT__ "${legacy[@]}")
compile "$lib/crt2.o" crt/crtexe.c "${crt[@]}"
sed -n '/^src_libmingw32=/,/^$/p' Makefile.am | grep -oE 'crt/[^ ]+\.c' | sort -u > "$ev/crt.sources"
while read -r source; do
    name=$(basename "$source" .c)
    if [[ $name == tlssup ]]; then source=$obj/tlssup.c; fi
    compile "$obj/crt/$name.o" "$source" "${crt[@]}" -D_SYSCRT=1 -DCRTDLL=1
done < "$ev/crt.sources"
"$bin/llvm-ar" rcsD "$lib/libmingw32.a" "$obj"/crt/*.o

for source in "$wp"/*.c; do
    name=$(basename "$source")
    if [[ $name == thread.c ]]; then source=$obj/thread.c; fi
    compile "$obj/wp/$name.o" "$source" "${wpextra[@]}" -I"$wp" -DWINPTHREAD_STATIC -D__USE_MINGW_ANSI_STDIO=0 \
        "${legacy[@]}" -Werror=cast-calling-convention
done
"$bin/llvm-ar" rcsD "$lib/libwinpthread.a" "$obj"/wp/*.o
ln -s libwinpthread.a "$lib/libpthread.a"

# This is a selected GNU supplement for static Qt, not a second CRT.
# XP x64 takes the separate bounded wide length adapter from H5.
lengths=(misc/strnlen.c)
if [[ $arch == i386 ]]; then
    lengths+=(misc/wcsnlen.c)
else
    echo "a4f025f8da156e93f4462ebdbf88072a49e6f4bce998dc14c80f0dffac5cbd8e  /opt/h5/longreach-h5-wcsnlen.lib" | sha256sum -c -
    cp /opt/h5/longreach-h5-wcsnlen.lib "$lib/"
fi
for source in "${lengths[@]}" stdio/mingw_*.c misc/{gettimeofday,mingw_matherr}.c; do
    compile "$obj/ex/${source//\//_}.o" "$source" -Iinclude -D_CRTBLD
done
for source in misc/{output_format,lc_locale_func,btowc,mbrtowc,mbsinit,wcrtomb,wctob,wassert,strsafe,strtoimax,strtoumax,strtold,wcstof,wcstold,wcstoimax,wcstoumax,mingw_wcsto{f,d,ld},mingw_mbwc_convert}.c \
              misc/mingw_getsp.S math/{fmax,fmaxf,fmin,fminf,modff,logb,logbf,logbl,fmaxl,acosh,asinh,atanh,cbrt,expm1,cephes_emath,round,roundf,lround,lroundf,llround,llroundf}.c \
              math/{exp2f,nearbyint,remainder,remainderf,scalbn,scalbnf,scalbnl,log1p,exp2,ceilf,floorf,trunc,truncf,log2,log2f}.S secapi/rand_s.c stdio/{vsnprintf,strtof}.c gdtoa/*.c; do
    dest="$obj/ex/${source//\//_}.o"
    if [[ $source == misc/mingw_getsp.S && $arch == x86_64 ]]; then
        # Keep the stack pointer helper. Use the system longjmp import thunk below.
        sed '/^\/\* On ARM:/,$d' "$source" > "$obj/getsp.S"
        source=$obj/getsp.S
    fi
    compile "$dest" "$source" -I. -Iinclude -D_CRTBLD -D__LIBMSVCRT__
done
# Do not optimize the calls to the double routines back into themselves.
for source in math/{cosf,sinf,tanf,acosf,asinf,atan2f,sqrtf,logf,expf,powf,fmodf,atanf,sinhf,coshf,log10f,tanhf}.c; do
    compile "$obj/ex/$(basename "$source").o" "$source" -Iinclude -fno-builtin "${legacy[@]}"
done
# ws2_32.def alone lacks the GNU wrappers used by static OpenSSL.
for source in libsrc/wspiapi/*.c libsrc/ws2tcpip/gai_strerror*.c; do
    compile "$obj/ex/$(basename "$source").o" "$source" -Iinclude "${legacy[@]}"
done
"$bin/llvm-ar" rcsD "$lib/libmingwex.a" "$obj"/ex/*.o
for source in libsrc/{uuid,guid_nul,cguid-uuid,msctf-uuid,oleacc-uuid,oleidl-uuid,objidl-uuid,ocidl-uuid,oaidl-uuid}.c; do
    # Only GUID data, including the optional Vista dialog interfaces.
    compile "$obj/uuid/$(basename "$source").o" "$source" "${legacy[@]}" -U_WIN32_WINNT -D_WIN32_WINNT=0x0601 -UWINVER -DWINVER=0x0601 -DNTDDI_VERSION=0x06010000
done
"$bin/llvm-ar" rcsD "$lib/libuuid.a" "$obj"/uuid/*.o

for name in strmiids dmoguids dxguid sapi amstrmid ksuser; do
    compile "$obj/uuid/$name.o" "libsrc/$name.c" "${legacy[@]}"
    if [[ $name == ksuser ]]; then
        "$bin/llvm-dlltool" "${dlltool[@]}" -d "$defs"/ksuser.def -l "$lib/libksuser.a"
    fi
    "$bin/llvm-ar" rcsD "$lib/lib$name.a" "$obj/uuid/$name.o"
done

# These imports supply the fallback symbols outside the H5 ABI. Keep system data
# symbols as DATA, but give direct math calls an actual function thunk.
"$bin/clang" --no-default-config -E -P -x c -undef -nostdinc -Idef-include "$defs"/msvcrt.def.in -o "$obj/msvcrt.raw"
sed -E 's/^(acos|asin|atan|tan|atan2|frexp|log10|tanh|cosh|sinh|ceil|cos|exp|fabs|floor|fmod|ldexp|log|modf|pow|sin|sqrt) DATA$/\1/' "$obj/msvcrt.raw" > "$obj/msvcrt.def"
if [[ $arch == x86_64 ]]; then
    # The compact kit leaves longjmp to the system. i386 has a MinGW thunk.
    sed -i 's/^longjmp DATA$/longjmp/' "$obj/msvcrt.def"
fi
# SQLite calls the function directly. The upstream DATA entry provides only the IAT.
sed 's/^InterlockedCompareExchange@12 DATA$/InterlockedCompareExchange@12/' "$defs"/kernel32.def > "$obj/kernel32.def"
for dll in odbc32 odbccp32 msdmo dwrite d2d1 bthprops dwmapi msvcrt kernel32 mpr userenv version netapi32 ws2_32 advapi32 ole32 shell32 user32 winmm psapi gdi32 \
           oleaut32 oleacc comdlg32 comctl32 imm32 winspool shlwapi usp10 uxtheme opengl32 glu32 msimg32 \
           crypt32 rpcrt4 d3d9 dsound dxva2 wsock32 wtsapi32 setupapi dnsapi iphlpapi secur32; do
    def="$defs"/$dll.def
    if [[ $dll == msvcrt || $dll == kernel32 ]]; then def=$obj/$dll.def; fi
    "$bin/llvm-dlltool" "${dlltool[@]}" -d "$def" -l "$lib/lib$dll.a"
done

cd "$out"
"$bin/llvm-nm" -u lib/crt2.o obj/crt/pseudo-reloc.o > evidence/startup.nm
"$bin/llvm-objdump" -dr lib/crt2.o obj/crt/pseudo-reloc.o > evidence/startup.asm
"$bin/llvm-nm" -u lib/crt2.o lib/lib{mingw32,mingwex,winpthread,uuid}.a > evidence/undefined.nm
"$bin/llvm-nm" --defined-only "$builtins" > evidence/builtins.nm
grep -Eq " U $stack$" evidence/startup.nm || die "missing Clang stack probe reference"
grep -Eq " T $stack$" evidence/builtins.nm || die "compiler-rt does not provide $stack"
if [[ $arch == i386 ]] && grep -E ' U _+chkstk_ms$' evidence/undefined.nm; then
    die "unexpected GCC stack probe reference"
fi
"$bin/llvm-readobj" --sections obj/crt/tlssup.o obj/wp/thread.c.o > evidence/tls.sections
for section in '.tls$!AAA' '.tls$ZZZ' '.rdata$T' '.CRT$XLA' '.CRT$XLC' '.CRT$XLD' '.CRT$XLF' '.CRT$XLZ'; do
    grep -Fq "Name: $section " evidence/tls.sections || die "missing section: $section"
done
sha256sum lib/* > evidence/libraries.sha256
printf 'Built XP support libraries under %s\n' "$lib"
