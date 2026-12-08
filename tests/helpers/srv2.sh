#!/bin/bash
# usage: srv2.sh old|new [wipe]   - local sync server on 8787 backed by private redis :6390
pkill -f "sync-diag-local-server" 2>/dev/null; sleep 0.5
[ "$2" = "wipe" ] && redis-cli -p 6390 flushall >/dev/null
if [ "$1" = "old" ]; then F=/workspace/auction-bid-app-notes/sync-diag/oldtree/sync-server/server.js; else F=/workspace/auction-bid-app/sync-server/server.js; fi
SYNC_SECRET=localtestsecret REDIS_URL=redis://127.0.0.1:6390 CORS_ORIGINS=http://127.0.0.1:8816,http://127.0.0.1:8826 PORT=8787 setsid nohup node $F sync-diag-local-server > /tmp/localsync.log 2>&1 &
for i in $(seq 1 20); do curl -s 127.0.0.1:8787/health >/dev/null && break; sleep 0.3; done; curl -s 127.0.0.1:8787/health
