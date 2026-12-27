#!/bin/sh
# Builds the bridge next to the clone. Needs g++ and Boost headers + date_time.
# CHART_REPOS must be an absolute path.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo="${CHART_REPOS:-/home/user/ext}/cprl"
inc=$(find "$repo/src" -type d | sed 's/^/-I/')
mkdir -p "$repo/obj" && cd "$repo/obj"
# The 2019 code relies on headers that newer compilers no longer pull in.
{ find "$repo/src" -name '*.cpp'; echo "$here/cprl_bridge.cpp"; } |
    xargs -P 4 -n 6 g++ -std=c++14 -O2 -DNDEBUG -w $inc -include functional -include memory -c
g++ ./*.o -lboost_date_time -o "$repo/bridge"
