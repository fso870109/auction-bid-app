# Tests (copied into the repo in v159)

- Playwright UI tests: `test_v1xx_*.py`, `prod_test_*.py`, `shots_*.py`. They import the helper `h.py` in this folder
  (`sys.path.insert(0, '/workspace/auction-bid-app-notes')` in older files; the originals still live in
  /workspace/auction-bid-app-notes and are unchanged).
- Node protocol tests for the sync server: `test_v158_server.js`, `test_v159_server.js`.
  They start their own local sync server with `tests/helpers/srv2.sh` / `/workspace/verify-1208/startsrv.sh`
  on a private redis (port 6390). Never run them against production.
- Local app servers used by the suites: 8816 = working copy, 8826 / 8825 = baseline copy of the previous version.
- Known failures that already exist on earlier versions: v128 (button order), v130, v131, v134, v144,
  v136/v145 (baseline-version labels), v146 (a)(b)(f) (ticketless rebuild removed on purpose in v158),
  v147_bagged_baby (superseded by v148).
