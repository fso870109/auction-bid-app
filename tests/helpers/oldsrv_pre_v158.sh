#!/bin/bash
# Recreate the pre-v158 (production v146) sync server copy used by tests/test_v158_server.js
mkdir -p /tmp/oldsrv/sync-server
cd /workspace/auction-bid-app
git show backup-pre-v158:sync-server/server.js > /tmp/oldsrv/sync-server/server.js
git show backup-pre-v158:sync-core.js > /tmp/oldsrv/sync-core.js
ln -sfn /workspace/auction-bid-app/sync-server/node_modules /tmp/oldsrv/sync-server/node_modules
