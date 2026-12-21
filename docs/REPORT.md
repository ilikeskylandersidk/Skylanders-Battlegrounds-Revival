# Skylanders Battlegrounds: first analysis (2026-12-20)

> Development log, kept as it was written. Paths like `_analysis\...` and `portal\...` are the
> working folders of that time: the tools now live in `patcher\` and `BattlegroundsManager\`.

## Folder
- `Skylanders+Battlegrounds™_1.3.3_APKPure.xapk`: 677,876,391 bytes
- `Skylanders - Battlegrounds v1.3.2 [com.activision.skylanders.battlegrounds] (iOS 5.1).ipa`: 800,148,921 bytes
- The originals are unchanged. Everything below is in `_analysis\`.

## XAPK (`_analysis\xapk`, `_analysis\apk`)
- manifest.json: package `com.activision.skylanders.battlegrounds`, version 1.3.3 (code 29), minSdk 14, target 14.
- One OBB: `Android/obb/com.activision.skylanders.battlegrounds/main.29.com.activision.skylanders.battlegrounds.obb` (659,043,451 bytes).
- The OBB is not a zip. It is an **IGA archive** (magic `IGA\x1a`, version 0x0A), Vicarious Visions' Alchemy format. It contains:
  `Install\android\Data\alchemy.xml`, `archives\Game.iga`, `Game_atitc.iga`, `Game_dxt.iga`, `Game_pvrtc.iga`,
  `lowEndShaders.iga`, `system\build.igz`. The Game_* files are per-GPU texture-format variants.
- APK: `classes.dex`, `assets/Data/alchemy.xml` (build path `S:\Perforce\ignition-sky3\...`), and native libs for armeabi-v7a and x86:
  `libBattleGrounds.so` (16 MB arm / 20 MB x86), `libbedrock.so` (7 MB), `libgnustl_shared.so`, `libandroid.so`.

## Engine
- Not Unity. It is Vicarious Visions' native C++ **Alchemy / "Ignition"** engine (`com.vvisions.Ignition.IgnitionNativeActivity`, `.igz` assets, `.iga` archives).
- Online features come from **Bedrock** (`libbedrock.so`, `com.vvisions.bedrock.*`), Activision's mobile layer on **Demonware** (LSG = Lobby Service Gateway).
- The .so files keep C++ symbol names (e.g. `bedrock::brLSGManager::handleErrorEvent`), so patching is practical.

## Server and network references
- Demonware (libbedrock.so, also in the IPA): `activate.amp.demonware.net` (Bedrock web pages, cookie domain),
  `wls-dev.amp.demonware.net`, `wls-test.amp.demonware.net`, `skyshd-console-{auth,lobby}.{prod,cert,dev}.demonware.net`,
  `brk-pc-{auth,lobby}.{prod,dev}.demonware.net`, `stun.{us,eu,jp,au}.demonware.net`.
- Bedrock PHP endpoints `https://<host><path>php/utils/*.php` and `php/ui/bedrock/*.php`: anonymousLogin, registeredLogin,
  getLsgTicket, getRefreshedTokens, getProfileInfo, getDisplayNames, getLinkedAccounts, serverCache, getURLWhitelist,
  syncConsoleUnlockedContent, getContentUnlockIdsFromPlayerId, weakLink/weakUnlink, getWeakFriends, getSupportCode;
  UI pages loginTerms, commonTermsStandalone, profileFriends, profileGames, profileSupport, toylinkIndex, commonInterstitialAd.
  Android x86 lib also has eliteAuthRedirect, facebookAccount, facebookUserDetails, lookupAbToDwIdMap.
- `https://test-bedrock-secure.activision.com/emergencyMessage.js`
- libBattleGrounds.so: `ignition.vvisions.com`, `newman.vvisions.com` (crash/bug reporter config), Swrve analytics
  (`activision.api.swrve.com/1/`, `activision.abtest.swrve.com/api/1/`, `activision-debug.api.swrve.com/1/`).
- classes.dex (third-party SDKs): Flurry, Kochava, Facebook Graph, Google Play Games/Plus scopes, Swrve content CDN.
- Config asset referenced in code: `project:/game_bedrock_settings.igz` (inside the IGA data; likely holds the environment/host).

## Offline / error paths (strings)
- `BR_LOGGED_IN_ANONYMOUSLY_OFFLINE`, `BR_LOGGED_IN_REGISTERED_OFFLINE`, `BR_CLOUDSTORAGE_CONNECTION_OFFLINE`, `BD_AUTH_SERVER_UNAVAILABLE_ERROR`
- "Not connected to LSG. The Content Streaming service is therefore inaccessible." / "...Pooled Storage..."
- `brDialogManager_delegateLostConnectionCancel` / `...LostConnectionLogout`, `delegateNetworkConnectionStatusChanged`

## Crash on BlueStacks (Pie 64, x86 libs chosen)
Logs: `_analysis\launch_log.txt`, `_analysis\launch_log_offline.txt`.
- The package is installed (1.3.3, primaryCpuAbi=x86), and the OBB is in place on /sdcard.
- Sequence: IgnitionDownloaderActivity, then IgnitionNativeActivity; Bedrock init (cookies for `.activate.amp.demonware.net`),
  IAP init, Kochava init, `ALCHEMY: XXXX Window init`, EGL context 3.2, OpenSL audio, then
  **`Process ... exited due to signal (11)` (SIGSEGV) about 2-4 s after Window init**. No Java exception. No tombstone is readable (shell has no access).
- A WebView `PacProcessor` NoClassDefFoundError is logged but is harmless (logged at info level, and startup continues).
- I tried a second launch with `svc wifi disable; svc data disable`, but BlueStacks still reported Wi-Fi connected, so that test
  did not separate network vs. graphics. Network was re-enabled afterwards.
- Likely causes still open: (a) a native crash in the Bedrock/Demonware login once its server lookups fail, or
  (b) graphics/texture-variant selection (dxt/atitc/pvrtc) on BlueStacks' GPU. Getting a native backtrace is the next step.

## IPA (`_analysis\ipa`)
- Bundle `com.activision.skylanders.battlegrounds`, version 1.3.2, iOS 5.1 minimum, binary `Payload/BattleGrounds.app/BattleGrounds`
  (10 MB, thin armv7 Mach-O, **cryptid 0 = not encrypted**). URL scheme `skylandersbattlegrounds`.
- Same engine: `data/alchemy.xml` and `data/archives/*.iga` (game.iga 637 MB, plus stream/ low/mid-end variants).
- Hostnames are the same as Android. iOS-only differences: Swrve uses `https://%d.api/content/link.swrve.com` (app-ID prefixed),
  `swrve-content.s3.amazonaws.com`, `control.kochava.com/track/kv_options.php`. No Managed DLLs (not Unity).

## Crash location (2026-12-20, second pass)
- `adb bugreport` (`_analysis\bugreport.zip`): "NO TOMBSTONES". Android's crash handler never sees the crash, because
  the WebView that Bedrock loads installs Chrome's Crashpad SIGSEGV handler, and Crashpad saved nothing.
- I ran the game under `strace -f -i` (traced through the `wrap.<package>` property and a script in /data/local/tmp,
  no root needed; both removed afterwards). Logs: `_analysis\strace.txt`, `_analysis\strace2.txt`.
- The fatal fault: thread = the game's native main thread, `SIGSEGV SEGV_MAPERR si_addr=0x10`,
  IP = libBattleGrounds.so (x86) **file offset 0xd407fa = `JuiceIgVisualSystem::update()` + 0x2a**.
  (An earlier SIGSEGV at 0x10 inside boot-framework.oat is ART's normal Java null check, not the crash.)
- Disassembly of that function: it loads `Core::igTContext<Gfx::igBaseVisualContext>::_instance`, calls virtual slot 0x74 =
  **`Gfx::igOglVisualContext::getBackBufferColorSurface()`**, which returns NULL, then reads `[result+0x10]` / `[+0x14]`
  (back-buffer width/height). So **the GL back-buffer surface was never created**.
- The native code made no DNS lookups and no Demonware connections before the crash (the only network was Kochava from Java).
  **Verdict: a graphics/renderer problem on BlueStacks, not the dead servers.** I did not change the hosts file, since it isn't needed.
- BlueStacks Pie64 currently uses `graphics_renderer="vlcn"` (Vulkan) and reports its GPU as "Qualcomm Adreno 650, GLES 3.2".
  The OBB carries Game_atitc / Game_dxt / Game_pvrtc texture sets. An Adreno name likely selects ATITC textures,
  which the emulated GL may not support. Next tests: renderer OpenGL / DirectX, and a different GPU name.
  These need a BlueStacks restart, which is not done yet.

## Core of Light launcher (not modified)
- `battlegrounds\SkylandersCoreOfLight-main\`: C++ source (CMake, ~60 .cpp / 54 .h in `src\`), no built exe in the folder.
  Upstream project github.com/tsapZ/SkylandersCoreOfLight: a launcher for the recompiled Xbox 360 and 3DS Skylanders games.
- Portal and figure code: `src\figures_ui.*`, `figure_import.*`, `wiiu_figures.*`, `soul_gems.*`; real-portal support uses libusb
  (VID 0x1430). To be looked at once the game runs.

## Renderer tests (2026-12-20, after the user's OK)
- Backup: `_analysis\bluestacks.conf.bak`. Changed only `bst.instance.Pie64.graphics_renderer`.
- OpenGL (`gl`): same crash, SIGSEGV about 1.6 s after "XXXX Window init" (`launch_log_gl.txt`, `screen_gl.png`).
- DirectX (`dx`): same crash, SIGSEGV about 1.7 s after "XXXX Window init" (`launch_log_dx.txt`, `screen_dx.png`).
- Reverted to `vlcn` (the original). The conf now differs from the backup only in BlueStacks' own boot_duration/session_id counters.
- GPU name: Pie64's conf has no GL-renderer override. The "Adreno 650" string follows the device profile (`stou`), so I didn't change it.
- So the renderer backend is not the cause. The back buffer is missing in all three, so the engine's EGL/back-buffer setup is failing (or racing)
  on this Android/emulator in a way that doesn't depend on the host renderer.

## Nougat64 test (Android 7.1.1, DirectX renderer, GLES 3.0 via ANGLE)
- Installed the APK and pushed the OBB on the Nougat64 instance (adb 127.0.0.1:5556); nothing else there was changed.
- Same crash, and this Android writes a proper backtrace (`launch_log_n64.txt`):
  ```
  #00 JuiceIgVisualSystem::update()+42          (0xd407fa, getBackBufferColorSurface() returned NULL)
  #01 JuiceIgVisualSystem::initialize()+60
  #02 JuiceInstance::initialize(const char*)+245
  #03 AlchemySystems::initializeAgilJuice()+139
  #04 AlchemySystems::finishInitialize()+103
  #05 ignitionFinishInitialize()+68
  #06 ignitionInitialize()+146
  #07 igMain(int, char**)+94
  #08 android_main+403
  ```
- So the UI system (Juice) is set up while the GL visual context has no back-buffer surface yet, on two Android versions and
  three host renderers. Next step: find where `_backBufferColorSurface` is set in igOglVisualContext and why it is skipped.
- The Nougat64 instance was closed afterwards. Battlegrounds stays installed there.

## ROOT CAUSE FOUND AND PATCHED: past the logo (2026-12-20)
- capstone 5.0.9 and pyelftools were already installed in Python 3.13, so nothing was downloaded. Helper scripts are in the session scratchpad.
- The back-buffer field is `igOglVisualContext+0xf78`. Its only writer is `Gfx::igPlatformVisualContext::open(const igVideoFormat*)` (0xaf5220).
  That function calls eglGetDisplay, eglInitialize, createEglSurface, eglCreateContext(EGL_CONTEXT_CLIENT_VERSION=2), eglMakeCurrent,
  then `eglQueryContext(EGL_CONTEXT_CLIENT_VERSION)` and **returns early unless the answer is exactly 2** (`cmp [esp+0x30],2 / jne` at 0xaf5348).
  BlueStacks (and most modern GPUs) hand back an ES **3** context for an ES2 request ("eglCreateContext: maj 3 min 2"), so open() quits
  before setting the back buffer, and Juice crashes later on the NULL.
- Patch (x86 lib only): file offset **0xaf534d `75 b1` (jne) -> `7c b1` (jl)**, so any version >= 2 is accepted.
- Builds in `_analysis\patched\`: `bg_patched_v1.apk` (re-signed with a self-made test key `bg-test.jks`, passwords in `bg-test-key.txt`),
  plus `bg_unsigned.apk` and the patched .so. The original XAPK is untouched.
- Tested on **Nougat64**, where I uninstalled my own earlier install and installed bg_patched_v1.apk with the OBB. The game runs (90 s+, no crash) and shows the
  title screen with the element bar and **"Connecting..."** (`screen_n64_patched.png`, `launch_log_n64_patched.txt`).
- Next blocker: the online login (Bedrock / Demonware). Not yet patched on Pie64 (that needs an uninstall of the original there).
- armeabi-v7a lib not patched (BlueStacks uses x86). Real ARM phones would likely need the same fix in the ARM lib.

## Login work, round 1 (2026-12-20)
- On "Connecting..." the game opens no connection to Demonware. DNS for `activate.amp.demonware.net` fails (unknown host).
  `skyshd-console-auth.prod.demonware.net` still resolves (185.34.107.28). The only socket open is the Kochava tracker.
- The game logic runs as **.NET scripts inside the IGA data** (`DotNet::DotNetMethodCall`). Scripts read the login state through
  `BedrockInterface::getUserConnectionStatus / getUncachedUserConnectionStatus / getConnected / getCloudStorageConnectionStatus`,
  and get the `BedrockCallbacks::connectionStatusChanged` event (fired from `BedrockManager::handleConnectionStatusChangedCallback`).
- brUserConnectionStatus values, from the enum name table at 0x129b954: 0 LOGGED_OUT, 1 LOGGING_IN_ANONYMOUSLY, 2 LOGGING_IN_REGISTERED,
  3 ANON_ONLINE, 4 REGISTERED_ONLINE, 5 ANON_OFFLINE, 6 REGISTERED_OFFLINE.
- **v2** (`patched\bg_patched_v2.apk`, patch list in `patches_v2.json`): v1, plus both status getters forced to return 5.
  Result on Nougat64: **still "Connecting..."** (`screen_n64_v2.png`). So the script waits for something else, probably the
  status-changed event or a Bedrock task, not just the status value.
- I tried the Rvc64 instance (Android 11, has strace) to trace it. Android 11's permission-review screen blocks the launch, and ADB taps
  don't register on that instance. I removed the test install and OBB from Rvc64 and closed it.
- Next options: (a) trace on Pie64 (has strace) once the original there may be replaced; (b) write an IGA extractor to read the
  login script; (c) point Bedrock's hosts at a local stand-in server (as for Battlecast) and see which calls it makes.

## Login solved: v7 reaches the game (2026-12-20)
**Result: `patched\bg_patched_v7_sidebyside.apk` gets past "Connecting..." into the tutorial (Flynn's intro) on Pie64.**

How I got there:
- **Side-by-side install.** Builds are now repackaged as `com.activision.skylanders.bgrnds.revive` (`tools\rename_pkg.py`, same-length name swap in the
  binary manifest), so they install next to the untouched original. The OBB is copied to `/sdcard/Android/obb/<new name>/main.29.<new name>.obb`.
- **v3/v4: no traffic to Activision.** All Bedrock/Demonware host names in `libbedrock.so` point at this PC:
  - the web host goes to `127.0.0.1:8090` over http;
  - Demonware auth/lobby and STUN go to `127.0.0.1`;
  - Swrve and emergency-message URLs go to `127.0.0.1:8090`.
  `adb reverse tcp:8090` and `tcp:3074` carry them to `_analysis\stub\bedrock_stub.py`. That server answers `php/utils/anonymousLogin.php` with the keys
  `brTaskGetLsgCredentials::getCredentials` wants (`ciphertextTicket, username, clientKey, abUserID, abToken`), logs everything to
  `stub\requests.log`, and only logs the Demonware lobby socket (port 3074, a binary protocol I did not rebuild).
- **Data archives decoded.** `tools\igaextract.py` unpacks IGA v10 archives. Block tables (S/M/L) give chunk offsets in 0x20 units; the top bit marks a
  compressed chunk. Chunks are LZ4 on iOS and raw deflate on Android, where the archive mode's top nibble is 1. The Android OBB is itself an IGA holding
  `Game.iga` and others.
- **Scripts decoded.** `tools\vvldis.py` disassembles `.vvl` script libraries. Their bodies are plain CIL:
  - method tokens: odd = external ref (header table, index = token>>1), even = this file's own method (blob table, index = token>>1);
  - instance field tokens index the field-name table;
  - `ldstr` is an offset into the user-string blob.
- **Root cause of "Connecting...".** `LoadingScreenTextBehavior.onUpdate` shows `TextData.ConnectingToActivate` while
  `ActivateHelper.isLoggedIn()` is false. That needs `BedrockInterface.getUserConnectionStatus()` to be 3–6. The native binding
  `BedrockInterface::getUserConnectionStatus_Internal` (0x7eb130) returns 0 when the script-side object is null, so it never reached my v2 patch.
  **v7** makes the binding return 5 (`LOGGED_IN_ANONYMOUSLY_OFFLINE`) directly: patch at 0x7eb14f, `mov edx,5` + nops.
- v5 (cloud-storage status forced to OFFLINE) and v6 (content deployment off) are in the v7 patch list too; they may not be needed.

Still talking to the internet:
- Kochava (`control.kochava.com`, from Java code);
- Swrve analytics from `libBattleGrounds.so` (its own `activision.api.swrve.com` URLs at 0x1004fac);
- Google Play/IAP services.
None of them carry login.

## v8 and the "Coming Soon!" lock (paused 2026-12-20)
- v8 (`patched\bg_patched_v8_sidebyside.apk`) also renames the Kochava/Swrve/Flurry/Facebook/vvisions hosts in classes.dex and the native libraries to
  non-existent names (`.com`→`.coa`, keeps dex string order; dex SHA-1/Adler fixed by `tools\build_apk2.py`). It starts with no stand-in server and no adb reverse.
- Tutorial works up to the roster step, where every Skylander shows "Coming Soon!" and Terrafin can't be picked.
  Cause: `ProgressionState.updateSwrveSkylanderEconomy` sets `SkylanderDataDef._available` from `BedrockInterface.getRemoteVariableAsInt("<Name>-Available", default)`.
  The native binding `getRemoteVariableAsInt_Internal` (0x7eadb0) returns 0, not the default, when its `this` is null - the same null-object problem as
  `getUserConnectionStatus_Internal`. Fix to try: nop the `je` at 0x7eade3 (the callee ignores `this`), same for AsFloat (0x7ead2f) and check AsString.
  Probably every BedrockInterface binding sees a null `this`; user-cache variables (possible save path) need checking too.

## Portal check (2026-12-20)
- **Android build: the portal is compiled out.** The full portal stack is in `libBattleGrounds.so`: `tfbPortalDriver_V2` (USB-style 32-byte report protocol),
  `tfbRfidTag`, `tfbSpyroTag` (figure data, checksums, AES), `TagUpdater`, plus the script bindings `PortalController` and `PortalTag`. The scripts
  (`Scripts.PortalComponent`: connect, read tags, toy type, portal colour, battery) use all of it. But the platform glue is empty stubs:
  `portalInitialize/Update/Connect/Disconnect` (0x6c4870..) are `ret`, `portalIsConnected` returns 0, `portalGetDriver`/`portalGetTagUpdater` return
  null, and `PortalController::get_SupportedByDevice` returns 0. The manifest has no Bluetooth or USB permission, the dex has no BLE code, and the roster
  UI has an `AndroidHidePortals` element.
- **iOS 1.3.2** links ExternalAccessory with protocol `com.activision.portal` (the MFi Bluetooth tablet portal). That is not BLE GATT.
- No debug or virtual portal: `tfbSpyroTestTags::getTestTag` is a stub. DebugHelper only has a fake battery switch.
- **Core of Light**: its portal (real USB/HID portals plus a "portal menu" of virtual figures) lives in its `skylanders-portal` library, which is an empty
  submodule here. It runs inside its recompiled Xbox 360 games. Figure files are 1 KB dumps / .sky in `Documents\Skylanders\Figures`, which doesn't
  exist on this PC. There is no build toolchain here (no CMake, MSVC, clang or NDK).
- **Bridge idea:** replace the six stub functions with a small x86 shim. It would own a `tfbPortalDriver_V2` and pass 32-byte reports
  (`reportOut`/`internalReportIn`) over a TCP socket to 127.0.0.1 (`adb reverse`), with `SupportedByDevice` returning 1. On the PC, a small portal emulator
  answers the standard commands (R/A/Q/W/S/C/J/L) from 1 KB figure dumps, or relays to a real USB portal, or later to the Trap Team BLE portal through Windows.

## v18: local figure unlocks, the 5 Coming Soon Skylanders, real portal (2026-12-20)
- `patched\bg_v18.apk` = v17 + these bridge hooks (`portal\bridge\make_patches.py`, `patches_v18.json`):
  - `BedrockManager::listContentUnlocks` (0x6fe080) -> the bridge's own table of {toy, variant} pairs. The bridge records a pair when the
    portal answers a read of block 1 and keeps the list in `/data/data/<pkg>/files/portal_unlocks.bin` (wiped by `pm clear`, like the save).
    The table's empty marker is 0, so entries carry bit 16 (the scripts only get the low 16 bits). Swap Force halves are left out
    (the game has no progression for them).
  - `listContentUnlocks_Internal` (0x7ec1b1) called even with a null `this` (it returned null to the scripts).
  - After a new figure (and once per session) the bridge fires Bedrock event 7 (handler 0x6ff260), which ends in the script's
    `ActivateHelper.contentUnlockSyncComplete` -> `refreshExternalUnlocks`. During that call `getUserConnectionStatus_Internal`
    (0x7eb14f, was v7's fixed 5) answers 4, so the script refreshes at once instead of waiting for the next save load.
  - `BedrockInterface::getRemoteVariableAsInt` (0x70e270): keys ending in `-Available` return 1 (Scratch, Fryno, Dune Bug, Wind-Up,
    Punk Shock); every other key returns its default, as before.
- Checked in the force-on test build (`bg_v18_forceon.apk`) with Bash: recorded (toy 4, variant 0), the game read the list back with
  1 figure, no crash. Not checked on the roster screen (needs the tutorial played through).
- `portal\real_portal.py`: real USB portal (1430:0150) through Windows hid.dll, reports relayed unchanged. The portal window has an
  Auto / Real portal / Virtual switch. Tested with a stand-in device only.

## v19: achievements, cheats switch, boss replay gems, no buy-Skylander button (2026-12-20)
- `patched\bg_v19.apk` = v18 + (`portal\bridge\make_patches.py`, `make_il_patches.py`, `patches_v19.json`):
  - GameCenter (Google Play Games on Android) is replaced by the bridge. `findAchievementInternal` (0x860170) and `submitAchievement`
    (0x8605c0) go to the bridge, which keeps `files/achievements.bin` (36-byte records: name, percent, done) and, about 45 frames after
    the scripts' GameCenter callback exists, calls `onLoadAchievementsSuccess` (0x860380) so the scripts load the saved progress.
    `getAchievementIdentifierFromName` returns the name itself (`ret 4` caller: `add esp,4` after the `igStringRef::operator=` call).
    The scripts see GameCenter as available and signed in (call sites 0x7e667a, 0x7e661a); `showAchievements` and
    `loadAchievements` are `ret`.
  - Progress goes to the PC over the portal link as 32-byte frames `'Z' 'A' percent done name`; the PC sends `'Z' 'H'` (resend all)
    and `'Z' 'C' flag` (cheats switch). The portal relay drops 'Z' frames, so a real portal never sees them.
  - Remote variable `ShippedUpdateVersion` answers 3 while the cheats switch is on, else 0. Above 2 it enables
    `RosterElementListCheatManager.doCheats` (element buttons 0,7,1,6,2,5,3,4 then the cheat's own button). Checked: with the switch off
    the money code did nothing; on, gems 260 -> 3600 and coins 0 -> 1000.
  - Two script changes, written into the loaded IL in memory (the bridge scans its rw anonymous mappings for the old method body):
    `LevelProgress.getGemCountReward` pays 8 gems for a replay of a boss (`_chestsTotal == 1`) and 0 for other replays;
    `RosterDetailsUnlockBehavior.updateUnlock` hides the gem unlock button outside the tutorial.
  - The script changes and the achievement load run from the glue calls the scripts make every frame, so they work in the
    tutorial too, where the portal is off.
- PC side: the window is now **Battlegrounds Manager** (Portal / Achievements / Cheats); desktop shortcut renamed to match.

## v20 to v22: cheats pause, variant grouping, intro, sound (2026-12-20)
- v20: achievements pause while the cheats switch is on (the bridge stops forwarding 'Z' 'A' progress and the game is told its
  saved progress again when cheats go off). The Manager groups every figure of one character (series, colour, chase, later-game
  releases) under one drop-down by the game's character id; legendaries stay separate, as the game counts them separately.
- Intro movie: the Android lib has no Bink decoder (no `BinkOpen` or movie player), so the intro cannot play. Left out at the
  owner's choice; the movie is in `cutscenes\mp4\`. The 708 MB `patched\main.29.intro.obb` built for that test is no longer needed.
- v21, silence: FMOD Ex's `FMOD_DSP_Connection_MixStereoToStereo_SIMD` (0xdf6e20) and `MixMonoToStereo_SIMD` (0xdf6ce0) were built
  for NEON; in the x86 build the vector block is compiled out and only the `len & 3` / `len & 7` remainder loop is left, so every
  channel mixed into a group was zero. Proof: the audioserver mixer buffer (read from `/proc/<pid>/mem` as root on Nougat64) was all
  zeros while Chrome's audio showed up there. Patch: jump to the plain per-sample loop with the full count.
- v22, buzz: the same stripping in `FMOD_Resampler_Linear` (0xe12760). Its special cases for 8- and 16-bit mono (`and ecx,7`,
  0xe130ea / 0xe13198) and stereo (`and esi,3`, 0xe13248 / 0xe13327) kept only the remainder loop, so about 95% of each resampled
  block stayed empty (non-zero samples only near the end of each 256-sample block). Patch: `and r,n` -> `test r,r; nop`, so the
  plain loop runs for every frame. The other `and ...,3` sites in the resamplers sit after a real unrolled loop and are fine.
  The IMA ADPCM decoder (`IMAAdpcm_DecodeS16`) was checked separately: its output matches a Python decode bit for bit.
  Verified with capture DSPs in a test-only bridge build (`-DSOUND_DIAG`): channel, group and system output are continuous, and
  the ambient channel's spectrogram matches the source decoded from `sounds-lowmem/AMB_Title_Menu.pak`. Owner confirmed by ear.
- v22 also raises minSdkVersion 14 -> 17 (`tools\rename_pkg.py`). The manifest has no targetSdkVersion, so Android takes the
  minimum; 17 is the lowest that stops Android 9's "built for an older version of Android" warning. Checked on Pie64: no warning.
- Installed on Pie64 in place; the owner then asked for a fresh save: `pm clear` (OBB kept), old save backed up in
  `save_backups\pie64_2026-12-21\`.
