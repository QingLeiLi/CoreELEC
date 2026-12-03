/* Install the GPIO1 handler BEFORE original GPIO setup can unmask IRQ9.
 * Do not erase a fresh slot after original setup. Vendor timer/IR/BT and
 * wired wrapper still execute once. Runtime vector never changes at reset.
 */
push {r4, lr}
mov r4, r0
ldr r3, [r4, #4]
tst.w r3, #0x20
beq original
/* Original GPIO setup does not restore edge/filter; retain channel1 state. */
ldr r3, =0xc1109880
ldr r2, [r3]
ldr r3, =0x1000c9f0
str r2, [r3]
ldr r2, =0xc110988c
ldr r2, [r2]
str r2, [r3, #4]
movs r0, #9
bl #0x10000684
ldr r3, =0x1000d388
mov.w r2, #-1
str r2, [r3]
ldr r3, =0xe000e280
mov.w r2, #0x200
str r2, [r3]
ldr r3, =0x10000064
ldr r2, =0x1000c941
str r2, [r3]
dsb sy
isb sy
original:
mov r0, r4
bl #0x1000c640
pop {r4, pc}
.align 2
.ltorg
