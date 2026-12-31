#!/bin/sh
# Offline Debian GNU toolchain. No redistributable libraries, downloads, keys or signing.
set -eu
cd "$(dirname "$0")"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
gcc -std=c11 -fshort-wchar -Os control_test.c -o "$out/check"
"$out/check"
# Build GNU import archives using symbolic placeholders. The launcher uses system DLLs.
make_imports(){
 name=$1
 shift
 printf 'LIBRARY %s.dll\nEXPORTS\n' "$name" > "$out/$name.def"
 printf '%s\n' "$@" >> "$out/$name.def"
 for symbol in "$@";do printf '.globl %s\n%s:\n' "$symbol" "$symbol";done > "$out/names.s"
 printf 'nop\n' >> "$out/names.s"
 as --64 -o "$out/names.o" "$out/names.s"
 objcopy -O pe-x86-64 "$out/names.o" "$out/symbols.o"
 ld -mi386pep --dll --no-insert-timestamp --out-implib "$out/$name.a" -o "$out/stub" "$out/symbols.o" "$out/$name.def"
}
make_imports KERNEL32 GetModuleFileNameW GetEnvironmentVariableW SetEnvironmentVariableW GetFileAttributesW CreateProcessW WaitForSingleObject GetExitCodeProcess CloseHandle ExitProcess
make_imports USER32 MessageBoxW
gcc -std=c11 -ffreestanding -fno-ident -mabi=ms -mno-red-zone -fshort-wchar -fpie -fno-merge-constants -fno-stack-protector -fno-asynchronous-unwind-tables -Os -Wall -Werror -c launcher.c -o "$out/launcher.o"
ld -mi386pep --subsystem=windows:6.0 --entry=entry --no-insert-timestamp --dynamicbase --nxcompat --high-entropy-va -s -o "$out/OrigenConnect.exe" "$out/launcher.o" "$out/KERNEL32.a" "$out/USER32.a"
objdump -p "$out/OrigenConnect.exe" > "$out/headers"
grep -q 'Windows GUI' "$out/headers"
grep -q 'CreateProcessW' "$out/headers"
grep -q 'MessageBoxW' "$out/headers"
test "$(grep -c 'DLL Name:' "$out/headers")" -eq 2
test ! -e "$1"
cp "$out/OrigenConnect.exe" "$1"
sha256sum "$1"
