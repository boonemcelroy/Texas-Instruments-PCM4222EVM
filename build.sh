#!/usr/bin/env bash
# Cross-compiles The 4222 for 64-bit Windows from Linux or macOS.
#   needs: python3 with "pip install ziglang", and a clone of github.com/steinbergmedia/vst3sdk
#   usage: VST3SDK=/path/to/vst3sdk ZIG="python3 -m ziglang" ./build.sh [plugin|validator|host|all]
set -euo pipefail
cd "$(dirname "$0")"
: "${VST3SDK:?set VST3SDK to a checkout of the Steinberg VST3 SDK}"
ZIG=${ZIG:-python3 -m ziglang}
B=${BUILD:-build}; mkdir -p "$B/obj"
S=$VST3SDK
export CXX="$ZIG c++ -target x86_64-windows-gnu -mcpu=x86_64_v2 -O3 -std=c++17 -DRELEASE=1 -DNDEBUG -DUNICODE -D_UNICODE -DNOMINMAX -I$S -I. -Wno-everything"
CC="$ZIG cc -target x86_64-windows-gnu -O2 -std=c23 -Wno-everything"
OBJS=()
compile() { # builds every source given, four at a time, and collects the objects in OBJS
  local f o; : > "$B/todo"
  for f in "$@"; do
    o="$B/obj/$(echo "$f" | tr '/ ' '__').o"; OBJS+=("$o")
    if [ ! -e "$o" ] || [[ "$f" == src/* ]]; then echo "$f $o" >> "$B/todo"; fi
  done
  if [ -s "$B/todo" ]; then xargs -P4 -L1 bash -c '$CXX -c "$0" -o "$1"' < "$B/todo"; fi
}
SDK=("$S"/base/source/{baseiids,fbuffer,fdebug,fobject,fstreamer,fstring,timer,updatehandler}.cpp "$S"/base/thread/source/{fcondition,flock}.cpp
  "$S"/pluginterfaces/base/{conststringtable,coreiids,funknown,ustring}.cpp "$S"/public.sdk/source/common/{commoniids,pluginview,commonstringconvert}.cpp
  "$S"/public.sdk/source/vst/{vstbus,vstinitiids,vstparameters,vstcomponentbase}.cpp)
plugin() {
  OBJS=(); compile "${SDK[@]}" "$S"/public.sdk/source/vst/vstsinglecomponenteffect.cpp "$S"/public.sdk/source/main/{dllmain,moduleinit,pluginfactory}.cpp src/{engine,panel,plugin,view_win32}.cpp
  $CC -c src/assets.c -o "$B/obj/assets.o"
  $CXX -shared -s -o "$B/obj/the4222.dll" "${OBJS[@]}" "$B/obj/assets.o" src/plugin.def -lgdi32 -luser32 -lole32 -luuid
  mkdir -p "$B/The 4222.vst3/Contents/x86_64-win"
  cp "$B/obj/the4222.dll" "$B/The 4222.vst3/Contents/x86_64-win/The 4222.vst3"
  ls -la "$B/The 4222.vst3/Contents/x86_64-win"
}
host() { $CXX -municode -o "$B/testhost.exe" test/testhost.cpp "$S"/pluginterfaces/base/{coreiids,funknown}.cpp "$S"/public.sdk/source/vst/vstinitiids.cpp "$S"/public.sdk/source/common/commoniids.cpp -lgdi32 -luser32 -lole32; }
validator() {
  OBJS=(); compile "${SDK[@]}" $(find "$S"/public.sdk/source/vst/testsuite "$S"/public.sdk/source/vst/hosting/test -name '*.cpp') \
    "$S"/public.sdk/source/vst/hosting/{connectionproxy,eventlist,hostclasses,module,module_win32,parameterchanges,pluginterfacesupport,plugprovider,processdata}.cpp \
    "$S"/public.sdk/source/vst/moduleinfo/moduleinfoparser.cpp "$S"/public.sdk/source/vst/utility/{testing,stringconvert}.cpp "$S"/public.sdk/source/common/{memorystream,threadchecker_win32}.cpp "$S"/public.sdk/source/vst/vstpresetfile.cpp \
    "$S"/public.sdk/source/main/moduleinit.cpp "$S"/public.sdk/samples/vst-hosting/validator/source/{main,usediids,validator}.cpp
  $CXX -municode -o "$B/validator.exe" "${OBJS[@]}" -lole32 -luuid -lshell32 -luser32 -lshlwapi
}
case "${1:-plugin}" in all) plugin; host; validator;; *) "$1";; esac
