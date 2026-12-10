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

## v160 (auto speed per 台 + long-press speed popup)
- `test_v160_speed.py` — automatic speed rules (mocked clock), the popup, long-press vs tap/scroll on Android 412@100,
  Android 320@130 and an iPhone-390 emulation in Chromium (real WebKit is not installable on the box), no layout change,
  no per-keystroke measuring. Screenshots go to `/workspace/auction-bid-app-notes/v160-shots/`.
- `test_v160_gp.py` — speed + mark travelling through 全體進度 and room sync (needs the local sync server on 8787,
  `AUTO_APPROVE_DEVICES=2`, and the v159 copy on 8826 for the old-phone check).
- `test_v160_server.js` — server keeps `rs` only with a valid rate (own server on 8857).
- The 現在 hold changed in v160: holding the number opens 速度; holding the lower 起 line / button edge, or a waiting 台,
  still opens 起點 (v133/v143 hold tests cover that).

## v161 (long-press ＋ / − under 現在 = speed)
- `test_v161_speed.py` — v160 automatic-speed checks (section A) plus: short tap ＋/− still 進度 ±1, long-press ＋ = +0.5 /
  − = −0.5 (手動), the long-press does not bump 進度, the big speed strip (text, 手動/自動 pill, 回到自動, auto-hide ~3 s),
  long-press 現在 → 起點 again, layout identical to v160, iOS callout/selection CSS and events. Viewports: Android 412,
  Android 320 @ 130 %, iPhone 390 emulated in Chromium. Screenshots: `/workspace/auction-bid-app-notes/v161-shots/`.
- `test_v161_pointer.py` — same long-press through pointer (mouse) events and keyboard Enter.
- Note: in the emulated-touch tests, closing a keypad by resetting `modal=null` in JS can leave Chromium hit-testing stuck on
  <html>; the tests close keypads by tapping the dark area instead.

## v162 (抄號 番茄 / 小番茄 size chips after a saved number)
- `test_v162_tomato_size.py` — real touch taps on Android 412 and iPhone 390 (emulated in Chromium): pick 番茄 and tap every
  size; save a tomato number with the item locked, then tap every size (chip must be selected, the saved lot must not change,
  the next number is saved with the chosen size, also while the next number is partly typed); unlocked + recent lot selected;
  lot-sheet size chips; 小番茄 大/中/小. Fails on v161 (24 checks), passes on v162.

## v163 (流標: hold a lot and slide down)
- `test_v163_flow_swipe.py` — hold ~350 ms on a lot in 拍賣中 and slide down ≥ 40 px (mostly vertical, same 台) toggles 流標 on/off
  (cue on the lifted row, undo toast, vibration); a quick slide without hold still scrolls the list; slide up / short / diagonal do
  nothing; tap still cycles; first tap after a swipe still works; long-press (no move) opens the sheet, which has one plain 流標 /
  取消流標 button and no 轉二市 / 移回 / 按住; dragging to another 台 still moves the lot; old secondMarket lots still listed.
  Android 412 + iPhone 390 (emulated), plus the mouse path. Screenshots: `/workspace/auction-bid-app-notes/v163-shots/`.
- v160/v161 speed tests now check the version with `>=`.
