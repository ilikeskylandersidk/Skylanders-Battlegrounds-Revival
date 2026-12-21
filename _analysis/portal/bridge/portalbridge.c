/* libportalbridge.so - fills in Battlegrounds' empty Android portal glue.
 *
 * The game keeps its whole portal stack (tfbPortalDriver_V2, tfbSpyroTag,
 * TagUpdater); only portalInitialize/Update/... were left empty on Android.
 * A small loader patched into libBattleGrounds.so sends every one of those
 * calls to pb_dispatch() here. We run the game's own driver and pass its
 * 32-byte HID reports over TCP to virtual_portal.py on the PC (port 7777,
 * reached through `adb reverse`, or the BlueStacks host address 10.0.2.2).
 *
 * libc/liblog are imported normally (stubs/ holds link-time stand-ins only).
 */
typedef unsigned int u32;
typedef unsigned char u8;
typedef unsigned int size_t;

#define PORT 7777
#define NSLOTS 16
#define NBUFFERS 64
#define TAG_UPDATER_SIZE 0x800

/* offsets inside libBattleGrounds.so v1.3.3 (x86) */
#define O_DRV_CTOR      0x6b1b50
#define O_DRV_MEMSIZE   0x6afea0
#define O_DRV_SETMEM    0x6afeb0
#define O_DRV_CONNECTED 0x6b01d0
#define O_DRV_UPDATE    0x6b1810
#define O_DRV_REPORTOUT 0x6b0e00
#define O_DRV_REPORTIN  0x6b0270
#define O_DRV_GETTAG    0x6afde0
#define O_DRV_CONNSTATE 0x6afe10
#define O_DRV_RESET     0x6b19e0
#define O_SPYRO_CTOR    0x6b9680
#define O_TU_ACTIVATE   0x6c3bc0
#define O_TU_UPDATE     0x6c3e60

typedef void *(*dlsym_t)(void *, const char *);

static u32 base;
static int streq(const char *a, const char *b) { while (*a && *a == *b) { a++; b++; } return *a == *b; }
static dlsym_t p_dlsym;
static int inited;
static volatile int sock = -1;
static void *drv;
static void *updaters[NSLOTS];
static u8 inbuf[256];
static int inlen;
static int verbose = 1;
static int link_state;
static u32 n_sent, n_recv, n_frames;
static volatile u32 calls[16];
static float t_status;

/* imported from Android's libc.so / liblog.so (linked normally) */
int socket(int, int, int);
int connect(int, const void *, u32);
int send(int, const void *, size_t, int);
int recv(int, void *, size_t, int);
int close(int);
int usleep(u32);
int *__errno(void);
void *calloc(size_t, size_t);
int pthread_create(void *, const void *, void *(*)(void *), void *);
int setsockopt(int, int, int, const void *, u32);
int __android_log_print(int, const char *, const char *, ...);
int open(const char *, int, ...);
int read(int, void *, size_t);
int write(int, const void *, size_t);
#define p_socket socket
#define p_connect connect
#define p_send send
#define p_recv recv
#define p_close close
#define p_usleep usleep
#define p_errno __errno
#define p_calloc calloc
#define p_pthread_create pthread_create
#define p_setsockopt setsockopt
#define p_log __android_log_print

#define LOG(...) p_log(4, "portalbridge", __VA_ARGS__)

/* ---- game functions (cdecl, `this` first) ---- */
#define GAME(o) ((void *)(base + (o)))
static void drv_ctor(void *d) { ((void (*)(void *))GAME(O_DRV_CTOR))(d); }
static u32 drv_memsize(u32 n) { return ((u32 (*)(u32))GAME(O_DRV_MEMSIZE))(n); }
static void drv_setmem(void *p, u32 n) { ((void (*)(void *, u32))GAME(O_DRV_SETMEM))(p, n); }
static void drv_connected(int s) { ((void (*)(void *, int))GAME(O_DRV_CONNECTED))(drv, s); }
static void drv_update(float dt) { ((void (*)(void *, float))GAME(O_DRV_UPDATE))(drv, dt); }
static u32 drv_reportout(void *b, u32 n) { return ((u32 (*)(void *, void *, u32))GAME(O_DRV_REPORTOUT))(drv, b, n); }
static void drv_reportin(const void *b, u32 n) { ((void (*)(void *, const void *, u32))GAME(O_DRV_REPORTIN))(drv, b, n); }
static void *drv_gettag(u32 i) { return ((void *(*)(void *, u32))GAME(O_DRV_GETTAG))(drv, i); }
static int drv_connstate(void) { return ((int (*)(void *))GAME(O_DRV_CONNSTATE))(drv); }
static void spyro_ctor(void *t) { ((void (*)(void *))GAME(O_SPYRO_CTOR))(t); }
static void tu_activate(void *t, void *rfid) { ((void (*)(void *, void *))GAME(O_TU_ACTIVATE))(t, rfid); }
static void tu_update(void *t) { ((void (*)(void *))GAME(O_TU_UPDATE))(t); }


static void hex(char *o, const u8 *b, int n)
{
    static const char h[] = "0123456789abcdef";
    for (int i = 0; i < n; i++) { o[2 * i] = h[b[i] >> 4]; o[2 * i + 1] = h[b[i] & 15]; }
    o[2 * n] = 0;
}

/* ---- local figure unlocks (stands in for Demonware content unlocks) ----
 * Before, placing a figure asked Activision's server to register it, and the
 * game only treated a Skylander as owned once BedrockManager's content-unlock
 * table (256 x {toy id, variant}) listed it. Now the bridge fills that table:
 * whenever the portal reads a figure's block 1 (toy id at 0, variant at 12),
 * the pair is recorded and kept in the app's files folder, and the game's
 * "content unlock sync complete" event is fired so the roster updates at once.
 * The scripts map each pair to a Skylander with GlobalHelper.getSkylanderId,
 * exactly as they did with the server's list (Legendary, Dark, LightCore...). */
#define UNLOCK_FILE "/data/data/com.activision.skylanders.bgrnds.revive/files/portal_unlocks.bin"
#define O_SENTINEL      0x12b7c00   /* value BedrockManager uses for empty table entries */
#define O_BEDROCK_EVENT 0x6ff260    /* Bedrock event handler(int event); 7 = content unlocks */
#define MAX_UNLOCKS 256
static u32 unlock_table[MAX_UNLOCKS * 2];
static unsigned short unlocks[MAX_UNLOCKS][2];
static int n_unlocks, unlocks_loaded, sync_pending, in_sync, sync_status_calls;
#define O_PROJECT_INITIALIZED 0x720030   /* Project::isInitialized() */
#define O_PROJECT_CALLBACKS   0x720180   /* Project::getCallbackManager() */

/* Skylanders the game has progression for (its 77 roster entries) */
static const unsigned short roster[] = {
    0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,
    100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,404,416,419,430,
    3000,3001,3002,3003,3004,3005,3006,3007,3008,3009,3010,3011,3012,3013,3014,3015,3018,3019,
    4010,4015,4026,4100,4106,4110};

/* same as the script's GlobalHelper.getSkylanderId */
static int skylander_id(u32 toy, u32 sub)
{
    if (sub & 0x1000) {
        if ((toy == 10 || toy == 15 || toy == 26 || toy == 100 || toy == 106 || toy == 110) && (sub & 3) == 3)
            return 4000 + toy;
        if (toy == 18 && (sub & 0xC00) == 0xC00) return 3018;
    }
    if (sub & 0x2000) {
        if (toy == 16 && (sub & 0xC02) == 0xC02) return 28;
        if (toy == 26 && ((sub & 0xC02) == 0xC02 || (sub & 0x801) == 0x801)) return 3019;
    }
    return toy;
}

static int in_roster(int id)
{
    for (u32 i = 0; i < sizeof roster / sizeof roster[0]; i++) if (roster[i] == id) return 1;
    return 0;
}

static void load_unlocks(void)
{
    if (unlocks_loaded) return;
    unlocks_loaded = 1;
    int fd = open(UNLOCK_FILE, 0 /*O_RDONLY*/);
    if (fd < 0) { LOG("no saved figure unlocks yet"); return; }
    int n = read(fd, unlocks, sizeof unlocks);
    close(fd);
    n_unlocks = n > 0 ? n / 4 : 0;
    LOG("loaded %d figure unlocks", n_unlocks);
}

static void save_unlocks(void)
{
    int fd = open(UNLOCK_FILE, 0x241 /*O_WRONLY|O_CREAT|O_TRUNC*/, 0600);
    if (fd < 0) { LOG("could not save figure unlocks (errno %d)", *p_errno()); return; }
    write(fd, unlocks, n_unlocks * 4);
    close(fd);
}

static void record_figure(const u8 *block1)
{
    u32 toy = block1[0] | block1[1] << 8, sub = block1[12] | block1[13] << 8;
    int id = skylander_id(toy, sub);
    load_unlocks();
    for (int i = 0; i < n_unlocks; i++)
        if (unlocks[i][0] == toy && unlocks[i][1] == sub) return;
    if (!in_roster(id)) { LOG("figure toy %u variant %x (id %d) is not an unlockable Skylander", toy, sub, id); return; }
    if (n_unlocks >= MAX_UNLOCKS) return;
    unlocks[n_unlocks][0] = toy;
    unlocks[n_unlocks][1] = sub;
    n_unlocks++;
    save_unlocks();
    sync_pending = 1;
    LOG("figure unlocked: toy %u variant %x -> Skylander %d (%d unlocks)", toy, sub, id, n_unlocks);
}

/* BedrockManager::listContentUnlocks(this) -> our table */
static u32 *list_unlocks(void)
{
    u32 empty = *(u32 *)GAME(O_SENTINEL);
    load_unlocks();
    int k = 0;
    /* The empty marker is 0, and BedrockInterface::listContentUnlocks drops any
     * entry whose toy or variant equals it (as 32-bit values) but hands the
     * scripts only the low 16 bits. Bit 16 keeps toy 0 (Whirlwind) and variant 0
     * (every plain figure) from looking empty without changing what they read. */
    for (int i = 0; i < n_unlocks; i++) {
        unlock_table[2 * k] = unlocks[i][0] | 0x10000;
        unlock_table[2 * k + 1] = unlocks[i][1] | 0x10000;
        if (unlock_table[2 * k] == empty || unlock_table[2 * k + 1] == empty) continue;
        k++;
    }
    for (int i = k; i < MAX_UNLOCKS; i++) unlock_table[2 * i] = unlock_table[2 * i + 1] = empty;
    if (verbose) LOG("game read the unlock list: %d figures (empty marker %x)", k, empty);
    return unlock_table;
}

/* the scripts only refresh owned Skylanders at once when the account is
 * online (status 3 or 4); during our own sync event they see 4, otherwise 5 */
static void fire_unlock_sync(void)
{
    sync_pending = 0;
    int ready = ((u8 (*)(void))GAME(O_PROJECT_INITIALIZED))();
    u8 *cbm = ready ? ((u8 *(*)(void))GAME(O_PROJECT_CALLBACKS))() : 0;
    sync_status_calls = 0;
    in_sync = 1;
    ((void (*)(int))GAME(O_BEDROCK_EVENT))(7);
    in_sync = 0;
    LOG("sent unlock sync to the game (project %d, callbacks %p/%p, status asked %d times)",
        ready, cbm, cbm ? *(void **)(cbm + 0x14) : 0, sync_status_calls);
}

/* BedrockInterface::getRemoteVariableAsInt(this, name, default). The server
 * that set these is gone; "<Skylander>-Available" was its switch for the five
 * SWAP Force Skylanders that shipped as Coming Soon, so it reads as 1. */
static int ends_with(const char *s, const char *t)
{
    const char *a = s, *b = t;
    while (*a) a++;
    while (*b) b++;
    while (b > t) { if (a == s || *--a != *--b) return 0; }
    return 1;
}

/* ---- achievements (stand in for Google Play Games) ----
 * The scripts track achievements themselves (AchievementManagerComponent) but
 * keep their progress only in Game Center / Google Play, which can no longer
 * sign in, so nothing was ever shown or kept. Now:
 *  - getAchievementIdentifierFromName returns the achievement's own name
 *    (patched in libBattleGrounds.so), so ids are readable;
 *  - GameCenter::findAchievementInternal (index 14) returns the bridge's own
 *    GameCenterAchievement objects, made with the engine's allocator and filled
 *    from the app's files folder;
 *  - GameCenter::submitAchievement (index 15) records progress there and tells
 *    the PC app (frame 'Z' 'A' percent done name);
 *  - once the scripts' Game Center callback exists, "achievements loaded" is
 *    fired so they read the saved progress back (getDataFromGameCenter). */
#define ACH_FILE "/data/data/com.activision.skylanders.bgrnds.revive/files/achievements.bin"
#define O_GC_INSTANCE     0x7301c0   /* igTSingleton<GameCenter>::getInstance(); callback at +8 */
#define O_GC_LOADED_OK    0x860380   /* GameCenter::onLoadAchievementsSuccess() */
#define O_ACH_INSTANTIATE 0x79b600   /* GameCenterAchievement::instantiateFromPool(pool) */
#define O_GET_POOL        0x9c71a0   /* Core::igGetMemoryPool(int) */
#define O_POOL_ID_PTR     0x134224c  /* GOT entry: int* (pool the JNI loader uses) */
#define O_STRREF_ASSIGN   0x996560   /* Core::igStringRef::operator=(const char*) */
#define MAX_ACH 64
/* off: progress (percent) that cheats gave and that never counts. Cheats can raise what the
 * game computes from the save (Skylanders owned, elements, Giants, level, slots, upgrades). When
 * the switch goes off, the game is told to load and check its achievements again; whatever it
 * then reports above the saved value came from the cheat period and becomes the offset. */
static struct ach { char name[32]; u8 pct, done, sent, off; u8 *obj; } ach[MAX_ACH];
static int n_ach, ach_loaded_file, ach_fired, ach_dirty;
static int cheats_on, cheats_loaded, recal_pending, calibrating;
#define CHEATS_FILE "/data/data/com.activision.skylanders.bgrnds.revive/files/cheats.bin"

static void cheats_load(void)
{
    if (cheats_loaded) return;
    cheats_loaded = 1;
    int fd = open(CHEATS_FILE, 0);
    if (fd < 0) return;
    u8 b[2] = {0, 0};
    if (read(fd, b, 2) >= 1) { cheats_on = b[0] != 0; recal_pending = b[1] != 0; }
    close(fd);
    LOG("cheats were %s when the game last ran", cheats_on ? "on" : "off");
}

static void cheats_save(void)
{
    int fd = open(CHEATS_FILE, 0x241, 0600);
    if (fd < 0) return;
    u8 b[2] = {(u8)cheats_on, (u8)recal_pending};
    write(fd, b, 2);
    close(fd);
}

static void ach_load(void)
{
    if (ach_loaded_file) return;
    ach_loaded_file = 1;
    int fd = open(ACH_FILE, 0);
    if (fd < 0) { LOG("no saved achievements yet"); return; }
    struct { char name[32]; u8 pct, done, pad[2]; } r;
    while (n_ach < MAX_ACH && read(fd, &r, sizeof r) == (int)sizeof r) {
        for (int i = 0; i < 32; i++) ach[n_ach].name[i] = r.name[i];
        ach[n_ach].name[31] = 0;
        ach[n_ach].pct = r.pct; ach[n_ach].done = r.done; ach[n_ach].off = r.pad[0];
        n_ach++;
    }
    close(fd);
    LOG("loaded %d achievements", n_ach);
}

static void ach_save(void)
{
    int fd = open(ACH_FILE, 0x241, 0600);
    if (fd < 0) { LOG("could not save achievements (errno %d)", *p_errno()); return; }
    for (int i = 0; i < n_ach; i++) {
        struct { char name[32]; u8 pct, done, pad[2]; } r = {{0}, ach[i].pct, ach[i].done, {ach[i].off, 0}};
        for (int k = 0; k < 31 && ach[i].name[k]; k++) r.name[k] = ach[i].name[k];
        write(fd, &r, sizeof r);
    }
    close(fd);
}

static struct ach *ach_get(const char *id)
{
    ach_load();
    for (int i = 0; i < n_ach; i++) if (streq(ach[i].name, id)) return &ach[i];
    if (n_ach >= MAX_ACH) return 0;
    struct ach *a = &ach[n_ach++];
    int k = 0;
    for (; k < 31 && id[k]; k++) a->name[k] = id[k];
    a->name[k] = 0;
    return a;
}

static void ach_sync_obj(struct ach *a)
{
    if (!a->obj) return;
    *(u32 *)(a->obj + 0x10) = 100;
    *(float *)(a->obj + 0x14) = a->pct / 100.0f;
    a->obj[0x18] = a->done;
}

/* GameCenter::findAchievementInternal(this, id) */
static u8 *ach_find(const char *id)
{
    if (!id) return 0;
    struct ach *a = ach_get(id);
    if (!a) return 0;
    if (!a->obj) {
        int pool_id = **(int **)GAME(O_POOL_ID_PTR);
        void *pool = ((void *(*)(int))GAME(O_GET_POOL))(pool_id);
        a->obj = ((u8 *(*)(void *))GAME(O_ACH_INSTANTIATE))(pool);
        if (!a->obj) return 0;
        ((void (*)(void *, const char *))GAME(O_STRREF_ASSIGN))(a->obj + 0xc, a->name);
        ach_sync_obj(a);
    }
    return a->obj;
}

/* GameCenter::submitAchievement(id, percent 0..100, completed) */
static void ach_submit(const char *id, float pct, int done)
{
    if (!id) return;
    struct ach *a = ach_get(id);
    if (!a) return;
    int p = pct < 0 ? 0 : pct > 100 ? 100 : (int)(pct + 0.5f);
    if (done) p = 100;
    cheats_load();
    if (cheats_on) {                       /* paused: nothing counts while cheats are on */
        if (verbose) LOG("achievement %s not counted: cheats are on", a->name);
        return;
    }
    if (calibrating) {                     /* the check right after cheats went off */
        if (!a->done && p > a->pct + a->off) {
            a->off = (u8)(p - a->pct);
            ach_save();
            LOG("achievement %s: %d%% came from cheats and won't count", a->name, a->off);
        }
        return;
    }
    p -= a->off;
    if (p < 0) p = 0;
    if (a->off) done = p >= 100;
    if (p <= a->pct && (done != 0) <= a->done) return;
    if (p > a->pct) a->pct = (u8)p;
    if (done) a->done = 1;
    a->sent = 0;
    ach_sync_obj(a);
    ach_save();
    ach_dirty = 1;
    LOG("achievement %s: %d%%%s", a->name, a->pct, a->done ? " (earned)" : "");
}

static u32 n_ticks;
static void ach_update(void)
{
    if (!ach_fired && ++n_ticks >= 45) {
        u8 *gc = ((u8 *(*)(void))GAME(O_GC_INSTANCE))();
        if (verbose && n_ticks % 300 == 45) LOG("waiting for the game's achievement manager (tick %u, game center %p, callback %p)", n_ticks, gc, gc ? *(void **)(gc + 8) : 0);
        if (gc && *(void **)(gc + 8)) {
            ach_fired = 1;
            ach_load();
            cheats_load();
            calibrating = recal_pending && !cheats_on;
            ((void (*)(void))GAME(O_GC_LOADED_OK))();
            if (calibrating) {
                calibrating = 0;
                recal_pending = 0;
                cheats_save();
                LOG("checked achievements after cheats went off");
            }
            LOG("gave the game its saved achievements (%d)", n_ach);
        }
    }
}

/* ---- cheats switch (from the PC app: 'Z' 'C' on) ----
 * The game's own developer cheats are tap codes on the roster's element
 * buttons (RosterElementListCheatManager), active only when the server value
 * ShippedUpdateVersion is above 2. They answer only while the switch is on. */

/* ---- script changes applied in memory (il_patches.h) ---- */
#include "il_patches.h"
static char maps[262144];

static u32 hexval(const char **pp)
{
    const char *p = *pp; u32 v = 0;
    for (;;) {
        char c = *p;
        if (c >= '0' && c <= '9') v = v * 16 + (c - '0');
        else if (c >= 'a' && c <= 'f') v = v * 16 + (c - 'a' + 10);
        else break;
        p++;
    }
    *pp = p;
    return v;
}

static int il_apply(void)
{
    int fd = open("/proc/self/maps", 0);
    if (fd < 0) { LOG("cannot read memory map"); return 0; }
    int n = 0, r;
    while (n < (int)sizeof maps - 1 && (r = read(fd, maps + n, sizeof maps - 1 - n)) > 0) n += r;
    close(fd);
    maps[n] = 0;
    int left = 0;
    for (u32 k = 0; k < sizeof il_patches / sizeof il_patches[0]; k++) if (!il_patches[k].done) left++;
    const char *p = maps;
    u32 scanned = 0;
    while (*p && left) {
        const char *line = p;
        while (*p && *p != '\n') p++;
        const char *eol = p;
        if (*p) p++;
        const char *q = line;
        u32 lo = hexval(&q); if (*q != '-') continue; q++;
        u32 hi = hexval(&q); if (*q != ' ') continue; q++;
        if (q[0] != 'r' || q[1] != 'w') continue;
        /* anonymous memory only: no path, [heap] or [anon:...] */
        const char *path = eol;
        while (path > q && path[-1] != ' ') path--;
        int anon = path == eol || path[0] == '[';
        if (!anon || (path[0] == '[' && path[1] == 's')) continue;   /* skip [stack] */
        scanned += hi - lo;
        for (u32 k = 0; k < sizeof il_patches / sizeof il_patches[0]; k++) {
            struct il_patch *ip = &il_patches[k];
            const u8 *o = ip->old;
            u8 *m = (u8 *)lo, *end = (u8 *)hi - ip->len;
            for (; m <= end; m++) {
                if (m[0] != o[0] || m[1] != o[1] || m[2] != o[2] || m[3] != o[3]) continue;
                u32 j = 4;
                while (j < ip->len && m[j] == o[j]) j++;
                if (j < ip->len) continue;
                for (u32 t = 0; t < ip->nlen; t++) m[ip->off + t] = ip->new_[t];
                if (!ip->done) left--;
                ip->done++;
                LOG("script change '%s' applied at %p", ip->what, m);
            }
        }
    }
    LOG("script changes: scanned %u KB, %d of %d not found", scanned >> 10, left,
        (int)(sizeof il_patches / sizeof il_patches[0]));
    return left == 0;
}

/* jobs that must not wait for the portal (it is off in the tutorial): run from
 * any glue call the scripts make every frame (portalIsConnected, portalUpdate) */

#ifdef SOUND_DIAG
/* ---- TEST ONLY: what the game's FMOD mixer is doing ---- */
#define O_AUDIO_CTX   0x1386790   /* igTSingleton<Audio::igAudioContext>::_instance */
typedef int (*f_pi)(void *, int *);
typedef int (*f_pp)(void *, void **);
typedef int (*f_pf)(void *, float *);
typedef int (*f_pb)(void *, int *);
typedef int (*f_pig)(void *, int, void **);
typedef int (*f_pn)(void *, char *, int);
static void diag_group(void *g, int depth)
{
    char name[64] = "?"; float vol = -1; int mute = -1, paused = -1, nch = -1, ng = 0;
    ((f_pn)GAME(0xda02c0))(g, name, 63);
    ((f_pf)GAME(0xd9f990))(g, &vol);
    mute = 0; ((f_pb)GAME(0xd9fc50))(g, &mute);
    paused = 0; ((f_pb)GAME(0xd9fb90))(g, &paused);
    ((f_pi)GAME(0xda0360))(g, &nch);
    ((f_pi)GAME(0xd9fd30))(g, &ng);
    static float w[512];
    for (int k = 0; k < 512; k++) w[k] = 0;
    if (nch > 0 || ng > 0) ((int (*)(void *, float *, int, int))GAME(0xda06c0))(g, w, 512, 0);
    float pk = 0; for (int k = 0; k < 512; k++) { float v = w[k] < 0 ? -w[k] : w[k]; if (v > pk) pk = v; }
    if (nch > 0 || depth == 0) LOG("diag %*sgroup '%s' vol %d/1000 mute %d paused %d channels %d subgroups %d peak %d/10000",
        depth * 2, "", name, (int)(vol * 1000), mute & 0xff, paused & 0xff, nch, ng, (int)(pk * 10000));
    if (depth < 3)
        for (int i = 0; i < ng && i < 24; i++) {
            void *c = 0;
            if (((f_pig)GAME(0xd9fe50))(g, i, &c) == 0 && c) diag_group(c, depth + 1);
        }
}
static int dsp_lines;
static void diag_dsp(void *d, int depth, float mix)
{
    if (!d || depth > 7 || ++dsp_lines > 40) return;
    char name[40] = "?"; u32 ver = 0; int ch = 0, cw = 0, chh = 0, ty = -1, act = 0, byp = 0, ni = 0;
    ((int (*)(void *, char *, u32 *, int *, int *, int *))GAME(0xd9e040))(d, name, &ver, &ch, &cw, &chh);
    ((f_pi)GAME(0xd9e0a0))(d, &ty);
    ((f_pb)GAME(0xd9dc50))(d, &act); ((f_pb)GAME(0xd9dcf0))(d, &byp);
    ((f_pi)GAME(0xd9daf0))(d, &ni);
    LOG("diag %*sdsp '%s' type %d active %d bypass %d inputs %d (mix in %d/1000)", depth * 2, "", name, ty, act & 0xff, byp & 0xff, ni, (int)(mix * 1000));
    for (int i = 0; i < ni && i < 8; i++) {
        void *in = 0, *conn = 0; float m = -1;
        if (((int (*)(void *, int, void **, void **))GAME(0xd9db70))(d, i, &in, &conn) == 0) {
            if (conn) ((f_pf)GAME(0xd9e310))(conn, &m);
            diag_dsp(in, depth + 1, m);
        }
    }
}
static void *probe_dsp[6];
static volatile float probe_pk[6];
static int cap_fd = -1, capk_fd[5] = {-1, -1, -1, -1, -1}; static u32 cap_bytes, capk_bytes[5];
static volatile u32 probe_calls[6], probe_inch[6], probe_outch[6];
static int probe_read(void **state, float *in, float *out, u32 len, int inch, int outch)
{
    int k = 0;
    while (k < 6 && probe_dsp[k] != state[0]) k++;
    float pk = 0;
    for (u32 i = 0; i < len * (u32)inch; i++) { float v = in[i] < 0 ? -in[i] : in[i]; if (v > pk) pk = v; }
    for (u32 i = 0; i < len * (u32)outch; i++) out[i] = (inch == outch) ? in[i] : in[(i / outch) * inch + (i % outch) % inch];
    if (k < 5 && k != 3 && capk_fd[k] >= 0 && capk_bytes[k] < 24000u * 8u * 40u) { write(capk_fd[k], out, len * outch * 4); capk_bytes[k] += len * outch * 4; }
    if (k == 3 && cap_fd >= 0 && cap_bytes < 24000u * 8u * 40u) { write(cap_fd, out, len * outch * 4); cap_bytes += len * outch * 4; }
    if (k < 6) { if (pk > probe_pk[k]) probe_pk[k] = pk; probe_calls[k]++; probe_inch[k] = inch; probe_outch[k] = outch; }
    return 0;
}
static struct { char name[32]; u32 version; int channels; void *create, *release, *reset, *read, *setpos; int nparams; void *pd, *sp, *gp, *cfg; int cw, chh; void *ud; u32 pad[8]; } probe_desc;
static void *probe_make(void *sys, int k)
{
    const char *nm = "bridge probe";
    for (int i = 0; nm[i]; i++) probe_desc.name[i] = nm[i];
    probe_desc.read = (void *)probe_read;
    void *d = 0;
    int r = ((int (*)(void *, void *, void **))GAME(0xd9b540))(sys, &probe_desc, &d);
    if (r) LOG("diag: probe create failed %d", r);
    probe_dsp[k] = d;
    return d;
}
static void sound_diag(void)
{
    static u32 n;
    ++n; if (n != 2 && n % 5 != 3) return;
    u8 *ctx = *(u8 **)GAME(O_AUDIO_CTX);
    if (!ctx) { LOG("diag: no audio context"); return; }
    void *sys = *(void **)(ctx + 0x28);
    int playing = -1, out = -1, rate = -1, fmt = -1, nout = -1, nin = -1, res = -1, bits = -1;
    float cpu[5] = {0};
    int r1 = ((f_pi)GAME(0xd9b040))(sys, &playing);
    ((f_pi)GAME(0xd999a0))(sys, &out);
    ((int (*)(void *, int *, int *, int *, int *, int *, int *))GAME(0xd99ec0))(sys, &rate, &fmt, &nout, &nin, &res, &bits);
    ((int (*)(void *, float *, float *, float *, float *, float *))GAME(0xd9b120))(sys, cpu, cpu + 1, cpu + 2, cpu + 3, cpu + 4);
    LOG("diag: res %d bits %d ctx %p system %p playing %d (r %d) output %d rate %d fmt %d outch %d cpu dsp %d stream %d total %d (x100)",
        res, bits, ctx, sys, playing, r1, out, rate, fmt, nout, (int)(cpu[0] * 100), (int)(cpu[1] * 100), (int)(cpu[4] * 100));
    void *master = 0;
    if (n == 1013) { void *head = 0; dsp_lines = 0; ((f_pp)GAME(0xd9bba0))(sys, &head); diag_dsp(head, 0, 1); }
    if (n == 2) {
        static u8 ain[72 * 200]; static short aout[2][200 * 64 * 2];
        int fd = open("/sdcard/Android/data/com.activision.skylanders.bgrnds.revive/files/adpcm_in.bin", 0);
        if (fd >= 0) {
            int got = read(fd, ain, sizeof ain); close(fd);
            for (int v = 0; v < 2; v++)
                for (int b = 0; b < 200; b++)
                    ((int (*)(u8 *, short *, u32, u32, u32))GAME(0xde4650))(ain + 72 * b, aout[v] + b * 128, 1, v ? 36 : 72, 64);
            int o = open("/sdcard/Android/data/com.activision.skylanders.bgrnds.revive/files/adpcm_out.bin", 0x241, 0644);
            write(o, aout, sizeof aout); close(o);
            LOG("diag: adpcm test read %d, first %d %d %d %d", got, aout[0][0], aout[0][1], aout[0][2], aout[0][3]);
        }
        void *conn;
        cap_fd = open("/sdcard/Android/data/com.activision.skylanders.bgrnds.revive/files/cap_out.raw", 0x241, 0644);
        int r3 = ((int (*)(void *, void *, void **))GAME(0xd9bc10))(sys, probe_make(sys, 3), &conn);
        LOG("diag: capture probe added %d fd %d", r3, cap_fd);
        void *master = 0; ((f_pp)GAME(0xd9b900))(sys, &master);
        int ng = 0; ((f_pi)GAME(0xd9fd30))(master, &ng);
        static const char *fn[3] = {"/sdcard/Android/data/com.activision.skylanders.bgrnds.revive/files/cap_sfx.raw",
                                    "/sdcard/Android/data/com.activision.skylanders.bgrnds.revive/files/cap_music.raw",
                                    "/sdcard/Android/data/com.activision.skylanders.bgrnds.revive/files/cap_amb.raw"};
        for (int i = 0; i < ng; i++) {
            void *g = 0; char nm[40] = ""; ((f_pig)GAME(0xd9fe50))(master, i, &g);
            if (!g) continue;
            ((f_pn)GAME(0xda02c0))(g, nm, 39);
            int k = nm[7] == 'S' ? 0 : nm[7] == 'M' ? 1 : nm[7] == 'A' ? 2 : -1;
            if (k < 0) continue;
            capk_fd[k] = open(fn[k], 0x241, 0644);
            int r = ((int (*)(void *, void *, void **))GAME(0xda01b0))(g, probe_make(sys, k), &conn);
            LOG("diag: group probe %s -> %d fd %d", nm, r, capk_fd[k]);
        }
        void *c127 = 0; ((f_pig)GAME(0xd9b890))(sys, 127, &c127);
        if (c127) {
            capk_fd[4] = open("/sdcard/Android/data/com.activision.skylanders.bgrnds.revive/files/cap_ch127.raw", 0x241, 0644);
            int r = ((int (*)(void *, void *, void **))GAME(0xda78e0))(c127, probe_make(sys, 4), &conn);
            LOG("diag: channel 127 probe -> %d", r);
        }
    }
    if (n == 1018) {
        void *master = 0, *amb = 0, *c127 = 0, *conn;
        ((f_pp)GAME(0xd9b900))(sys, &master);
        int ng = 0; ((f_pi)GAME(0xd9fd30))(master, &ng);
        for (int i = 0; i < ng; i++) { void *g = 0; char nm[40] = ""; ((f_pig)GAME(0xd9fe50))(master, i, &g); if (g) { ((f_pn)GAME(0xda02c0))(g, nm, 39); if (nm[7] == 'A') amb = g; } }
        ((f_pig)GAME(0xd9b890))(sys, 127, &c127);
        int r0 = c127 ? ((int (*)(void *, void *, void **))GAME(0xda78e0))(c127, probe_make(sys, 0), &conn) : -1;
        int r1 = amb ? ((int (*)(void *, void *, void **))GAME(0xda01b0))(amb, probe_make(sys, 1), &conn) : -1;
        int r2 = ((int (*)(void *, void *, void **))GAME(0xda01b0))(master, probe_make(sys, 2), &conn);
        int r3 = ((int (*)(void *, void *, void **))GAME(0xd9bc10))(sys, probe_make(sys, 3), &conn);
        LOG("diag: probes added: channel127 %d, ambient group %p %d, master %d, system %d", r0, amb, r1, r2, r3);
    }
    if (n > 18) {
        LOG("diag: probe peaks (x10000) channel %d [%u calls %u->%u] ambient %d [%u] master %d [%u] system %d [%u %u->%u]",
            (int)(probe_pk[0] * 10000), probe_calls[0], probe_inch[0], probe_outch[0], (int)(probe_pk[1] * 10000), probe_calls[1],
            (int)(probe_pk[2] * 10000), probe_calls[2], (int)(probe_pk[3] * 10000), probe_calls[3], probe_inch[3], probe_outch[3]);
        for (int k = 0; k < 4; k++) probe_pk[k] = 0;
    }
    if (n == 1000) {
        void *head = 0, *in = 0, *conn = 0; char nm[40] = "?"; u32 ver; int ch = -1, cw, chh;
        ((f_pp)GAME(0xd9bba0))(sys, &head);
        ((int (*)(void *, int, void **, void **))GAME(0xd9db70))(head, 0, &in, &conn);
        ((int (*)(void *, char *, u32 *, int *, int *, int *))GAME(0xd9e040))(in, nm, &ver, &ch, &cw, &chh);
        int r = ((int (*)(void *, int))GAME(0xd9dcb0))(in, 1);
        LOG("diag: BYPASSED dsp '%s' (channels %d) r %d", nm, ch, r);
    }
    static float wave[512];
    for (int c = 0; c < 2; c++) {
        for (int i = 0; i < 512; i++) wave[i] = 0;
        int r = ((int (*)(void *, float *, int, int))GAME(0xd9b3c0))(sys, wave, 512, c);
        float pk = 0; for (int i = 0; i < 512; i++) { float v = wave[i] < 0 ? -wave[i] : wave[i]; if (v > pk) pk = v; }
        LOG("diag: output mix channel %d peak %d/10000 (r %d)", c, (int)(pk * 10000), r);
    }
    for (int i = 0; i < 128 && n < 60; i++) {
        void *ch = 0;
        if (((f_pig)GAME(0xd9b890))(sys, i, &ch) || !ch) continue;
        int pl = 0; ((f_pb)GAME(0xda5d80))(ch, &pl);
        if (!(pl & 0xff)) continue;
        int pa = 0, mu = 0, vi = 0; float vol = -1, aud = -1, fr = -1; u32 pos = 0;
        ((f_pb)GAME(0xda2520))(ch, &pa); ((f_pb)GAME(0xda3ee0))(ch, &mu); ((f_pb)GAME(0xda5e80))(ch, &vi);
        ((f_pf)GAME(0xda2610))(ch, &vol); ((f_pf)GAME(0xda61c0))(ch, &aud); ((f_pf)GAME(0xda26f0))(ch, &fr);
        ((int (*)(void *, u32 *, int))GAME(0xda7680))(ch, &pos, 1);
        void *snd = 0; char nm[64] = "?"; int ty = -1, fm = -1, nc = -1, bi = -1;
        ((f_pp)GAME(0xda62c0))(ch, &snd);
        if (snd) { int os = -1, pb = -1, sv = -1, db = -1, nsub = -1; u32 len = 0;
            ((int (*)(void *, int *, int *, int *, int *))GAME(0xd9ce50))(snd, &os, &pb, &sv, &db);
            ((f_pi)GAME(0xd9cd80))(snd, &nsub);
            ((int (*)(void *, u32 *, int))GAME(0xd9ccf0))(snd, &len, 1);
            LOG("diag: channel %d sound openstate %d buffered %d%% starving %d diskbusy %d subsounds %d length %ums", i, os, pb, sv & 0xff, db & 0xff, nsub, len); }
        if (snd) { ((f_pn)GAME(0xd9ccb0))(snd, nm, 63); ((int (*)(void *, int *, int *, int *, int *))GAME(0xd9cd30))(snd, &ty, &fm, &nc, &bi); }
        for (int k = 0; k < 512; k++) wave[k] = 0;
        ((int (*)(void *, float *, int, int))GAME(0xda6550))(ch, wave, 512, 0);
        float pk = 0; for (int k = 0; k < 512; k++) { float v = wave[k] < 0 ? -wave[k] : wave[k]; if (v > pk) pk = v; }
        { float m[8] = {-1,-1,-1,-1,-1,-1,-1,-1}, im[16]; float pan = -9, p3 = -9; u32 mode = 0; int spk = -1;
          for (int k = 0; k < 16; k++) im[k] = -1;
          ((int (*)(void *, float *, float *, float *, float *, float *, float *, float *, float *))GAME(0xda3680))(ch, m, m+1, m+2, m+3, m+4, m+5, m+6, m+7);
          ((int (*)(void *, float *, int))GAME(0xda3e00))(ch, im, 16);
          ((f_pf)GAME(0xda2a70))(ch, &pan); ((f_pf)GAME(0xda52a0))(ch, &p3);
          ((int (*)(void *, u32 *))GAME(0xda79d0))(ch, &mode);
          ((f_pi)GAME(0xd9a2a0))(sys, &spk);
          LOG("diag: channel %d speakermix %d %d %d %d %d %d %d %d inmix %d %d pan %d pan3d %d mode %x sysspeakermode %d",
              i, (int)(m[0]*1000), (int)(m[1]*1000), (int)(m[2]*1000), (int)(m[3]*1000), (int)(m[4]*1000), (int)(m[5]*1000), (int)(m[6]*1000), (int)(m[7]*1000),
              (int)(im[0]*1000), (int)(im[1]*1000), (int)(pan*1000), (int)(p3*1000), mode, spk); }
        LOG("diag: channel %d '%s' type %d fmt %d ch %d bits %d paused %d mute %d virtual %d vol %d aud %d freq %d pos %ums peak %d/10000",
            i, nm, ty, fm, nc, bi, pa & 0xff, mu & 0xff, vi & 0xff, (int)(vol * 1000), (int)(aud * 1000), (int)fr, pos, (int)(pk * 10000));
    }
}
static void *diag_thread(void *arg) { (void)arg; for (;;) { p_usleep(1000000); sound_diag(); } return 0; }
#endif
static int helper_started;
static void *il_thread(void *arg) { (void)arg; p_usleep(1000000); il_apply(); return 0; }
static void tick(void)
{
    if (!helper_started) {
        helper_started = 1;
        u32 th[4];
        p_pthread_create(th, 0, il_thread, 0);
#ifdef SOUND_DIAG
        p_pthread_create(th, 0, diag_thread, 0);
#endif
    }
    ach_update();
}

/* ---- network ---- */
struct sockaddr_in { unsigned short fam; unsigned short port; u32 addr; u8 zero[8]; };

static int try_connect(u32 ip_be)
{
    int s = p_socket(2 /*AF_INET*/, 1 /*SOCK_STREAM*/, 0);
    if (s < 0) return -1;
    struct sockaddr_in a = {2, (unsigned short)((PORT >> 8) | ((PORT & 0xff) << 8)), ip_be, {0}};
    if (p_connect(s, &a, sizeof a) == 0) {
        int one = 1;
        p_setsockopt(s, 6 /*IPPROTO_TCP*/, 1 /*TCP_NODELAY*/, &one, sizeof one);
        return s;
    }
    p_close(s);
    return -1;
}

static void *connector(void *arg)
{
    (void)arg;
    for (;;) {
        if (sock < 0) {
            int s = try_connect(0x0100007f);          /* 127.0.0.1 via adb reverse */
            if (s < 0) s = try_connect(0x0202000a);   /* 10.0.2.2: BlueStacks host */
            if (s >= 0) { inlen = 0; sock = s; LOG("connected to virtual portal"); }
        }
        p_usleep(1000000);
        static int tick;
        if (verbose && ++tick % 2 == 0 && tick < 60)
            LOG("calls: init %u update %u shutdown %u driver %u tagupd %u connect %u isconn %u disc %u verbose %u postinit %u",
                calls[0], calls[1], calls[2], calls[3], calls[4], calls[5], calls[6], calls[7], calls[8], calls[9]);
    }
    return 0;
}

static void drop_link(void)
{
    int s = sock;
    sock = -1;
    if (s >= 0) p_close(s);
    LOG("virtual portal link lost");
}

static void pump_in(void)
{
    for (;;) {
        int n = p_recv(sock, inbuf + inlen, sizeof inbuf - inlen, 0x40 /*MSG_DONTWAIT*/);
        if (n == 0) { drop_link(); return; }
        if (n < 0) {
            int e = *p_errno();
            if (e != 11 /*EAGAIN*/) drop_link();
            break;
        }
        inlen += n;
        if (inlen < (int)sizeof inbuf) continue;
        break;
    }
    int off = 0;
    while (inlen - off >= 32) {
        if (verbose && inbuf[off] != 'S') { char t[41]; hex(t, inbuf + off, 20); LOG("in  %s", t); }
        if (inbuf[off] == 'Z') {                 /* from the PC app, not the portal */
            if (inbuf[off + 1] == 'C') {
                int on = inbuf[off + 2] != 0;
                cheats_load();
                if (on != cheats_on) {
                    cheats_on = on;
                    if (!on) { recal_pending = 1; ach_fired = 0; }   /* load and check again */
                    cheats_save();
                    LOG("cheats %s", on ? "on: achievements paused" : "off: achievements count again");
                }
            }
            if (inbuf[off + 1] == 'H') for (int i = 0; i < n_ach; i++) ach[i].sent = 0;   /* hello: send everything */
            off += 32;
            continue;
        }
        if (inbuf[off] == 'Q' && (inbuf[off + 1] & 0xf0) == 0x10 && inbuf[off + 2] == 1)
            record_figure(inbuf + off + 3);
        drv_reportin(inbuf + off, 32);
        n_recv++;
        off += 32;
    }
    for (int i = off; i < inlen; i++) inbuf[i - off] = inbuf[i];
    inlen -= off;
}

static void pump_out(void)
{
    u8 buf[64];
    for (int guard = 0; guard < 8 && sock >= 0; guard++) {
        for (int i = 0; i < 64; i++) buf[i] = 0;
        u32 n = drv_reportout(buf, 32);
        if (!n) break;
        if (verbose && buf[0] != 'S') { char t[41]; hex(t, buf, 20); LOG("out %s", t); }
        if (p_send(sock, buf, 32, 0x4000 /*MSG_NOSIGNAL*/) != 32) { drop_link(); break; }
        n_sent++;
    }
}

/* ---- the glue ---- */
static void init(void)
{
    if (inited) return;

    u32 memsz = drv_memsize(NBUFFERS);
    drv_setmem(p_calloc(1, memsz), memsz);
    drv = p_calloc(1, 0x400);
    drv_ctor(drv);
    for (int i = 0; i < NSLOTS; i++) {
        updaters[i] = p_calloc(1, TAG_UPDATER_SIZE);
        spyro_ctor(updaters[i]);
        tu_activate(updaters[i], drv_gettag(i));
    }
    u32 th[4];
    p_pthread_create(th, 0, connector, 0);
    inited = 1;
    LOG("portal bridge ready (base %x)", base);
}

static void update(float dt)
{
    if (verbose && n_frames < 2) LOG("update called, inited %d", inited);
    if (!inited) return;
    int up = sock >= 0;
    if (up != link_state) {
        link_state = up;
        if (up) for (int i = 0; i < n_ach; i++) ach[i].sent = 0;
        drv_connected(up ? 1 : 0);
    }
    if (up) pump_in();
    drv_update(dt);
    if (sock >= 0) pump_out();
    if (sock >= 0) {
        ach_load();
        for (int i = 0; i < n_ach && sock >= 0; i++) {
            if (ach[i].sent || (!ach[i].pct && !ach[i].done)) continue;
            u8 f[32] = {'Z', 'A', ach[i].pct, ach[i].done};
            for (int k = 0; k < 27 && ach[i].name[k]; k++) f[4 + k] = (u8)ach[i].name[k];
            if (p_send(sock, f, 32, 0x4000) != 32) { drop_link(); break; }
            ach[i].sent = 1;
        }
    }
    for (int i = 0; i < NSLOTS; i++) tu_update(updaters[i]);
    if (n_frames == 30) sync_pending = 1;   /* once per session, after the save has loaded */
    if (sync_pending) fire_unlock_sync();
    n_frames++;
    t_status += dt;
    if (verbose && (n_frames <= 3 || n_frames % 120 == 0)) {
        t_status = 0;
        u32 *d = drv;
        LOG("status: link %d, driver state %u timer %u, frames %u, sent %u, received %u, dt bits %x",
            sock >= 0, d[0x60 / 4], d[0x64 / 4], n_frames, n_sent, n_recv, *(u32 *)&dt);
    }
}

/* TEST BUILDS ONLY (-DFORCE_PORTAL_ON): the game keeps its PortalComponent
 * off during the tutorial (GameFlow.powerOnPortal) and switches it on in the
 * overworld and arenas. To test a figure on a fresh save, the test build keeps
 * the component on: Component::performPostInitialize is hooked (index 9), the
 * component is found by class name (meta->name, meta from the first virtual
 * method, name at +8) and switched on with the engine's own
 * ComponentBindings::set_Enabled, also again whenever the game switches it off. */

#define O_COMPONENT_SET_ENABLED 0x7962d0   /* ComponentBindings::set_Enabled(Component*, bool) */
static u8 *pending_portal_component, *portal_component;

static void enable_pending_component(void)
{
    u8 *comp = pending_portal_component;
    if (!comp) return;
    pending_portal_component = 0;
    if (!comp[9]) {
        ((void (*)(void *, int))GAME(O_COMPONENT_SET_ENABLED))(comp, 1);
        LOG("switched PortalComponent on (enabled %d, flags %x)", comp[9], comp[8]);
    }
}

static void on_post_initialize(u8 *comp)
{
    enable_pending_component();      /* the previous one has finished initialising */
    if (!comp) return;
    void *(*get_meta)(void *) = **(void *(***)(void *))comp;
    u8 *meta = get_meta(comp);
    const char *name = meta ? *(const char **)(meta + 8) : 0;
    if (name && streq(name, "Scripts.PortalComponent") && !comp[9])
        pending_portal_component = portal_component = comp;
}

__attribute__((visibility("default")))
u32 pb_dispatch(int which, u32 lib_base, dlsym_t ds, u32 *args)
{
    static u32 seen;
    base = lib_base;
    p_dlsym = ds;
    if (which >= 0 && which < 16) calls[which]++;
    if (which >= 0 && which < 32 && !(seen & (1u << which))) {
        seen |= 1u << which;
        LOG("first call of glue function %d", which);
    }
    switch (which) {
    case 0: init(); return 0;                                   /* portalInitialize */
    case 1: if (!inited) init(); update(*(float *)&args[0]); tick(); return 0;  /* portalUpdate(float) */
    case 2:                                                     /* portalShutdown: keep running */
        if (verbose) {                       /* log who switched the portal off (return addresses) */
            u32 *sp = args;
            int found = 0;
            for (int i = 0; i < 1024 && found < 24; i++) {
                u32 v = sp[i] - base;
                if (v > 0x6af000 && v < 0x1298064) { LOG("shutdown caller +%d: %x", i, v); found++; }
            }
        }
#ifdef FORCE_PORTAL_ON
        pending_portal_component = portal_component;   /* switch it back on next frame */
#endif
        return 0;
    case 3: if (!inited) init(); return (u32)drv;               /* portalGetDriver */
    case 4: if (!inited) init();                                /* portalGetTagUpdater(int) */
        return (args[0] < NSLOTS) ? (u32)updaters[args[0]] : 0;
    case 5: return 0;                                           /* portalConnect */
    case 6:                                                     /* portalIsConnected */
        tick();
#ifdef FORCE_PORTAL_ON
        enable_pending_component();
#endif
        return inited && sock >= 0 && drv_connstate();
    case 7: return 0;                                           /* portalDisconnect */
    case 8: return 0;                                           /* portalSetVerbose(bool): the bridge keeps its own setting */
#ifdef FORCE_PORTAL_ON
    case 9: on_post_initialize((u8 *)args[0]); return 0;       /* Component::performPostInitialize hook */
#endif
    case 10: return (u32)list_unlocks();                        /* BedrockManager::listContentUnlocks */
    case 11:                                                    /* BedrockInterface::getRemoteVariableAsInt */
        if (args[1] && ends_with((const char *)args[1], "-Available")) return 1;
        if (args[1] && ends_with((const char *)args[1], "ShippedUpdateVersion")) { cheats_load(); return cheats_on ? 3 : 0; }
        return args[2];
    case 14: return (u32)ach_find((const char *)args[1]);      /* GameCenter::findAchievementInternal */
    case 15: ach_submit((const char *)args[0], *(float *)&args[1], args[2] & 0xff); return 0;  /* GameCenter::submitAchievement */
    case 12: if (in_sync) { sync_status_calls++; return 4; } return 5;                            /* getUserConnectionStatus_Internal */
    }
    return 0;
}

/* the compiler may emit these */
void *memset(void *d, int c, size_t n) { u8 *p = d; while (n--) *p++ = (u8)c; return d; }
void *memcpy(void *d, const void *s, size_t n) { u8 *p = d; const u8 *q = s; while (n--) *p++ = *q++; return d; }
