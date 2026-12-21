# Skylanders Battlegrounds (Android 1.3.3, v17 patches): missing server content audit

Read-only audit, 2026-12-20. Nothing in `_analysis` was changed, and the emulator was not touched.
Sources: `obb_x\Game.iga` (Android), `ipa\...\data\archives\*.iga` (iOS 1.3.2), `obb_x\files\scripts\Scripts.vvl`
(I disassembled every method into `audit\scripts_dis.txt`, 3,582 methods), `patched\patches_v17.json`, `stub\*.log`.
**V** = verified in the files. **I** = inferred (from code paths, not tested in game).

## How the game gets server data
- Everything online goes through `Ignition.BedrockInterface` (scripts) and then `libbedrock.so`. The scripts make about 60 different
  BedrockInterface calls (list below). Activision's servers sent two kinds of data:
  1. **Swrve/Bedrock "remote variables"** (user resources). `brContentDeployment` downloads them and caches them on the device
     (`ActiveUserResourceFilename`/`...Hash` in libbedrock). Scripts read them with `getRemoteVariableAsInt(key, default)`. v9 makes the
     binding return the default, and with no cache every key now gets its default. **V**
  2. **Demonware LSG services**: content unlocks (web codes, portal figures, console sync), content-deployment manifests (DLC packs),
     cloud save, friends, make-good rewards. Plus Google Play IAP for gem packs.
- The stub server (`stub\bedrock_stub.py`) only answers `anonymousLogin.php`. Logged requests: 17x anonymousLogin, 4x `/emergencyMessage.js`
  (404), and port 3074 lobby packets that get no reply. **V**
- No file is missing from the archive. I checked 178 file references in `loosedata`/`project` and every string reference in 535
  level/UI/archetype files against the archive name list. The only unresolved reference is the debug `temp:/shaderPrecompileData.igx`. **V**

## Findings, ordered by gameplay impact

### 1. Unlocking Skylanders with real toys only works through the server (HIGH)
- `PortalComponent::skylanderToyAdded` calls `demonwareUnlock`, which runs `BedrockInterface.beginContentUnlock(PortalTag.WebCode)`.
  A figure placed on the (bridged) portal therefore asks Demonware to register the unlock. **V**
- The roster only shows a toy unlock as owned after `ActivateHelper::refreshExternalUnlocks`. It reads
  `BedrockInterface.listContentUnlocks()` (each entry has `ContentKey`/`SubType`, mapped through `GlobalHelper.getSkylanderId`) and sets
  `SkylanderProgression._externallyUnlocked`. That flag drives about 10 roster methods (`RosterSkylanderListItemInstance::updateListItem`,
  `RosterSkylanderListAssignButton::onClick`, `OverworldPortraitIconBehavior::checkForExternalUnlocks`, ...). **V**
- **Toy Link** (typing a web code from the figure's card): `RosterToyLinkManagerBehavior::progressBeginning` requires `getConnected()`.
  Then it calls `beginContentIdLookup` / `checkForContentId` / `beginContentUnlock`. With no server it fails with "Could not connect to the
  internet". **V** (code). That this is what the player sees: **I**.
- **Skylanders Connect** ("Import your entire toy collection from Skylanders SWAP Force!", `ui/Promotion`) needs the remote variable
  `SKYLANDERS_CONNECT_ENABLED` (default 0) and the Bedrock web dashboard (`showDashboard(13)`, `syncConsoleUnlockedContent.php`,
  `getContentUnlockIdsFromPlayerId.php`). It is hidden now. **V**
- Effect: owning a figure never unlocks it permanently. It can probably still be played while it sits on the portal
  (`SkylanderSquad::addSkylandersOnPortal`, **I**).
- Fill: in libbedrock (or the script bindings), stub `beginContentUnlock` / `checkTaskStatus` / `listContentUnlocks` with a local list
  of unlocked toy IDs, filled from the portal bridge, or
  have the bridge/server keep that list and serve it as an `igObjectList` of `brContentUnlockInfo`.

### 2. Five SWAP Force Skylanders are stuck at "Coming Soon!" (HIGH)
- `ProgressionState::updateSwrveSkylanderEconomy` sets `_available` from remote variable `"<Name>-Available"`, using the shipped value
  as the default. **V**
- I decoded `loosedata/SkylanderData.igz`: in the 77 `SkylanderDataDef` objects (88 bytes each) the flags are the byte at +0x1F, after
  the crown flags at +0x1C to +0x1E. 72 ship with `_available = 1`. **5 ship with 0: Scratch (3000), Fryno (3004), Dune Bug (3008),
  Wind-Up (3011), Punk Shock (3015).** Activision switched them on later through Swrve. **V** (data). That they show "Coming Soon!" in
  game is **I**: v8 showed every Skylander locked, and the v9 fix makes the game use these defaults.
- Fill: (a) make `getRemoteVariableAsInt` return 1 for keys ending in `-Available`; or (b) set that byte to 1 in `SkylanderData.igz`
  (needs repacking the IGA); or (c) seed Bedrock's cached user-resource file.

### 3. The gem economy has no outside source (HIGH for collection play)
- Gem packs are Google Play IAP (`project/InAppPurchaseProductIds.igz`: `sky3_gempack1..4`). `CurrencyGemsManagerBehavior::progressBeginning`
  needs `getConnected()`, then `IAPDisabled` / `IAPCheckAvailability` / `IAPGetPrice` / `IAPGetName`. The renamed, re-signed package
  cannot bill, so the gem store gives "In-app purchases are currently unavailable" or "Could not connect", and pack prices are blank
  (`CurrencyGemsListItem::.ctor` reads `IAPGetPrice`). **I** (code verified).
- Other gem sources are also server-only and now give nothing: Swrve gem grants (`SwrveGemGrantMessage`, keys `SorryGemGrant1..n`,
  default 0), Bedrock make-good rewards (`ActivateHelper::promptUserWithClaimMakeGood`, `getMakeGoodReward`), and gem/coin sales
  (`Gem-N-Sale`, `Gem-N-SaleQuantity`, `Coin-N-Sale...`). **V**
- Rough sizes: buying the 72 available Skylanders at shipped prices costs **16,300 gems** (63x200, 9x300, plus the 5 locked ones). The 47
  `OverworldDataDef` level rewards add up to about **1,980 gems** (the 6th word of each object is 30/50/600). That field is **I**, and
  chests and repeat clears are not counted.
- Fill: let the gem-pack purchase succeed locally (stub the IAP binding results), raise level gem rewards, or use item 4.

### 4. Developer cheat menu gated by a remote variable (opportunity)
- `RosterElementListCheatManager::doCheats` (called from `RosterElementListItemButton::onClick`) only runs when
  `getRemoteVariableAsInt("ShippedUpdateVersion", 0) > 2`. The code is tapping roster element filters in the order 0,7,1,6,2,5,3,4 and
  then one more: 0 = unlock all Skylanders (and refund gems), 1 = unlock all levels, 2 = coins/gems, 3/4 = Portal Master level up/down,
  5 = skip arena encounters. **V** (code). The order of the element buttons on screen is **I**.
- Fill: return 3 or more for `ShippedUpdateVersion`.

### 5. Content deployment / DLC packs: nothing lost (LOW)
- `ActivateHelper::forceContentUpdate` uses `getContentDeploymentEnabled` (forced off in v6), then `startBackgroundDownload` and
  `isNewBackgroundDownloadedContentAvailable`. `ContentDeploymentHelper::extractContentVersion` reads a version out of
  `getBedrockArchiveNames()`. **V**
- Every level, archetype and data file the game refers to is in the OBB (check above). The iOS 1.3.2 `game.iga` is not a superset either.
  So downloaded packs carried data/tuning updates and remote variables, not missing levels. **V/I**
- Data version: Android `DataVersion.igz` says 1.3.1 and iOS says 1.3.2, yet Android's TextData is newer (see item 9).

### 6. Sales, promotions, message timing: shipped defaults used (LOW)
- Remote keys now at their defaults: `<Name>-Sale`, `<Name>-SalePrice`, `<tag>-Sale/-SalePrice/-UnlockSale/-UnlockSalePrice`,
  `ConsumableSlot-N-Sale/-SalePrice`, `PlayerMessageMinTime/MaxTime` (`PlayerMessaging::timeCheckPassed`),
  `shouldShowPromotion` (1) and `promotionLimit` (10). The promotion also needs Skylanders Connect, so it never shows. **V**
- Effect: no sales or limited offers. The local "BOGO"/gem-sale nag messages use local text with `{COUNT}`-style values from sale data,
  which now never trigger or show defaults. **I**

### 7. Activate account, web pages and social features: dead or blank (LOW)
- `displayUserInterfaceWithoutSettings` (Activate dashboard), the Options "Transfer Save" / "Get Help" (`profileSupport.php`,
  `getSupportCode.php`), `loginTerms.php`, `toylinkIndex.php`, friend invites (`startGetIncomingFriendInvites`), `getUsername`, linked
  accounts, `brGetCrossPromotionUrl` (Cloud Patrol / Kingdoms buttons) and `analytics*` all go to the stub, which answers 404, or
  return nothing. **V** (calls and stub). What each screen shows: **I**.
- `getEmergencyMessage` gets 404s (logged), so no MOTD shows. Harmless. **V**
- Cloud save is replaced by the local save (v12 to v16). **V** (patch list).
- Achievements (`AchievementManagerComponent`; its text is all about Game Center) probably show "unavailable" on Android. **I**

### 8. Text: complete (VERY LOW)
- There is no key-to-string lookup table. Localisation works per field: each `X_en.igz` holds `igLocalizedInfo` overlays
  (`Scripts.Class::field` metafields) on top of the base file. So a missing entry would show the base file's value, never a raw key.
  **V**
- There are 128 `_en` files, with exactly the same 128 base names for de/fr/es/it, and the English and German key sets are identical
  in every pair. **V**
- `TextData`: all 54 localised fields used by scripts have English text. The 3 others (`UrlAndroid`, `UrlIOS`, `UrlKindle`) are plain
  URLs in `TextData.igz`. **V**
- Text that should have come from the server: the emergency message, Google Play gem-pack names and prices, and the values put into the
  local templates ("...sent you {GEMCOUNT} gems!", gem-sale `{BONUSCOUNT}/{COUNT}/{DIFFERENCE}`). The Activate dashboard and web pages
  have no local copy. **V**
- Content gaps that shipped this way (not caused by the server): all 10 Legendary Skylanders share one generic "gladiator arenas"
  bio. Juice placeholders such as "Dialog Text STring", "Regular text here", "Skylander Name Here" and the "Element of the Day is Fire...
  More Text Here" sample are overwritten at runtime. Element of the Day is calculated locally from the date
  (`Sky3Data::getElementOfTheDay`) and needs no server. The holiday level is also local. **V**

### 9. Android vs iOS archives (VERY LOW)
- Android `Game.iga` has 10,967 files and iOS `game.iga` 10,968, with the same names apart from one file. **iOS only:**
  `animations/Partial/ShapeShifters/Body/Body_Fireworks/Body_Fireworks_Body_Fireworks_Blast_End.igz`, which Android's
  `Shapeshifter_Body_Fireworks` archetype does not reference. Android has nothing that iOS lacks. iOS `stream/game.iga`,
  `lowend*`/`midend*` are subsets or quality variants. **V**
- Text and data differences: Android's `TextData_*` has 18 more strings in each language (download/connection/rate-the-game prompts:
  `ConnectionRequired*`, `RetryDownload*`, `ContentDownloading`, `RateTheGameText`, `Loading`, `ConnectingToActivate`, ...).
  `GameData_*` and `TextData.igz` hold store URLs (Play versus iTunes). iOS adds nothing. **V**
- Bink intro video: already known, skipped.

## BedrockInterface calls made by the scripts
getUserConnectionStatus (41), getRemoteVariableAsInt (14), getCloudStorageConnectionStatus (5), updateSharedContentUsage,
IAPLastPurchaseHandled, retryFailedContent, getMakeGoodReward, getContentGetFailedManifestName, getConnected, forceBedrockUpdate,
checkTaskStatus, IAPGetPrice, updateBedrockContentUnlockCache, reconnect, isNewBackgroundDownloadedContentAvailable, getUsername,
endTask, brGetCrossPromotionUrl, beginContentUnlock, IAPGetLastPurchaseStatus, transitionAnonymousCloudStorageToLoggedInUser,
startGetIncomingFriendInvites, startBackgroundDownload, listContentUnlocks, isValidatingIAPReceipts, hasAnyAccountsLinked, getUserId,
getUncachedUserConnectionStatus, getNumIncomingFriendInvites, getEmergencyMessage, getContentUnlockError, getContentIdLookupResult,
getContentDownloadPercentage, getContentDeploymentEnabled, getCloudStorageFileInfo, getBedrockArchiveNames,
displayUserInterfaceWithoutSettings, clearMakeGoodReward, checkSharedCredentials, checkForContentId,
brContentUnmarkActiveManifestForDeleteOnActivate, beginGetLinkedAccounts, beginContentIdLookup, analytics* (6),
IAPSetVirtualCurrencyAmountForCatalogEntry, IAPRequestPurchase, IAPGetName, IAPGetLastPurchaseId, IAPGetCurrencyCode, IAPDisabled,
IAPCheckAvailability.

## Every remote-variable key
`<SkylanderName>-Available`, `-Sale`, `-SalePrice`; `<consumableTag>-Sale`, `-SalePrice`, `-UnlockSale`, `-UnlockSalePrice`;
`ConsumableSlot-<n>-Sale`, `-SalePrice`; `Gem-<n>-Sale`, `-SaleQuantity`; `Coin-<n>-Sale`, `-SaleQuantity`; `SorryGemGrant<n>`;
`PlayerMessageMinTime`, `PlayerMessageMaxTime`; `shouldShowPromotion`; `promotionLimit`; `SKYLANDERS_CONNECT_ENABLED`;
`ShippedUpdateVersion`.

## Working files (scratchpad\audit)
`scripts_dis.txt` (full CIL disassembly), `android_names.txt` / `ios_names.txt` (archive lists), `en_strings.txt` (all English overlay
strings), `igz.py` (IGZ chunk/TSTR reader), `and\`, `ios\`, `and_de\` (extracted text/project files).
