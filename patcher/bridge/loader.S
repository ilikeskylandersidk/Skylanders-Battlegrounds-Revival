/* Loader placed in the unused padding at the end of libBattleGrounds.so's code
 * segment (vaddr CAVE). Each empty portal stub is patched to
 *     mov eax, <index> ; jmp CAVE
 * The loader dlopens libportalbridge.so once (using the game's own dlopen/dlsym
 * GOT entries), keeps pb_dispatch in a spare word after .bss (SLOT), and calls
 *     pb_dispatch(index, lib_base, dlsym, &first_original_argument)
 * returning its result in eax. Everything is relative to the library base. */
        .intel_syntax noprefix
        .text
start:
        push ebp
        mov ebp, esp
        push ebx
        push esi
        mov esi, eax                    /* stub index */
        call here
here:   pop ebx
        sub ebx, offset HERE_VA                /* ebx = library base */
        mov eax, [ebx + SLOT]
        test eax, eax
        jnz 3f
        sub esp, 8
        push 0                          /* RTLD_NOW|RTLD_LOCAL (32-bit bionic) */
        lea eax, [ebx + LIBNAME_VA]
        push eax
        call dword ptr [ebx + GOT_DLOPEN]
        add esp, 16
        test eax, eax
        jz 9f
        sub esp, 8
        lea ecx, [ebx + SYMNAME_VA]
        push ecx
        push eax
        call dword ptr [ebx + GOT_DLSYM]
        add esp, 16
        test eax, eax
        jz 9f
        mov [ebx + SLOT], eax
3:      lea ecx, [ebp + 8]
        push ecx                        /* pointer to the original arguments */
        push dword ptr [ebx + GOT_DLSYM]
        push ebx                        /* library base */
        push esi                        /* index */
        call eax
        add esp, 16
        jmp 8f
9:      xor eax, eax
8:      pop esi
        pop ebx
        pop ebp
        ret
/* Component::performPostInitialize(this) entry hook: report the component to
 * the bridge (index 9), then run the 7 displaced bytes and continue. */
hook_postinit:
        push dword ptr [esp + 4]        /* this */
        mov eax, 9
        call start
        add esp, 4
        sub esp, 0x1c
        mov dword ptr [esp + 0x14], esi
        .byte 0xe9
        .long POSTINIT_RESUME - (. + 4 - start + CAVE)
libname: .asciz "libportalbridge.so"
symname: .asciz "pb_dispatch"
        .set HERE_VA, here - start + CAVE
        .set LIBNAME_VA, libname - start + CAVE
        .set SYMNAME_VA, symname - start + CAVE
