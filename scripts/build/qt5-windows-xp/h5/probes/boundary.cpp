// SPDX-License-Identifier: GPL-3.0-or-later
// Functional boundary check; no concurrent locale mutation or security cases.
#include <windows.h>
#include <winioctl.h>
#include <cstdio>
#include <clocale>
#include <locale>
#include <sstream>
#include <iomanip>
#include <fstream>
#include <iterator>
#include <utility>
#include <string>
#include <cstring>
#include <ctime>

extern "C" int h5_boundary_snapshot(void);
extern "C" int h5_boundary_explicit(void);
extern "C" void h5_owner_done(void);
static int failures;
static void check(bool value, const char* name) {
    std::string line = value ? "PASS " : "FAIL ";
    line += name; std::puts(line.c_str()); std::fflush(stdout);
    if (!value) ++failures;
}
struct temporary_file {
    char path[MAX_PATH] = {};
    bool ready = false;
    temporary_file() {
        char dir[MAX_PATH] = {};
        ready = GetTempPathA(MAX_PATH, dir) && GetTempFileNameA(dir, "lrq", 0, path);
    }
    ~temporary_file() { if (ready) DeleteFileA(path); }
    bool sparse() {
        HANDLE f = CreateFileA(path, GENERIC_READ | GENERIC_WRITE,
            FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
        if (f == INVALID_HANDLE_VALUE) return false;
        DWORD written = 0;
        bool ok = DeviceIoControl(f, FSCTL_SET_SPARSE, nullptr, 0, nullptr, 0, &written, nullptr);
        CloseHandle(f); return ok;
    }
};
static void native_text_diagnostic(const char* path) {
    auto crt = GetModuleHandleA("msvcrt.dll");
    auto open = reinterpret_cast<FILE* (__cdecl*)(const char*, const char*)>(GetProcAddress(crt, "fopen"));
    auto read = reinterpret_cast<size_t (__cdecl*)(void*, size_t, size_t, FILE*)>(GetProcAddress(crt, "fread"));
    auto seek = reinterpret_cast<int (__cdecl*)(FILE*, long, int)>(GetProcAddress(crt, "fseek"));
    auto tell = reinterpret_cast<long (__cdecl*)(FILE*)>(GetProcAddress(crt, "ftell"));
    auto close = reinterpret_cast<int (__cdecl*)(FILE*)>(GetProcAddress(crt, "fclose"));
    if (!open || !read || !seek || !tell || !close) return;
    FILE* file = open(path, "r");
    if (!file) return;
    char text[128] = {};
    auto n = read(text, 1, sizeof(text)-1, file);
    auto end = tell(file);
    auto result = seek(file, -4, SEEK_CUR);
    auto cookie = tell(file);
    char remaining[128] = {};
    read(remaining, 1, sizeof(remaining)-1, file);
    close(file);
    std::printf("DIAG native-text logical=%zu physical=%ld seek=%d cookie=%ld remaining=%s\n",
                n, end, result, cookie, remaining);
    std::fflush(stdout);
}
static bool seed(const char* path, const std::string& raw) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    out.write(raw.data(), raw.size());
    out.close();
    return bool(out);
}
static bool text_roundtrip(const char* path, const std::string& raw, const std::string& logical,
                           size_t before, size_t physical) {
    if (!seed(path, raw)) return false;
    std::ifstream in(path);
    in.ignore(before);
    if (in.peek() != logical.at(before)) return false;
    auto pos = in.tellg();
    if (pos != std::streampos(physical) || in.get() != logical.at(before)) return false;
    in.unget();
    if (in.tellg() != pos) return false;
    in.seekg(pos);
    std::string rest((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    return bool(in) && rest == logical.substr(before);
}
static void text_positions(const char* path) {
    check(text_roundtrip(path, "a\nb\nc", "a\nb\nc", 2, 2), "boundary/text-lf");
    check(text_roundtrip(path, "a\r\nb\nc\r\nd\re", "a\nb\nc\nd\re", 2, 3), "boundary/text-mixed");
    check(text_roundtrip(path, "A\r\nB\r\n", "A\nB\n", 1, 1), "boundary/text-before-crlf");
    std::string block(4095, 'x');
    check(text_roundtrip(path, block + "\r\nA\nB\r\nC", block + "\nA\nB\nC", 4096, 4097),
          "boundary/text-refill");
    check(text_roundtrip(path, "a\nb\n" + block + block, "a\nb\n" + block + block, 2, 2),
          "boundary/text-lf-long");
    check(text_roundtrip(path, "ab\r\nc\x1a" "hidden", "ab\nc", 1, 1), "boundary/text-dos-eof");
    if (!seed(path, "1234567\r\nAB\nCDE\nF\r\nG\r\n0123456789")) {
        check(false, "boundary/text-refill-seed"); return;
    }
    {
        char buffer[10];
        std::ifstream in;
        in.rdbuf()->pubsetbuf(buffer, sizeof buffer);
        in.open(path);
        in.ignore(16);
        bool match = in.peek() == '\n' && in.tellg() == std::streampos(17);
        check(match && in.get() == '\n' && in.get() == 'G', "boundary/text-refill-cookie");
    }
    {
        char buffer[9];
        std::ifstream in;
        in.rdbuf()->pubsetbuf(buffer, sizeof buffer);
        in.open(path);
        in.ignore(9);
        bool match = in.peek() == 'B';
        in.unget(); in.unget();
        check(match && in.tellg() == std::streampos(7) && in.get() == '\n',
              "boundary/text-refill-putback");
    }
    if (!seed(path, "one\r\ntwo\r\n")) { check(false, "boundary/text-seed"); return; }
    {
        std::wifstream in(path);
        std::wstring a, b;
        std::getline(in, a);
        auto pos = in.tellg();
        in.seekg(pos);
        std::getline(in, b);
        check(pos == std::wstreampos(5) && a == L"one" && b == L"two", "boundary/text-wide-ascii");
    }
    {
        std::ifstream in(path);
        in.ignore(4);
        std::ifstream moved(std::move(in)), other;
        other.swap(moved);
        check(other.tellg() == std::streampos(5) && other.get() == 't', "boundary/text-move-swap");
    }
    {
        std::fstream io(path, std::ios::in | std::ios::out);
        io.ignore(4);
        io.seekp(io.tellg());
        io.put('T');
        io.close();
        std::ifstream bytes(path, std::ios::binary);
        std::string raw((std::istreambuf_iterator<char>(bytes)), std::istreambuf_iterator<char>());
        check(bool(io) && raw == "one\r\nTwo\r\n", "boundary/text-update");
    }
}
static void file_cases() {
    temporary_file f;
    check(f.ready, "boundary/temp-file");
    if (!f.ready) return;
    { std::ofstream out(f.path, std::ios::binary | std::ios::trunc);
      out.write("ABCDEF", 6); check(bool(out), "boundary/binary-small"); }
    {
        std::fstream append(f.path, std::ios::in | std::ios::out | std::ios::app | std::ios::binary);
        append.seekp(0); append.put('X'); append.flush();
        check(bool(append) && std::streamoff(append.tellp()) == 7, "boundary/append-position");
        append.seekg(0);
        std::string text; std::getline(append, text);
        check(text == "ABCDEFX", "boundary/append-content");
    }
    { std::ofstream text(f.path, std::ios::trunc); text << "one\ntwo\n"; }
    {
        std::ifstream text(f.path);
        std::string one, two, again;
        std::getline(text, one); auto cookie = text.tellg();
        std::getline(text, two); text.seekg(cookie); std::getline(text, again);
        bool roundtrip = one == "one" && two == "two" && again == "two";
        if (!roundtrip) {
            std::printf("DIAG cxx-text one=%s two=%s again=%s cookie=%lld\n",
                        one.c_str(), two.c_str(), again.c_str(), static_cast<long long>(std::streamoff(cookie)));
            std::fflush(stdout);
            native_text_diagnostic(f.path);
        }
        check(roundtrip, "boundary/text-position-cookie");
    }
    text_positions(f.path);
    if (!f.sparse()) {
        std::puts("SKIP boundary/binary-large (sparse files unavailable)");
        return;
    }
    {
        std::fstream large(f.path, std::ios::in | std::ios::out | std::ios::binary);
        const std::streamoff offset = (std::streamoff(5) << 30) + 37;
        large.seekp(offset); large.put('Z'); large.flush();
        check(bool(large) && std::streamoff(large.tellp()) == offset + 1,
              "boundary/binary-large-position");
        large.seekg(offset); char value = 0; large.get(value);
        check(bool(large) && value == 'Z', "boundary/binary-large-read");
    }
}
static void locale_cases() {
    using set_t = char* (__cdecl*)(int, const char*);
    using print_t = int (__cdecl*)(char*, size_t, const char*, ...);
    HMODULE crt = GetModuleHandleA("msvcrt.dll");
    auto native_set = reinterpret_cast<set_t>(GetProcAddress(crt, "setlocale"));
    auto native_print = reinterpret_cast<print_t>(GetProcAddress(crt, "_snprintf"));
    check(native_set && native_print, "boundary/native-crt-api");
    if (!native_set || !native_print) return;
    const char* selection = native_set(LC_ALL, nullptr);
    std::string saved = selection ? selection : "C";
    check(native_set(LC_ALL, "C") != nullptr, "boundary/native-C");
    std::tm date = {}; date.tm_year = 126; date.tm_mon = 0; date.tm_mday = 2;
    check(native_set(LC_ALL, "Russian_Russia.1251") != nullptr, "boundary/native-Russian");
    char expected_month[128] = {};
    check(std::strftime(expected_month, sizeof expected_month, "%B", &date) != 0, "boundary/native-month");
    check(h5_boundary_snapshot() == 0, "boundary/native-snapshot");
    check(native_set(LC_ALL, "C") != nullptr, "boundary/restore-C");
    check(h5_boundary_explicit() == 0, "boundary/explicit-LR-locale");
    {
        std::locale russian("Russian_Russia.1251");
        check(std::use_facet<std::numpunct<char>>(russian).decimal_point() == ',', "boundary/cxx-numpunct");
        std::ostringstream number; number.imbue(russian);
        number << std::fixed << std::setprecision(1) << 1.5;
        check(number.str() == "1,5", "boundary/cxx-num-put");
        std::istringstream input("1,5"); input.imbue(russian);
        double parsed = 0; input >> parsed;
        check(bool(input) && parsed == 1.5, "boundary/cxx-num-get");
        check(std::use_facet<std::ctype<wchar_t>>(russian).is(
                  std::ctype_base::alpha, static_cast<wchar_t>(0x042f)), "boundary/cxx-wide-mask");
        std::ostringstream month; month.imbue(russian); month << std::put_time(&date, "%B");
        check(month.str() == expected_month, "boundary/cxx-time-put");
        check(std::use_facet<std::ctype<wchar_t>>(russian).tolower(L'\x0410') == L'\x0430', "boundary/cxx-ctype");
    }
    check(std::strcmp(native_set(LC_ALL, nullptr), "C") == 0, "boundary/cxx-restored-native");
    check(native_set(LC_ALL, "Russian_Russia.1251") != nullptr, "boundary/native-Russian-again");
    {
        std::ostringstream number; number.imbue(std::locale::classic());
        number << std::fixed << std::setprecision(1) << 1.5;
        check(number.str() == "1.5", "boundary/cxx-classic");
    }
    char text[64] = {}; native_print(text, sizeof text, "%.1f", 1.5);
    check(std::strcmp(text, "1,5") == 0, "boundary/system-format-restored");
    check(h5_boundary_snapshot() == 0, "boundary/native-snapshot-after-cxx");
    check(native_set(LC_ALL, saved.c_str()) != nullptr, "boundary/restore-original-native");
}
int main() {
    try { locale_cases(); file_cases(); }
    catch (const std::exception& error) { std::puts(error.what()); check(false, "boundary/exception"); }
    h5_owner_done();
    return failures ? 1 : 0;
}
