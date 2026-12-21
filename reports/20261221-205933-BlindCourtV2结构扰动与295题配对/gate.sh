#!/bin/bash
set -eu
cd "$(dirname "$0")"
until [ "$(find .smoke -name frozen.json | wc -l)" -eq 8 ];do sleep 5;done
bash run.sh freeze.py
bash run.sh launch.py >.formal.log 2>&1
