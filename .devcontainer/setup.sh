#!/bin/bash
set -euo pipefail

python3 -m pip install --upgrade pip
python3 -m pip install pytest "harbor==0.25.*"

mkdir -p repos
if [ ! -d "repos/click/.git" ]; then
  git clone --depth 50 https://github.com/pallets/click.git repos/click
fi
git -C repos/click checkout 08b803cf32ceb2ae6a772c62d5da42757a897d44
python3 -m pip install -e repos/click
