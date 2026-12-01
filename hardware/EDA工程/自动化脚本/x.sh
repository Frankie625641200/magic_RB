#!/bin/bash
# usage: x.sh file.js
python -I -c "import json,sys;print(json.dumps({'code':open(sys.argv[1],encoding='utf-8').read()}))" "$1" > /tmp/mw/req.json
curl -s --noproxy '*' -m 120 -X POST http://127.0.0.1:49620/execute -H "Content-Type: application/json; charset=utf-8" --data-binary @/tmp/mw/req.json
echo
