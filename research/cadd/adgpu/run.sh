#!/usr/bin/env bash
# Single fixed 7OJH control. Run from the repository root in WSL.
set -euo pipefail
tools="$HOME/.cache/adclens/adgpu"
dock="$HOME/.cache/adclens/dock/bin"
src="$PWD/research/cadd/adgpu"
control="$PWD/reports/cadd/control2"
out="$PWD/reports/cadd/adgpu"
mkdir -p "$out"
cd "$control"
sha256sum -c <<'PINS'
19aaf84d0c720b307de2f0bbda6e489228f08d0c4b4fe401304c8de1ccee64c8  input.pdbqt
eaaa1644b42f5921739a1adb1a5a37732d19eee95a284a65a155b97521f1736a  receptor.pdbqt
cdaa134ea6f294a36c929db2bca161c22f46ee75903ddd1090cc2cfcc7a32696  observed.sdf
PINS
cp input.pdbqt receptor.pdbqt "$src/control.gpf" "$out/"
cd "$out"
"$tools/usr/bin/autogrid4" -p control.gpf -l grid.log
grep "Successful Completion" grid.log
LD_LIBRARY_PATH="$tools" "$tools/adgpu" --ffile receptor.maps.fld --lfile input.pdbqt \
    --seed 1729 --nrun 9 --heuristics 0 --autostop 0 --nev 2500000 --ngen 42000 \
    --lsmet ad --resnam control | tee gpu.log
grep 'Cuda device:' gpu.log
"$dock/mk_export.py" control.dlg --all_dlg_poses -s raw.sdf
PYTHONPATH="$src/.." "$dock/python" -B "$src/evaluate.py"
