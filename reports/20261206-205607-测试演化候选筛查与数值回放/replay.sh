#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
source_root=${1:?Provide the directory containing the three extracted hipparchus revision archives}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
printf 'revision,type,scenario,equals,ieee_equals\n'
for sha in 852ac0ea9a997929d17b61742029c8c4d0e5013b 5c6da0326185ce87decf8f448f1ede6520273adf 33c5fa5f4cc4d261fbd6856a8efd533c458a85e2; do
    source="$source_root/hipparchus-$sha"
    classes="$work/$sha"
    mkdir "$classes"
    find "$source/hipparchus-core/src/main/java" "$source/hipparchus-geometry/src/main/java" -name '*.java' -print > "$work/sources"
    javac --release 11 -d "$classes" @"$work/sources"
    javac --release 11 -cp "$classes" -d "$classes" "$root/GeometryProbe.java"
    java -cp "$classes" GeometryProbe | sed "s/^/$sha,/"
done
