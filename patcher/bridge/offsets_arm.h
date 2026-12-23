/* addresses inside the ARM (armeabi-v7a) libBattleGrounds.so v1.3.3
 * (the same functions as offsets_x86.h, found by their exported names) */
#define O_DRV_CTOR      0x6b4130    /* tfbPortalDriver_V2::tfbPortalDriver_V2() */
#define O_DRV_MEMSIZE   0x6b2834
#define O_DRV_SETMEM    0x6b283c
#define O_DRV_CONNECTED 0x6b2a3c
#define O_DRV_UPDATE    0x6b3e6c
#define O_DRV_REPORTOUT 0x6b34f8
#define O_DRV_REPORTIN  0x6b2b00
#define O_DRV_GETTAG    0x6b27d8
#define O_DRV_CONNSTATE 0x6b27dc
#define O_DRV_RESET     0x6b4040
#define O_SPYRO_CTOR    0x6b9588
#define O_TU_ACTIVATE   0x6c23bc
#define O_TU_UPDATE     0x6c257c
#define O_SENTINEL      0xf8fa88    /* BedrockManager::kInvalidContentKey (empty table entries) */
#define O_BEDROCK_EVENT 0x6f1b70    /* Bedrock event handler(int event); 7 = content unlocks */
#define O_PROJECT_INITIALIZED 0x70c670
#define O_PROJECT_CALLBACKS   0x70c760
#define O_GC_INSTANCE     0x7195e0
#define O_GC_LOADED_OK    0x809c78
#define O_ACH_INSTANTIATE 0x778aa4
#define O_GET_POOL        0x95a454
#define O_POOL_ID_PTR     0xf6aaa4  /* GOT entry: &kMemoryPoolPersistent */
#define O_STRREF_ASSIGN   0x9336a4
#define O_AUDIO_CTX       0xfa7354
#define O_COMPONENT_SET_ENABLED 0x775ec0
#define O_CODE_LO 0x6a0000
#define O_CODE_HI 0xecf998
