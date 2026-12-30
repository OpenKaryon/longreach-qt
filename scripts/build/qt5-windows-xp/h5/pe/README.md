# H5 static provider checks

The H5 examples stage requires both the PE import check and the GNU-style
LLD COFF link map for each executable. An import of msvcrt.dll alone cannot
rule out a static implementation in a different translation unit.

The map check rejects local implementations of allocation and aligned
allocation, thread launch and termination, command pipes and formatted
output. It checks decorated i386 names, selected import pointers and known
object files from the earlier H5 pilot. Cleanup of caller-owned thread
state and stream views is allowed. A missing map, unexpected header,
PE section layout mismatch or missing crt2.o entry point fails the check.

In the examples stage, /out/providers.json records PE hashes and symbol
owners for the four probes, eight applications and the runner. Application
maps are compressed after the check. The separate thread probe writes
thread-providers.json. The Qt6 installed compiler probe has its own report.

To repeat the check from the repository root with the exported artifacts
in /out, run the following command.

```sh
python3 -B scripts/build/qt5-windows-xp/h5/pe/audit_map.py \
    --map-dir /out --json /tmp/providers.json /out/*.exe /out/examples/*.exe
```

## MinGW formatting

The MinGW 13 headers can redirect printf to __mingw_printf in C11 and C++23
when targeting the old system CRT. Qt6 Core's qsimd.cpp is one caller.
The code comes from libmingwex.a. On XP the MinGW 5 headers can also
emit small local functions such as fprintf in pngerror.o calling
__mingw_vfprintf. The audit inventories known toolchain members and
specific header wrappers under `mingw`. An unknown owner fails the check.
A passing result therefore still permits these MinGW implementations.

A standalone C11 comparison without H5 can be made with the same sysroot,
CRT startup and link flags. Compile a printf call with a nonconstant
argument once with the default headers and once with
`-D__USE_MINGW_ANSI_STDIO=0`. Compare the maps and PE imports. Changing
this macro in an application cannot change calls already in static libraries.
Before changing SDK defaults, test integer widths, size_t, wide strings,
locales and truncation on each target.

Maps identify live symbol and object names, not source hashes or every
inlined operation. Keep the pinned input manifests, link trace, import
audit and native runtime checks as independent evidence.
