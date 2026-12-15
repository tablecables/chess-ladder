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

run() { # name output-binary function
  name=$1; out=$2; fn=$3
  if [ -e "$BIN/$out" ]; then SUMMARY="$SUMMARY\n$name: ok (already built)"; return; fi
  if ( set -e; $fn ) > "$LOGS/$name.log" 2>&1 && [ -e "$BIN/$out" ]; then
    SUMMARY="$SUMMARY\n$name: ok"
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

b_mufasa() { fetch mufasa https://github.com/mononices/mufasa v0.2.1
  cd "$SRC/mufasa"
  [ "$OS" = Darwin ] && sed -i '' 's/-static-libstdc++//g; s/-static-libgcc//g; s/ -static\b//g' CMakeLists.txt
  rm -rf build; uvx cmake -S . -B build -DCMAKE_BUILD_TYPE=Release; uvx cmake --build build -j"$JOBS"
  f=$(find build -maxdepth 3 -type f -perm -u+x -iname 'mufasa*' | head -1); cp "$f" "$BIN/mufasa"; }

b_blunders() { fetch blunders https://github.com/paulolemus/blunders 0.1.0
  cd "$SRC/blunders"; cargo build --release --locked --bin blunders || cargo build --release --bin blunders
  cp target/release/blunders "$BIN/blunders"; }

b_rustic() { fetch rustic https://codeberg.org/mvanthoor/rustic alpha-3.0.0
  cd "$SRC/rustic"; cargo build --release
  f=$(find target/release -maxdepth 1 -type f -perm -u+x -iname 'rustic*' | head -1); cp "$f" "$BIN/rustic"; }

b_stash() { fetch stash https://github.com/mhouppin/stash-bot v17.0
  cd "$SRC/stash/src"; make clean >/dev/null 2>&1 || true
  if [ "$ARCH" = x86_64 ]; then make -j"$JOBS" ARCH=x86-64-modern || make -j"$JOBS"; else make -j"$JOBS" ARCH=generic || make -j"$JOBS"; fi
  f=$(find . -maxdepth 1 -type f -perm -u+x -iname 'stash*' | head -1); cp "$f" "$BIN/stash"; }

b_blunder() { fetch blunder https://github.com/deanmchris/blunder v8.5.5
  cd "$SRC/blunder"; GO=$(go_bin); GOFLAGS=-mod=mod "$GO" build -o "$BIN/blunder" ./blunder; }

b_weiss() { fetch weiss https://github.com/TerjeKir/weiss v1.0
  cd "$SRC/weiss/src"; make clean >/dev/null 2>&1 || true; make -j"$JOBS"
  f=$(find .. -maxdepth 2 -type f -perm -u+x -iname 'weiss*' | head -1); cp "$f" "$BIN/weiss"; }

b_ethereal() { fetch ethereal https://github.com/AndyGrant/Ethereal v12.75
  cd "$SRC/ethereal/src"; make clean >/dev/null 2>&1 || true
  if [ "$ARCH" = arm64 ] || [ "$ARCH" = aarch64 ]; then make -j"$JOBS" armv8 || make -j"$JOBS"; else make -j"$JOBS"; fi
  f=$(find . -maxdepth 1 -type f -perm -u+x -iname 'ethereal*' | head -1); cp "$f" "$BIN/ethereal"; }

b_stockfish() { fetch stockfish https://github.com/official-stockfish/Stockfish sf_19
  cd "$SRC/stockfish/src"
  case "$OS-$ARCH" in Darwin-arm64) a=apple-silicon ;; *-x86_64) a=x86-64-avx2 ;; *) a=armv8 ;; esac
  make net; make -j"$JOBS" profile-build ARCH=$a COMP=$([ "$OS" = Darwin ] && echo clang || echo gcc)
  cp stockfish "$BIN/stockfish"; }

ALL="fastchess:fastchess ordo:ordo books:book-main mufasa:mufasa blunders:blunders rustic:rustic stash:stash blunder:blunder weiss:weiss ethereal:ethereal stockfish:stockfish"
WANT="${*:-}"
for pair in $ALL; do
  name=${pair%%:*}; out=${pair##*:}
  if [ -n "$WANT" ]; then case " $WANT " in *" $name "*) ;; *) continue ;; esac; fi
  echo "building $name ..."
  run "$name" "$out" "b_$name"
done
printf "$SUMMARY\n"
