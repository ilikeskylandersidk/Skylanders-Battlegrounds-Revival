# Portal bridge notes (libBattleGrounds.so x86, v1.3.3)

The full portal stack is in the Android build: `tfbPortalDriver_V2` (protocol),
`tfbRfidTag`, `tfbSpyroTag` (decrypt/parse), `TagUpdater` (read/write jobs).
Only the platform glue is stubbed (empty bodies):

| addr     | function                     | stub          | called by |
|----------|------------------------------|---------------|-----------|
| 0x6c4870 | portalInitialize()           | ret           | PortalController::set_Enabled(true) |
| 0x6c4880 | portalUpdate(float dt)       | ret           | PortalController::update (if enabled flag) |
| 0x6c4890 | portalShutdown()             | ret           | set_Enabled(false) |
| 0x6c48a0 | portalGetDriver()            | xor eax; ret  | many PortalController getters, PortalTag::getRfidTag |
| 0x6c48b0 | portalGetTagUpdater(int i)   | xor eax; ret  | every PortalTag method |
| 0x6c48c0 | portalConnect()              | ret           | set_Connect(true) |
| 0x6c48d0 | portalIsConnected()          | xor eax; ret  | get_Connected |
| 0x6c48e0 | portalDisconnect()           | ret           | set_Connect(false) |
| 0x6c48f0 | portalSetVerbose(bool)       | ret           | |

Each stub has 16 bytes of room (padded with nops); enough for a `jmp` into a new library.

## Driver (cdecl, `this` first)
- object size 0x3c8 (16 tfbRfidTag of 0x34 at +0x84; debug ptr at +0x3c4). C1 = 0x6b1b50.
- static memory first: `getMemorySizeRequired(n)` = n*1024 (0x6afea0); `setMemory(ptr, size)` (0x6afeb0).
- `connected(int state)` 0x6b01d0: 0 none, 1 connecting, 2 connected. State at +0x60.
- `update(float dt)` 0x6b1810: timers, state machine, updates the 16 tags.
- `reportOut(void* buf, unsigned len)` 0x6b0e00: returns length of a report to send (0 = nothing).
- `reportIn(const void* buf, unsigned len)` 0x6b0270: feed a 32-byte report from the portal.
- `getTag(unsigned i)` 0x6afde0 -> tfbRfidTag*.

## TagUpdater (derives tfbSpyroTag, size ~0x6f8; no exported ctor)
- build with tfbSpyroTag C1 0x6b9680, then `activate(tfbRfidTag*)` 0x6c3bc0, then `update()` 0x6c3e60 each frame.

## Glue to write (libportalbridge.so)
init: alloc memory + driver, 16 TagUpdaters bound to driver->getTag(i), start TCP to 127.0.0.1:7777
update(dt): if link up and state 0 -> connected(1); drain socket -> reportIn; driver.update(dt);
            while reportOut(buf,32) -> send 32 bytes; TagUpdater[i].update()
isConnected: driver state == 2.

## PC side
`virtual_portal.py`: TCP server, 32-byte frames both ways, R/A/S/Q/W/C/J/L/M, status every 50 ms
when active. Self-tested with a fake client.
