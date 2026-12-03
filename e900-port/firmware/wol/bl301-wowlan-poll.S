/* Consume only armed Wi-Fi slot2. Existing wired poll and original loop
 * handle all other events. Return WIFI_WAKEUP=5 via the real epilogue.
 */
ldr r3, =0x10007050
ldr r3, [r3]
tst.w r3, #0x20
beq original
ldr r3, =0x1000d388
ldr r2, [r3]
cmp r2, #9
bne original
mov.w r2, #-1
str r2, [r3]
movs r6, #5
b.w #0x1000b830
original:
b.w #0x1000c740
.align 2
.ltorg
