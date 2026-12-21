# Your figure dumps vs. Battlegrounds' character pool

Source: the game's own data (`loosedata/SkylanderData.igz`, `SkylanderDataDefs.igz`, `ShapeShifterData.igz` in the OBB) and its toy-ID rules
(`GlobalHelper.getSkylanderId`: figure ID from block 1 bytes 0x10-0x11, variant from 0x1C-0x1D; a few variant bits turn into
separate entries such as Legendary Chill = 4106, Royal Double Trouble = 3018, Dark Spyro = 28, Ninja Stealth Elf = 3019).

## Summary

- The game knows **109 entries**: 77 characters (incl. its separate Legendary/special entries), 16 Swap Force swapper tops and 16 bottoms.
- **All 109 have at least one dump** in `dumps\`. Yes: Spyro's Adventure through Swap Force is the whole pool. The game has no Trap Team characters, traps or vehicles.
- **264 of 302 dumps** are recognised. Variants (Series 2/3, LightCore, chase, colour editions) load as their base character.
- **38 dumps are not used by the game**: magic items/adventure packs, sidekicks and unreleased/test toys (list below).

## Game entries and the dumps that load as them

| ID | Kind | Game name | Dumps |
|---|---|---|---|
| 0 | character | Whirlwind | Whirlwind, Crystal Clear Whirlwind, Whirlwind (Series 2), Polar Whirlwind, Stone Whirlwind, Horn Blast Whirlwind (Series 3) |
| 1 | character | Sonic Boom | Sonic Boom, Sonic Boom (Series 2), Glow-in-the-Dark Sonic Boom, Sparkle Sonic Boom |
| 2 | character | Warnado | Warnado, Glow-in-the-Dark Warnado, Warnado LightCore |
| 3 | character | Lightning Rod | Lightning Rod, Lightning Rod (Series 2), Metallic Purple Lightning Rod |
| 4 | character | Bash | Bash, Blue Bash, Bash (Series 2) |
| 5 | character | Terrafin | Terrafin, Terrafin (Series 2), Knockout Terrafin (Series 3) |
| 6 | character | Dino-Rang | Dino-Rang, Silver Dino-Rang |
| 7 | character | Prism Break | Prism Break, Prism Break (Series 2), Prism Break LightCore, Employee Edition LightCore Prism Break, White Flocked Prism Break, Hyper Beam Prism Break (Series 3) |
| 8 | character | Sunburn | Sunburn |
| 9 | character | Eruptor | Eruptor, Silver Eruptor, Eruptor (Series 2), Eruptor LightCore, White Flocked Eruptor, Lava Barf Eruptor (Series 3), Volcanic Eruptor |
| 10 | character | Ignitor | Ignitor, Ignitor (Series 2) |
| 11 | character | Flameslinger | Flameslinger, Gold Flameslinger, Flameslinger (Series 2), Golden Flameslinger |
| 12 | character | Zap | Zap, Glow-in-the-Dark Zap, Zap (Series 2) |
| 13 | character | Wham-Shell | Wham-Shell, Crystal Clear Wham-Shell, Wham-Shell LightCore |
| 14 | character | Gill Grunt | Gill Grunt, Green Gill Grunt, Gill Grunt (Series 2), Metallic Gill Grunt, Anchors Away Gill Grunt (Series 3) |
| 15 | character | Slam Bam | Slam Bam, Slam Bam (Series 2) |
| 16 | character | Spyro | Spyro, Chrome Spyro, Spyro (Series 2), Mega Ram Spyro (Series 3) |
| 17 | character | Voodood | Voodood |
| 18 | character | Double Trouble | Double Trouble, Double Trouble (Series 2), Double Trouble 1.5 |
| 19 | character | Trigger Happy | Trigger Happy, Trigger Happy (Series 2), Big Bang Trigger Happy (Series 3), Springtime Trigger Happy, Flocked Springtime Trigger Happy |
| 20 | character | Drobot | Drobot, Drobot (Series 2), Drobot LightCore |
| 21 | character | Drill Sergeant | Drill Sergeant, Gold Drill Sergeant, Red Drill Sergeant, Drill Sergeant (Series 2) |
| 22 | character | Boomer | Boomer, Silver Boomer |
| 23 | character | Wrecking Ball | Wrecking Ball, Glow-in-the-Dark Wrecking Ball, Wrecking Ball (Series 2), Metallic Purple Wrecking Ball |
| 24 | character | Camo | Camo, Red Camo, Thorn Horn Camo (Series 2) |
| 25 | character | Zook | Zook, Zook (Series 2), Stone Zook |
| 26 | character | Stealth Elf | Stealth Elf, Crystal Clear Stealth Elf, Stealth Elf (Series 2) |
| 27 | character | Stump Smash | Stump Smash, Flocked Stump Smash, Stump Smash (Series 2), White Flocked Stump Smash |
| 28 | character | Dark Spyro | Dark Spyro, Mega Ram Dark Spyro |
| 29 | character | Hex | Hex, Pearl Hex, Hex (Series 2), Hex LightCore |
| 30 | character | Chop Chop | Chop Chop, Gold Chop Chop, Chop Chop (Series 2), Metallic Blue Chop Chop, Twin Blade Chop Chop (Series 3), Green Chop Chop |
| 31 | character | Ghost Roaster | Ghost Roaster |
| 32 | character | Cynder | Cynder, Crystal Clear Cynder, Metallic Purple Cynder, Cynder (Series 2), Glow-in-the-Dark Cynder, Phantom Cynder (Series 3) |
| 100 | character | Jet-Vac | Jet-Vac, Jet-Vac LightCore, Turbo Jet-Vac (Series 2) |
| 101 | character | Swarm | Swarm |
| 102 | character | Crusher | Crusher, Granite Crusher |
| 103 | character | Flashwing | Flashwing, Jade Flashwing, Flashwing LightCore |
| 104 | character | Hot Head | Hot Head, Sparkle Hot Head |
| 105 | character | Hot Dog | Hot Dog, Molten Hot Dog, Bronze Hot Dog, Fire Bone Hot Dog (Series 2), Green Flame Frito-Lay Fire Bone Hot Dog, Purple Flame Frito-Lay Fire Bone Hot Dog, Red Flame Frito-Lay Fire Bone Hot Dog |
| 106 | character | Chill | Chill, Chill LightCore, Blizzard Chill (Series 2) |
| 107 | character | Thumpback | Thumpback |
| 108 | character | Pop Fizz | Pop Fizz, Pop Fizz LightCore, Punch Pop Fizz, Super Gulp Pop Fizz (Series 2) |
| 109 | character | Ninjini | Ninjini, Scarlet Ninjini |
| 110 | character | Bouncer | Bouncer |
| 111 | character | Sprocket | Sprocket, Pearl Sprocket, Heavy Duty Sprocket (Series 2), Heavy Metal Sprocket |
| 112 | character | Tree Rex | Tree Rex, Gnarly Tree Rex |
| 113 | character | Shroomboom | Shroomboom, Shroomboom LightCore, Metallic Green Shroomboom |
| 114 | character | Eye-Brawl | Eye Brawl, Metallic Purple Eye-Brawl, Pumpkin Eye-Brawl |
| 115 | character | Fright Rider | Fright Rider, Glow-in-the-Dark Fright Rider, Halloween Fright Rider |
| 404 | character | Legendary Bash | Legendary Bash |
| 416 | character | Legendary Spyro | Legendary Spyro |
| 419 | character | Legendary Trigger Happy | Legendary Trigger Happy |
| 430 | character | Legendary Chop Chop | Legendary Chop Chop |
| 1000 | swapper bottom | Jet | Boom Jet Bottom |
| 1001 | swapper bottom | Ranger | Free Ranger Bottom, Legendary Free Ranger Bottom |
| 1002 | swapper bottom | Rouser | Rubble Rouser Bottom |
| 1003 | swapper bottom | Stone | Doom Stone Bottom, Gold & Bronze Doom Stone Bottom |
| 1004 | swapper bottom | Zone | Blast Zone Bottom, Dark Blast Zone Bottom |
| 1005 | swapper bottom | Kraken | Fire Kraken Bottom, Jade Fire Kraken Bottom, Gold Fire Kraken Bottom |
| 1006 | swapper bottom | Bomb | Stink Bomb Bottom, Silver & Gold Stink Bomb Bottom |
| 1007 | swapper bottom | Drilla | Grilla Drilla Bottom |
| 1008 | swapper bottom | Loop | Hoot Loop Bottom, Enchanted Hoot Loop Bottom |
| 1009 | swapper bottom | Shadow | Trap Shadow Bottom, Bronze & Silver Trap Shadow Bottom |
| 1010 | swapper bottom | Charge | Magna Charge Bottom, Nitro Magna Charge Bottom |
| 1011 | swapper bottom | Rise | Spy Rise Bottom |
| 1012 | swapper bottom | Shift | Night Shift Bottom, Legendary Night Shift Bottom |
| 1013 | swapper bottom | Shake | Rattle Shake Bottom, Quick Draw Rattle Shake Bottom |
| 1014 | swapper bottom | Blade | Freeze Blade Bottom, Nitro Freeze Blade Bottom |
| 1015 | swapper bottom | Buckler | Wash Buckler Bottom, Dark Wash Buckler Bottom, Gold Wash Buckler Bottom |
| 2000 | swapper top | Boom | Boom Jet Top |
| 2001 | swapper top | Free | Free Ranger Top, Legendary Free Ranger Top |
| 2002 | swapper top | Rubble | Rubble Rouser Top |
| 2003 | swapper top | Doom | Doom Stone Top, Gold & Bronze Doom Stone Top |
| 2004 | swapper top | Blast | Blast Zone Top, Dark Blast Zone Top |
| 2005 | swapper top | Fire | Fire Kraken Top, Jade Fire Kraken Top, Gold Fire Kraken Top |
| 2006 | swapper top | Stink | Stink Bomb Top, Silver & Gold Stink Bomb Top |
| 2007 | swapper top | Grilla | Grilla Drilla Top |
| 2008 | swapper top | Hoot | Hoot Loop Top, Enchanted Hoot Loop Top |
| 2009 | swapper top | Trap | Trap Shadow Top, Bronze & Silver Trap Shadow Top |
| 2010 | swapper top | Magna | Magna Charge Top, Nitro Magna Charge Top |
| 2011 | swapper top | Spy | Spy Rise Top |
| 2012 | swapper top | Night | Night Shift Top, Legendary Night Shift Top |
| 2013 | swapper top | Rattle | Rattle Shake Top, Quick Draw Rattle Shake Top |
| 2014 | swapper top | Freeze | Freeze Blade Top, Nitro Freeze Blade Top |
| 2015 | swapper top | Wash | Wash Buckler Top, Dark Wash Buckler Top, Gold Wash Buckler Top |
| 3000 | character | Scratch | Scratch |
| 3001 | character | Pop Thorn | Pop Thorn |
| 3002 | character | Slobber Tooth | Slobber Tooth, Dark Slobber Tooth |
| 3003 | character | Scorp | Scorp, Green Scorp |
| 3004 | character | Fryno | Fryno |
| 3005 | character | Smolderdash | Smolderdash, Smolderdash LightCore, Employee Edition LightCore Smolderdash |
| 3006 | character | Bumble Blast | Bumble Blast, Bumble Blast LightCore, Jolly Bumble Blast |
| 3007 | character | Zoo Lou | Zoo Lou, Legendary Zoo Lou |
| 3008 | character | Dune Bug | Dune Bug, Metallic Red Dune Bug |
| 3009 | character | Star Strike | Star Strike, Star Strike LightCore, Enchanted LightCore Star Strike |
| 3010 | character | Countdown | Countdown, Countdown LightCore, Kickoff Countdown |
| 3011 | character | Wind-Up | Wind-Up, VVind-Up |
| 3012 | character | Roller Brawl | Roller Brawl |
| 3013 | character | Grim Creeper | Grim Creeper, Grim Creeper LightCore, Legendary LightCore Grim Creeper |
| 3014 | character | Rip Tide | Rip Tide, Green Rip Tide |
| 3015 | character | Punk Shock | Punk Shock |
| 3018 | character | Royal Double Trouble | Royal Double Trouble |
| 3019 | character | Ninja Stealth Elf | Ninja Stealth Elf (Series 3), Dark Stealth Elf |
| 4010 | character | Legendary Ignitor | Legendary Ignitor |
| 4015 | character | Legendary Slam Bam | Legendary Slam Bam |
| 4026 | character | Legendary Stealth Elf | Legendary Stealth Elf |
| 4100 | character | Legendary Jet-Vac | Legendary Jet-Vac |
| 4106 | character | Legendary Chill | Legendary LightCore Chill |
| 4110 | character | Legendary Bouncer | Legendary Bouncer |

## Dumps the game does not support

- **1. Spyro's Adventure / 2) Magic Items**: Darklight Crypt (ID 303, variant 0x0); Dragon's Peak (ID 300, variant 0x0); Empire of Ice (ID 301, variant 0x0); Pirate Seas (ID 302, variant 0x0); Volcanic Vault (ID 304, variant 0x0); Anvil Rain (ID 200, variant 0x0); Ghost Swords (ID 203, variant 0x0); Healing Elixir (ID 202, variant 0x0); Hidden Treasure (ID 201, variant 0x0); Sky-Iron Shield (ID 205, variant 0x0); Sparx Dragonfly (ID 207, variant 0x0); Time Twister (ID 204, variant 0x0); Winged Boots (ID 206, variant 0x0)
- **1. Spyro's Adventure / 3) Sidekicks**: Gill Runt (ID 514, variant 0x0); Terrabite (ID 505, variant 0x0); Trigger Snappy (ID 519, variant 0x0); Whisper Elf (ID 526, variant 0x0)
- **2. Giants / 5) Sidekicks**: Barkley (ID 540, variant 0x1000); Eye Small (ID 543, variant 0x1000); Mini Jini (ID 542, variant 0x1000); Thumpling (ID 541, variant 0x1000)
- **2. Giants / 6) Magic Items**: Dragonfire Cannon (ID 208, variant 0x1206); Golden Dragonfire Cannon (ID 208, variant 0x1602); Platinum Treasure Chest (ID 201, variant 0x2); Scorpion Striker Catapult (ID 209, variant 0x1206)
- **2. Giants / 9) Unreleased**: Debug Minion (ID 999, variant 0x1000)
- **3. Swap Force / 5) Magic Items**: Sheep Wreck Island (ID 3300, variant 0x2000); Tower of Time (ID 3301, variant 0x2000); UFO Hat (ID 3204, variant 0x2000); Arkeyan Crossbow (ID 3303, variant 0x2206); Battle Hammer (ID 3200, variant 0x2000); Fiery Forge (ID 3302, variant 0x2206); Groove Machine (ID 3203, variant 0x2000); Platinum Sheep (ID 3202, variant 0x2000); Sky Diamond (ID 3201, variant 0x2000)
- **3. Swap Force / 8) Unreleased**: Template Legacy (ID 3999, variant 0x0); Template Template Bottom (ID 1999, variant 0x0); Template Template Top (ID 2999, variant 0x0)
