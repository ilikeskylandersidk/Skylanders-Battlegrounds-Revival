# Status and next steps (2026-12-21)

Done:
- Owner's Pie64 save reset (backup in save_backups/pie64_2026-12-21_1250, incl. Manager state and written figures).
- Swappers tab in the Manager (pick top + bottom, counts as one Skylander), tested with a harness.
- Bridge/stubs rebuilt with -g0, -s, -ffile-prefix-map: no PC paths inside. patches.json == v22 patches.
- tools/make_icons.py + portal/icon_textures.json: figure pictures made from the player's own OBB
  (output identical to the old icons). Icons are no longer tracked (game art).
- build.py: XAPK -> patched, signed bg_v22.apk (+ new key on first run, password masked in logs).
  Rebuilt APK tested on Nougat64: bridge loads, script changes apply.
- Owner's 3 screenshots in docs/screenshots (metadata stripped) + docs/slideshow.gif.
- "Battlegrounds Manager.bat" launcher (needs Python).

Left (owner asks, via the coordinator):
1. Layout: BattlegroundsManager/ folder with the app (code, web, data), runtime folders icons/, figures/
   (drop-in dumps, any subfolder), figures/created/, settings + logs; patcher/ (tools + bridge);
   docs/. "Battlegrounds Manager.exe" in the main folder (PyInstaller, owner said yes to the download;
   install it in a venv under _analysis/tools). Retarget the desktop shortcut.
2. Figures: scan figures/ plus extra folders from a setting (owner's: ../dumps, read-only, progress to
   figures/saved). Drag-and-drop a dump onto the window. Category (game) per character from the table,
   not folder names. Every character shows even with no dump.
3. Create figure: 1 KB MIFARE image: random UID + BCC + manufacturer bytes in block 0; block 1 toy id,
   trading card id, variant, CRC16 (CCITT-FALSE); sector trailers: key A sector 0 4B0B20107CCB, others
   CRC48 of UID+sector (check against real dumps first). Test on Nougat64: accepted, unlocks, saves back,
   reloads after restart. Clean up after.
4. Public README.md: > [!NOTE] "This project was made by Claude AI and playtested by me." at the top,
   slideshow, details with the 3 stills, requirements, build, run, features, disclaimer, no dumps shipped.
5. Ask/flag: PortalIcon.png origin (asked the owner). Exclude until confirmed.
6. Final scan: no personal info in files or history; author ilikeskylandersidk
   <ilikeskylandersidk@users.noreply.github.com> on every commit (rewrite the first commit).
7. Push to https://github.com/ilikeskylandersidk/Skylanders-Battlegrounds-Revival, rebase on any remote
   initial commit; exe zip as a GitHub Release.
