# Skylanders Battlegrounds revival

Skylanders Battlegrounds (2014, Android) running offline in BlueStacks 5 (instance Pie64), with a
virtual or real Portal of Power on the PC.

The revived game installs as its own app, `com.activision.skylanders.bgrnds.revive`, next to the
original one, which is left untouched. The original files (XAPK, IPA) are not changed.

## How to play

1. Double-click **Battlegrounds Manager** on the desktop.
2. It opens the Manager window, starts BlueStacks and then the game. The first time, it also
   installs the game and copies its 650 MB of data (ADB must be on in BlueStacks settings).
3. Play in BlueStacks. Keep the Manager window open: it is the portal. Closing it closes the portal.

The Manager window has three tabs:

- **Portal**: the Portal of Power. One card per character as the game counts them; its drop-down
  holds every dump the game reads as that character, from any series or game (Series 2/3, LightCore,
  colour/chase variants...). See "Figures and variants" below for what each kind does. Click a figure to put it on the portal,
  click it again to take it off. The game takes at most 2 Skylanders at once, plus the Treasure
  Chest. The **Swappers** tab holds the Swap Force tops and bottoms: pick a top and a bottom at the
  top of the tab, see the combined Skylander (Wash Jet, Doom Hoot...), and put both on together.
  A top and a bottom count as one Skylander, as in the game. The switch on the
  right picks **Auto** (a real USB portal when one is plugged in), **Real portal** or **Virtual**.
- **Achievements**: all 31 of the game's achievements, with what each needs, your progress and the
  date you earned it. A pop-up shows each one as you earn it (on by default; there is a switch).
- **Cheats**: off at first. See below.

## What the revival changes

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
  game goes straight to the tutorial. The movie is in `_analysis\cutscenes\mp4\` if you want to
  watch it.

**Content**
- "Coming Soon!" fixed: Skylanders that were switched on from Activision's server are switched on
  locally.
- The 5 Swap Force Skylanders that never left "Coming Soon" are playable: Scratch, Fryno, Dune Bug,
  Wind-Up and Punk Shock.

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

- Game build: `_analysis\patched\bg_v22.apk` (with the OBB from the XAPK).
- Manager: `_analysis\portal\portal_app.pyw` (window in `_analysis\portal\web\`), portal emulator
  `virtual_portal.py`, real portal `real_portal.py`.
- Figure dumps: `dumps\`. Figures the game writes to are saved as copies in
  `_analysis\figures\saved\`; the dumps themselves are never changed.
- The game's bridge: `_analysis\portal\bridge\` (`make_patches.py` builds it).
- Technical notes: `_analysis\REPORT.md`.
