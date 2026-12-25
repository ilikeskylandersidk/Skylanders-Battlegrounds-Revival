# Skylanders Battlegrounds revival

> [!NOTE]
> This project was made by Claude AI and playtested by me.

![The revived game and the Battlegrounds Manager](docs/slideshow.gif)

<details>
<summary>Screenshots</summary>

![Playing the revived game](docs/screenshots/1-gameplay.png)
![The Battlegrounds Manager: the Portal tab](docs/screenshots/2-manager.png)
![A Skylander summoned from the virtual portal](docs/screenshots/3-summon.png)

</details>

Skylanders Battlegrounds (2014, Android) running again, offline, in BlueStacks 5 on Windows, with a
virtual Portal of Power on the PC (or your real USB portal). It also runs on an Android phone, with
the virtual portal on the phone: see [Playing on Android](#playing-on-android).

The revived game installs as its own app, `com.activision.skylanders.bgrnds.revive`, next to the
original one if you have it. **No game files are included here**: you build the revived game from
your own copy of Skylanders Battlegrounds 1.3.3 (Android XAPK), and you bring your own figures.

## What you need

- Windows with [BlueStacks 5](https://www.bluestacks.com/) (an Android 9 "Pie 64-bit" instance by
  default), with **ADB turned on** in BlueStacks settings (Advanced).
- Your own copy of the game: `Skylanders Battlegrounds 1.3.3` as an `.xapk` file.
- To build the game once: [Python 3.10+](https://www.python.org/) and a Java JDK (for example
  [Microsoft Build of OpenJDK](https://learn.microsoft.com/java/openjdk/download)) for signing.

## BlueStacks setup

1. Download this project (Code > Download ZIP, or the Release) and unzip it.
2. Build the game from your XAPK, in the project folder:
   ```
   py -I build.py "Skylanders Battlegrounds 1.3.3.xapk"
   ```
   It patches the game, signs it with a key made on your PC (kept in `patcher\key\`; keep it, updates
   need the same key), puts the game in `BattlegroundsManager\game\` and makes the figure pictures
   from the game's own art. Nothing is uploaded anywhere.
3. Start **Battlegrounds Manager.exe** (from the Release; or `Battlegrounds Manager.bat` if you have
   Python). The first time it installs the game in BlueStacks and copies its 650 MB of data.

If your BlueStacks instance isn't `Pie64`, add `"bluestacks_instance": "Nougat64"` (or its name) to
`BattlegroundsManager\settings.json`.

## How to play

1. Start **Battlegrounds Manager**. It opens its window, starts BlueStacks and then the game.
2. Play in BlueStacks. Keep the Manager open: it is the portal. Closing it closes the portal.

The Manager window has three tabs:

- **Portal**: the Portal of Power. One card per character as the game counts them; its drop-down
  holds every version of that character: your own figure files, and the known figures you don't
  have, marked "(new)". Click a figure to put it on the portal, click it again to take it off.
  The game takes at most 2 Skylanders at once, plus the Treasure Chest. The **Swappers** tab holds
  the Swap Force tops and bottoms: pick a top and a bottom, see the combined Skylander (Wash Jet,
  Doom Hoot...), and put both on together. A top and a bottom count as one Skylander, as in the
  game. The switch on the right picks **Auto** (a real USB portal when one is plugged in),
  **Real portal** or **Virtual**. The real portal was tested with a SuperChargers portal; other USB
  portals (Spyro's Adventure to Imaginators) use the same commands and should work too.
- **Achievements**: all 31 of the game's achievements, with what each needs, your progress and the
  date you earned it. A pop-up shows each one as you earn it.
- **Cheats**: off at first. See below.

### Your figures

- **No dumps? No problem.** Pick any figure: the Manager makes a new, blank one (like a toy fresh
  from the box) in `BattlegroundsManager\figures\created\` and puts it on the portal. The game sets
  it up and saves your progress to it, like a real toy.
- **Have dumps of your own figures?** Drop the files (`.bin`, `.dump`, `.sky`, 1 KB each) in
  `BattlegroundsManager\figures\` (any subfolder), or drag them onto the Manager window.
- **Keep your collection elsewhere?** Add its folder with "Add a folder..." in the Portal tab. Those
  folders are only read: when the game saves to one of those figures, it saves to a copy in
  `figures\saved\`, so your dumps are never changed.
- Figures in `figures\` itself are updated in place; the first time, a backup `NAME.bin.orig` is made.
- No figure files are included in this project.

## Playing on Android

The same revived game also runs on an Android phone. The Manager (the virtual portal, achievements
and cheats) runs on the phone itself in [Termux](https://github.com/termux/termux-app), so once it is
set up you don't need a PC to play.

**Tested on Android 11.** The game, the emulated (virtual) portal and achievements
all work. A real USB portal plugged into the phone is not supported: use the virtual portal.

### What you need

- **An Android phone that can run 32-bit ARM apps** (`armeabi-v7a`). Most phones can, including
  most `arm64` phones. Some recent phones run 64-bit apps only, and the game can't
  run on those.
- **On the phone:**
  - [Termux](https://github.com/termux/termux-app/releases)
  - [Termux:Widget](https://github.com/termux/termux-widget/releases), for a home-screen button
  - optionally [Termux:API](https://github.com/termux/termux-api/releases), for reminders

  Get all three from GitHub or [F-Droid](https://f-droid.org/packages/com.termux/), and all from the
  same place: the Google Play versions are old and don't work with each other.
- **On the PC:**
  - the build tools from [What you need](#what-you-need) above
  - [Android platform-tools](https://developer.android.com/tools/releases/platform-tools) (`adb`)
  - a USB cable
- **Root (Magisk) is not needed.** Only the Cheats tab's buttons use it (see step 7).

### 1. Build the phone version of the game

In the project folder on the PC, build the ARM version from your own XAPK. It has the same fixes as
the PC version.
```
py -I build.py --phone "Skylanders Battlegrounds 1.3.3.xapk"
```
This makes `BattlegroundsManager\game\Battlegrounds-phone.apk` and the game's data file (the OBB)
next to it.

### 2. Turn on USB debugging

1. On the phone, open Settings > About phone and tap **Build number** 7 times.
2. In Settings > System > Developer options, turn on **USB debugging**.
3. Plug the phone in and allow the PC when the phone asks.
4. `adb devices` on the PC should now list the phone.

### 3. Install the game and its data

On the PC, in the project folder, run:
```
adb install BattlegroundsManager\game\Battlegrounds-phone.apk
adb push BattlegroundsManager\game\main.29.com.activision.skylanders.battlegrounds.obb /data/local/tmp/bg.obb
adb shell "mkdir -p /sdcard/Android/obb/com.activision.skylanders.bgrnds.revive && cp /data/local/tmp/bg.obb /sdcard/Android/obb/com.activision.skylanders.bgrnds.revive/main.29.com.activision.skylanders.bgrnds.revive.obb && rm /data/local/tmp/bg.obb && chmod 775 /sdcard/Android/obb/com.activision.skylanders.bgrnds.revive && chmod 664 /sdcard/Android/obb/com.activision.skylanders.bgrnds.revive/*.obb"
```
- **Why the copy:** Android 11 and later don't let `adb push` write straight into `Android/obb`, so
  the data goes through `/data/local/tmp`.
- **Why the `chmod`:** the copy belongs to adb, and the last two commands let the game read it.
  Without them the game loads to the end and starts again from 0, over and over.
- **Warnings are normal:** the phone may say the app was built for an older version of Android, or
  Play Protect may ask about an unknown app. The game is signed with your own key, not by a store.
  Choose to install anyway, or "More details" > "Install anyway".

### 4. Install the Manager in Termux

Copy the Manager to the phone's Download folder. On the PC, in the project folder, run (this leaves
out `game\`, which is big and not needed there, and your PC `settings.json`):
```
adb shell mkdir -p /sdcard/Download/BattlegroundsManager
adb push BattlegroundsManager\figures BattlegroundsManager\icons BattlegroundsManager\phone BattlegroundsManager\web BattlegroundsManager\achievements.json BattlegroundsManager\game_figures.json BattlegroundsManager\icon_textures.json BattlegroundsManager\portal_app.pyw BattlegroundsManager\real_portal.py BattlegroundsManager\skyfigure.py BattlegroundsManager\virtual_portal.py /sdcard/Download/BattlegroundsManager/
```
(You can also copy those files over USB with File Explorer.)

Then open Termux on the phone and run:
```
pkg install python
termux-setup-storage
mkdir -p ~/battlegrounds && cp -r ~/storage/downloads/BattlegroundsManager ~/battlegrounds/
```
- Answer `y` if `pkg` asks.
- Allow storage access when `termux-setup-storage` asks.

### 5. Add the home-screen button

In Termux, run:
```
mkdir -p ~/.shortcuts && echo 'bash ~/battlegrounds/BattlegroundsManager/phone/manager.sh' > ~/.shortcuts/Battlegrounds
```
Then long-press the home screen, open Widgets, and add **Termux:Widget** (the 1x1 "Termux shortcut"
widget, or the list). Pick **Battlegrounds**.

To give the button a picture, put a PNG of your own at `~/.shortcuts/icons/Battlegrounds.png`.
None is included here. Then add the widget again.

### 6. Play

1. Tap **Battlegrounds** on the home screen. The Manager starts, opens in the phone's browser, and
   starts the game.
2. Switch between the game and the Manager with the phone's recent-apps button.
3. Use the Manager page as on the PC: put figures on the portal, look at Achievements.
4. The Manager is the portal, so keep it running while you play. Termux shows a notification while it
   runs.
5. Tapping the button again while the Manager runs opens its page again.

**Figures:** pick any figure in the Portal tab and the Manager makes a new one. Or put your own dumps
in `~/battlegrounds/BattlegroundsManager/figures/`.

**Closing the Manager:** in Termux, run:
```
bash ~/battlegrounds/BattlegroundsManager/phone/stop_manager.sh
```
You can also use "Exit" in Termux's notification.

**Without the button:** you can also start the Manager by running
`bash ~/battlegrounds/BattlegroundsManager/phone/manager.sh` in Termux.

### 7. Cheats on the phone

The Cheats tab's buttons tap the code in for you, and on a phone that needs root (`su`). Magisk asks
Termux once. Without root, switch the cheats on and tap the code yourself on the roster screen.

### 8. Reminders (optional)

The game's own notifications came from Activision's servers, which are gone. `phone/reminders.sh`
posts two reminders of its own instead:

- one after 2 days without playing, and one after 7
- only between 10:00 and 21:00
- tapping a reminder opens the game

Playing counts when you start from the button or a reminder, or while the Manager runs.

Reminders need the Termux:API app (see [What you need](#what-you-need-1)). Then in Termux, run:
```
pkg install termux-api
bash ~/battlegrounds/BattlegroundsManager/phone/reminders.sh --install
```
To turn them off, run:
```
bash ~/battlegrounds/BattlegroundsManager/phone/reminders.sh --remove
```

### Updating

- **A new game build:** run `adb install -r BattlegroundsManager\game\Battlegrounds-phone.apk`. The
  `-r` keeps your progress. Build with the same key in `patcher\key\`.
- **A new Manager:** copy the new `BattlegroundsManager` files over the ones in
  `~/battlegrounds/BattlegroundsManager/`, but keep your `figures/` and `settings.json`.

## What the revival changes

**Portal**
- The Android game had its portal code but no way to reach a portal. A small bridge in the game now
  connects to the Manager on the PC, which acts as the portal (from figure dumps) or passes the game
  through to a real USB Portal of Power.
- A figure you put on the portal unlocks that Skylander in the game for good, as the toy codes used to.
- The Treasure Chest (Hidden Treasure / Platinum Treasure Chest) works: more coins in battles while
  it is on the portal.

**Gems and the shop**
- The "buy this Skylander with gems" button is hidden (Skylanders come from the portal now). It stays
  in the tutorial, which needs it once.
- Boss replays pay gems (**new: the original game paid nothing for any replay**): replaying a boss
  fight that you already beat pays **8 gems**. Boss fights are the end fights of each chapter, the
  toughest battles; the game's data marks them as the levels with a single big chest. Normal replays still pay 0, and first clears pay as before (30 gems a level, 50 for a
  boss, 600 for the final fight). 8 is about a quarter of an ability unlock (30-40 gems), so replaying
  bosses helps without flooding you with gems.

**Achievements**
- They used to go to Google Play Games, which can't be signed into. The game now keeps them itself
  and sends them to the Manager's Achievements tab.

**Cheats** (off unless you switch them on)
- These are the developers' own test cheats, left in the game: secret codes on the roster screen
  (tap your leader's portrait). With the switch off the game has no cheats at all.
- With the switch on, the Cheats tab has a button for each; it taps the code for you while the
  roster is open:
  - Unlock every Skylander (gems paid for Skylanders are given back)
  - Unlock every level
  - Coins and gems: multiplies both by 10, then adds 1,000 of each
  - Portal Master level +5 / -5
  - Skip battles on the map on/off (until you run it again or restart the game)
- **What a cheat gives you stays in your save**, also after you switch cheats off. There is no undo.
- **Achievements are paused while cheats are on** (new, not in the original game): nothing counts and
  there are no pop-ups. What cheats gave you never counts afterwards either: when you switch cheats
  off, the game checks its achievements once more and anything above your saved progress is set
  aside for good. So after "unlock every Skylander", achievements about owning Skylanders only count
  what you get beyond that. Achievements you already earned stay earned.

## What the revival fixes

**Getting it to run**
- Start-up crash fixed: the game quit after the logo because it only accepted an OpenGL ES 2
  context, and BlueStacks gives ES 3. One byte in the game's library now accepts 2 or newer.
- Offline login: the game no longer waits on "Connecting..." for Activision's servers (shut down).
  It logs in as an offline player, and every Activision, analytics and ad address is disabled.
- Saving: progress is saved in BlueStacks, on the device (no cloud).
- Sound fixed: the game played in silence, then (after a first fix) as a buzz. Its sound engine
  has fast paths written for ARM phones, in the mixer and in the resampler that converts each
  sound to the output rate. In the Android x86 build those paths handle only the last few samples
  of each block, so sounds came out as zero or as scattered clicks. The game now uses its plain
  loops for both.
- No "built for an older version of Android" warning: the game now declares Android 4.2 (API 17)
  as its target instead of 4.0. That is the lowest level that stops the warning, and it changes
  nothing else for the game.
- No intro video: the Android build has no video player, so the intro movie isn't shown and the
  game goes straight to the tutorial.

**Content**
- "Coming Soon!" fixed: Skylanders that were switched on from Activision's server are switched on
  locally.
- The 5 Swap Force Skylanders that never left "Coming Soon" are playable: Scratch, Fryno, Dune Bug,
  Wind-Up and Punk Shock.

**Figures and variants**

Battlegrounds reads two numbers from every figure, its toy ID and its variant, and decides from
them which character it is and which crown it gives. Your progress (level, abilities, upgrades)
belongs to the character, not the figure.

- **Series** only changes the crown. Each crown is kept on that Skylander once a figure of that
  kind has been on the portal:
  - green crown: 2011 figures (Series 1), and also Series 3 / Swap Force-era figures, which the game
    reads the same way;
  - orange crown: 2012 Giants-era figures (Series 2, and the Giants);
  - orange and yellow crowns: Giants-era LightCore figures (not the Giants).
- **Colour and chase variants** (Blue Bash, Chrome Spyro, Crystal Clear, Flocked, Glow-in-the-Dark,
  Gold, Metallic...) carry the same numbers as a regular figure of their series, so the game can't
  tell them apart: same character, same crown. They are kept in the Manager for collecting.
- **Some versions count as a separate character** with its own progress:
  - Legendary versions (Legendary Bash, Legendary Spyro...) count as the Legendary character;
  - Dark Spyro and Mega Ram Dark Spyro count as Dark Spyro;
  - Dark Stealth Elf and Ninja Stealth Elf count as Ninja Stealth Elf;
  - Royal Double Trouble counts as Royal Double Trouble.
  In the Manager these have their own card. Other Legendary and Dark figures (Legendary Zoo Lou,
  Dark Slobber Tooth, the Swap Force ones...) are the regular character to the game and sit in its
  drop-down.
- Using several versions of the same Skylander, on the virtual or a real portal, only adds: unlocks
  and crowns are never taken away or replaced by a lesser one.

## Files

- `Battlegrounds Manager.exe` / `.bat`: start the Manager.
- `BattlegroundsManager\`: the Manager (`portal_app.pyw`, window in `web\`), the virtual portal
  (`virtual_portal.py`), the real USB portal (`real_portal.py`), figure making (`skyfigure.py`),
  your settings, your figures and, after `build.py`, the game. `phone\` holds the Termux scripts
  (`manager.sh`, `stop_manager.sh`, `reminders.sh`).
- `build.py`, `patcher\`: builds the revived game from your XAPK. The game's bridge is in
  `patcher\bridge\` (`make_patches.py` rebuilds it for x86, `make_patches_arm.py` for phones;
  needs Zig and pyelftools).
- `packaging\`: builds `Battlegrounds Manager.exe` (PyInstaller).
- `docs\`: technical notes (`REPORT.md`) and screenshots.

## Disclaimer

This is a non-commercial fan project to keep a game playable after its servers shut down. It is not
affiliated with or endorsed by Activision or Vicarious Visions. Skylanders and Skylanders Battlegrounds
are trademarks of Activision Publishing, Inc. This project contains no game code, art, sound, video
or figure data: you need your own copy of the game, and your own figures or the blank ones the
Manager makes.
