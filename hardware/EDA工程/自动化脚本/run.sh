#!/bin/bash
# run.sh page step [refs]
W=$(cygpath -m /tmp/mw)
python -I $W/gen.py "$@" > /tmp/mw/step.js && /tmp/mw/x.sh /tmp/mw/step.js
