/* Link-time stand-in for Android's libc.so (only the names matter; never shipped). */
int socket(){return 0;} int connect(){return 0;} int send(){return 0;} int recv(){return 0;}
int close(){return 0;} int usleep(){return 0;} int *__errno(){return 0;} void *calloc(){return 0;}
int pthread_create(){return 0;} int setsockopt(){return 0;}
int open(){return 0;} int read(){return 0;} int write(){return 0;}
