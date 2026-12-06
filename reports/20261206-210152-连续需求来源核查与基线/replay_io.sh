#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
source_root=${1:?Provide the directory containing three extracted Commons IO revision archives}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
printf 'revision,mode,scenario,api,result\n'
for sha in 7d44bb77c7a541f51b8c784c006b36f8d6b206e6 87ef9556055b6b4f970f89deac4e0592eb569de1 bcf8fbbc36eba7dabfbeb88af920f0dfcc6de355; do
    source="$source_root/commons-io-$sha"
    classes="$work/$sha"
    mkdir "$classes"
    find "$source/src/main/java" -name '*.java' -print > "$work/sources"
    javac --release 11 -d "$classes" @"$work/sources"
    javac --release 11 -cp "$classes" -d "$classes" "$root/IoCaseProbe.java"
    java -cp "$classes" IoCaseProbe | sed "s/^/$sha,/"
done
