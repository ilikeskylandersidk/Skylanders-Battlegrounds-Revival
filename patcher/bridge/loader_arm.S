/* ARM (armeabi-v7a) loader, placed in the unused padding at the end of
 * libBattleGrounds.so's code segment (vaddr CAVE). Same job as loader.S:
 * each patched function branches to its trampoline here, which sets ip to the
 * glue index and jumps to start. start dlopens libportalbridge.so once (with
 * the game's own dlopen/dlsym GOT entries), keeps pb_dispatch in a spare word
 * after .bss (SLOT) and calls
 *     pb_dispatch(index, lib_base, dlsym, &first_original_argument)
 * The four register arguments are pushed right below the caller's stack
 * arguments, so all of them form one array. Everything is relative to the
 * library base; the code has no relocations. */
        .syntax unified
        .arm
        .text
start:
        push {r0, r1, r2, r3}
        push {r4, r5, r6, lr}
        mov r4, ip                      /* glue index */
        adr r5, start
        ldr r6, L_cave
        sub r5, r5, r6                  /* r5 = library base */
        ldr r6, L_slot
        ldr r0, [r5, r6]
        cmp r0, #0
        bne 3f
        adr r0, libname
        mov r1, #0
        ldr r6, L_dlopen
        ldr r6, [r5, r6]
        blx r6
        cmp r0, #0
        beq 9f
        adr r1, symname
        ldr r6, L_dlsym
        ldr r6, [r5, r6]
        blx r6
        cmp r0, #0
        beq 9f
        ldr r6, L_slot
        str r0, [r5, r6]
3:      mov ip, r0
        mov r0, r4
        mov r1, r5
        ldr r2, L_dlsym
        ldr r2, [r5, r2]
        add r3, sp, #16                 /* the saved r0-r3, then the stack arguments */
        blx ip
        b 8f
9:      mov r0, #0
8:      pop {r4, r5, r6, lr}
        add sp, sp, #16
        bx lr
L_cave:   .word CAVE
L_slot:   .word SLOT
L_dlopen: .word GOT_DLOPEN
L_dlsym:  .word GOT_DLSYM
/* trampoline i is at tramps + 8 * i */
        .global tramps
tramps:
        .irp i, 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15
        mov ip, #\i
        b start
        .endr
libname: .asciz "libportalbridge.so"
symname: .asciz "pb_dispatch"
        .balign 4
