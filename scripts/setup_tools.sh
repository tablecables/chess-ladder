#!/bin/sh
# Installs the match tools, opening books and reference engines into tools/,
# each pinned to a version. Safe to re-run: anything already built is skipped.
# Usage: scripts/setup_tools.sh [name ...]   (no names means everything)
set -u
cd "$(git rev-parse --show-toplevel)"
T="$PWD/tools"; SRC="$T/src"; BIN="$T/bin"; LOGS="$T/logs"; BOOKS="$T/books"
mkdir -p "$SRC" "$BIN" "$LOGS" "$BOOKS"

OS=$(uname -s); ARCH=$(uname -m)
JOBS=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)
GO_VERSION=1.27.5
SUMMARY=""

fetch() { # name url ref
  if [ ! -d "$SRC/$1/.git" ]; then git clone --quiet "$2" "$SRC/$1" || return 1; fi
  git -C "$SRC/$1" fetch --quiet --tags 2>/dev/null
  git -C "$SRC/$1" checkout --quiet --force "$3" || return 1
}

# True for a binary that was built to record a profile of itself. Such a build is the first
# half of a profile-guided build. It runs slowly and writes a profile file wherever it is run,
# so it must never be the binary that gets rated.
instrumented() { [ -f "$1" ] && strings -a "$1" 2>/dev/null | grep -q -e __llvm_profile -e profraw -e '\.gcda'; }

run() { # name output-binary function
  name=$1; out=$2; fn=$3; tag=${4:-}
  if [ -e "$BIN/$out" ] && ! instrumented "$BIN/$out"; then SUMMARY="$SUMMARY\n$name: ok (already built)"; return; fi
  if ( set -e; $fn "$name" "$tag" ) > "$LOGS/$name.log" 2>&1 && [ -e "$BIN/$out" ] && ! instrumented "$BIN/$out"; then
    SUMMARY="$SUMMARY\n$name: ok"
  elif instrumented "$BIN/$out"; then
    SUMMARY="$SUMMARY\n$name: FAILED, the build stopped halfway through its profile-guided steps (see tools/logs/$name.log)"
  else
    SUMMARY="$SUMMARY\n$name: FAILED (see tools/logs/$name.log)"
  fi
}

go_bin() {
  if command -v go >/dev/null 2>&1; then command -v go; return; fi
  if [ ! -x "$T/go/bin/go" ]; then
    case "$OS-$ARCH" in
      Darwin-arm64) g=darwin-arm64 ;; Darwin-x86_64) g=darwin-amd64 ;;
      Linux-x86_64) g=linux-amd64 ;; Linux-aarch64) g=linux-arm64 ;;
    esac
    curl -fsSL "https://go.dev/dl/go$GO_VERSION.$g.tar.gz" | tar -xz -C "$T"
  fi
  echo "$T/go/bin/go"
}

b_fastchess() { fetch fastchess https://github.com/Disservin/fastchess v1.8.3-alpha
  make -C "$SRC/fastchess" -j"$JOBS"; cp "$SRC/fastchess/fastchess" "$BIN/fastchess"; }

b_ordo() { fetch ordo https://github.com/michiguel/Ordo v1.2.6
  make -C "$SRC/ordo" clean >/dev/null 2>&1 || true
  if [ "$OS" = Darwin ]; then
    # macOS has no pthread spinlocks. NSPINLOCKS is Ordo's own switch to use mutexes instead.
    make -C "$SRC/ordo" CC=cc WARN= CFLAGS="-DNDEBUG -DMY_SEMAPHORES -DNSPINLOCKS -flto -I myopt -I sysport"
  else
    make -C "$SRC/ordo"
  fi
  cp "$SRC/ordo/ordo" "$BIN/ordo"; }

b_books() {
  for f in 8moves_v3.pgn UHO_Lichess_4852_v1.epd; do
    [ -f "$BOOKS/$f" ] && continue
    curl -fsSL -o "$BOOKS/$f.zip" "https://github.com/official-stockfish/books/raw/master/$f.zip"
    unzip -o -q "$BOOKS/$f.zip" -d "$BOOKS"; rm "$BOOKS/$f.zip"
  done
  ( cd "$BOOKS" && shasum -a 256 8moves_v3.pgn UHO_Lichess_4852_v1.epd > SHA256SUMS )
  ln -sf "$BOOKS/8moves_v3.pgn" "$BIN/book-main"
}

# Reference engines. Each is built in tools/src/<rung name> and installed as tools/bin/<rung name>.

b_mufasa() { fetch "$1" https://github.com/mononices/mufasa "$2"
  cd "$SRC/$1"
  [ "$OS" = Darwin ] && sed -i '' 's/-static-libstdc++//g; s/-static-libgcc//g; s/ -static\b//g' CMakeLists.txt
  rm -rf build; uvx cmake -S . -B build -DCMAKE_BUILD_TYPE=Release; uvx cmake --build build -j"$JOBS"
  f=$(find build -maxdepth 3 -type f -perm -u+x -iname 'mufasa*' | head -1); cp "$f" "$BIN/$1"; }

b_blunders() { fetch "$1" https://github.com/paulolemus/blunders "$2"
  cd "$SRC/$1"; cargo build --release --locked --bin blunders || cargo build --release --bin blunders
  cp target/release/blunders "$BIN/$1"; }

b_rustic() { fetch "$1" https://codeberg.org/mvanthoor/rustic "$2"
  cd "$SRC/$1"; cargo build --release
  f=$(find target/release -maxdepth 1 -type f -perm -u+x -iname 'rustic*' | head -1); cp "$f" "$BIN/$1"; }

b_bbc() { fetch "$1" https://github.com/maksimKorzh/bbc "$2"
  # The makefile at this tag names a file that does not exist, so compile the source directly.
  cd "$SRC/$1"
  if [ "$OS" = Darwin ]; then
    # BBC has a global variable called time, which clashes with the C library's time() on macOS.
    # This header pulls in the system headers with that function renamed, so the source compiles unchanged.
    printf '#define time libc_time\n#include <time.h>\n#include <sys/time.h>\n#include <sys/select.h>\n#include <unistd.h>\n#include <stdlib.h>\n#include <stdio.h>\n#include <string.h>\n#undef time\n' > macos_shim.h
    cc -Ofast -include macos_shim.h "src/bbc_$2.c" -o "$BIN/$1"
  else
    cc -Ofast "src/bbc_$2.c" -o "$BIN/$1"
  fi; }

b_stash() { fetch "$1" https://github.com/mhouppin/stash-bot "$2"
  cd "$SRC/$1/src"; make clean >/dev/null 2>&1 || true
  if [ "$ARCH" = x86_64 ]; then make -j"$JOBS" ARCH=x86-64-modern || make -j"$JOBS"; else make -j"$JOBS" ARCH=generic || make -j"$JOBS"; fi
  f=$(find . -maxdepth 1 -type f -perm -u+x -iname 'stash*' | head -1); cp "$f" "$BIN/$1"; }

# Stash 9 keeps its makefile at the top of the repository, and needs two things to build with a
# compiler of today. It calls a standard function without including its header, which newer
# compilers refuse, so the header is passed on the command line. And it includes an x86-only
# header that the plain build does not use. Other processors cannot compile that line, so it is
# taken out for them. The checkout puts it back each time, so the source on disk stays as tagged.
b_stash9() { fetch "$1" https://github.com/mhouppin/stash-bot "$2"
  cd "$SRC/$1"; make fclean >/dev/null 2>&1 || true
  if [ "$ARCH" != x86_64 ]; then sed -i.orig '/include <immintrin.h>/d' include/bitboard.h; fi
  make -j"$JOBS" EXT_OFLAGS="-include stdlib.h" || return 1
  cp stash-bot "$BIN/$1"; }

b_blunder() { fetch "$1" https://github.com/deanmchris/blunder "$2"
  cd "$SRC/$1"; GO=$(go_bin); GOFLAGS=-mod=mod "$GO" build -o "$BIN/$1" ./blunder; }

b_weiss() { fetch "$1" https://github.com/TerjeKir/weiss "$2"
  cd "$SRC/$1/src"; make clean >/dev/null 2>&1 || true; rm -rf weiss pgo ./*.profraw ./*.profdata
  if [ "$OS" = Darwin ]; then
    # On macOS `gcc` is clang. From 1.3 the makefile's default is a profile-guided build, and
    # under the name gcc it takes the wrong steps and stops halfway. Name clang, and point it
    # at the profile tool, which macOS keeps off the path.
    make CC=clang PGOMERGE="xcrun llvm-profdata merge -output=weiss.profdata *.profraw" || return 1
  else
    make -j"$JOBS" || return 1
  fi
  f=$(find .. -maxdepth 2 -type f -perm -u+x -iname 'weiss*' | head -1); cp "$f" "$BIN/$1"; }

b_ethereal() { fetch "$1" https://github.com/AndyGrant/Ethereal "$2"
  cd "$SRC/$1/src"; make clean >/dev/null 2>&1 || true
  if [ "$ARCH" = arm64 ] || [ "$ARCH" = aarch64 ]; then make -j"$JOBS" armv8 || make -j"$JOBS"; else make -j"$JOBS"; fi
  f=$(find . -maxdepth 1 -type f -perm -u+x -iname 'ethereal*' | head -1); cp "$f" "$BIN/$1"; }

b_stockfish() { fetch "$1" https://github.com/official-stockfish/Stockfish "$2"
  cd "$SRC/$1/src"
  case "$OS-$ARCH" in Darwin-arm64) a=apple-silicon ;; *-x86_64) a=x86-64-avx2 ;; *) a=armv8 ;; esac
  make net; make -j"$JOBS" profile-build ARCH=$a COMP=$([ "$OS" = Darwin ] && echo clang || echo gcc)
  cp stockfish "$BIN/$1"; }

# name : file that marks it as installed : build function : version tag
ALL="
fastchess:fastchess:b_fastchess:
ordo:ordo:b_ordo:
books:book-main:b_books:
mufasa-0.2.1:mufasa-0.2.1:b_mufasa:v0.2.1
blunders-0.1.0:blunders-0.1.0:b_blunders:0.1.0
rustic-alpha-1:rustic-alpha-1:b_rustic:alpha-1
rustic-alpha-3.0.0:rustic-alpha-3.0.0:b_rustic:alpha-3.0.0
bbc-1.1:bbc-1.1:b_bbc:1.1
stash-9.0.1:stash-9.0.1:b_stash9:v9
stash-17.0:stash-17.0:b_stash:v17.0
stash-19.0:stash-19.0:b_stash:v19.0
blunder-8.5.5:blunder-8.5.5:b_blunder:v8.5.5
weiss-1.0:weiss-1.0:b_weiss:v1.0
weiss-1.3:weiss-1.3:b_weiss:v1.3
ethereal-12.75:ethereal-12.75:b_ethereal:v12.75
stockfish-19:stockfish-19:b_stockfish:sf_19
"
WANT="${*:-}"
for entry in $ALL; do
  name=$(echo "$entry" | cut -d: -f1); out=$(echo "$entry" | cut -d: -f2)
  fn=$(echo "$entry" | cut -d: -f3); tag=$(echo "$entry" | cut -d: -f4)
  if [ -n "$WANT" ]; then case " $WANT " in *" $name "*) ;; *) continue ;; esac; fi
  echo "building $name ..."
  run "$name" "$out" "$fn" "$tag"
done
printf "$SUMMARY\n"
