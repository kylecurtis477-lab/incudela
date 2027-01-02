#!/bin/bash
if [ -n "$KILN_HOME" ]; then cd "$KILN_HOME/run"; else cd "$(dirname "$0")"; fi
for i in 3 4 5 6; do
  cp os/nv2.img os/sq$i.img
  NV=os/sq$i.img timeout 180 python3 drive.py sq$i '[[2, [], "desk"]]' 45 >/dev/null 2>&1
  echo "sq$i panic=$(rg -c PANIC sq$i.serial) loaded=$(rg -o 'kiln: loaded [0-9]+ bytes|kiln: no saved journal|load failed rc [0-9]+' sq$i.serial) ready=$(rg -c 'input ready' sq$i.serial) self=$(rg -o 'selfcheck [A-Z]+' sq$i.serial) size=$(stat -c%s ../shots/sq$i-desk.png) $(date +%H:%M:%S)"
done
echo DONE
