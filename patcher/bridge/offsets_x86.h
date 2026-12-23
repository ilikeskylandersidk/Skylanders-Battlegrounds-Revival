/* addresses inside the x86 libBattleGrounds.so v1.3.3 */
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
#define O_SENTINEL      0x12b7c00   /* value BedrockManager uses for empty table entries */
#define O_BEDROCK_EVENT 0x6ff260    /* Bedrock event handler(int event); 7 = content unlocks */
#define O_PROJECT_INITIALIZED 0x720030   /* Project::isInitialized() */
#define O_PROJECT_CALLBACKS   0x720180   /* Project::getCallbackManager() */
#define O_GC_INSTANCE     0x7301c0   /* igTSingleton<GameCenter>::getInstance(); callback at +8 */
#define O_GC_LOADED_OK    0x860380   /* GameCenter::onLoadAchievementsSuccess() */
#define O_ACH_INSTANTIATE 0x79b600   /* GameCenterAchievement::instantiateFromPool(pool) */
#define O_GET_POOL        0x9c71a0   /* Core::igGetMemoryPool(int) */
#define O_POOL_ID_PTR     0x134224c  /* GOT entry: int* (pool the JNI loader uses) */
#define O_STRREF_ASSIGN   0x996560   /* Core::igStringRef::operator=(const char*) */
#define O_AUDIO_CTX   0x1386790   /* igTSingleton<Audio::igAudioContext>::_instance */
#define O_COMPONENT_SET_ENABLED 0x7962d0   /* ComponentBindings::set_Enabled(Component*, bool) */
#define O_CODE_LO 0x6af000          /* code range, only for logging return addresses */
#define O_CODE_HI 0x1298064
