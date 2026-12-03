/* The M3 GPIO1 handler has the same real scheduler ABI as vendor IRQ9.
 * Mask the level IRQ before publishing to avoid a storm while Linux sleeps.
 * A high level was observed by hardware; no guessed GPIO MMIO is needed.
 */
mov r0, lr
push {r0, lr}
bl #0x10000810
movs r0, #9
bl #0x10000684
movs r0, #9
movs r1, #2
bl #0x100036f8
pop {r0, lr}
b.w #0x10000b0c
