#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p tools
swiftc native/camera.swift -o tools/native-camera
