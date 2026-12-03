/* Original descriptor cleanup masks IRQ9; also cover other-source wake races.
 * Restore the exact vendor IRQ9 vector and clear pending plus shared slot.
 */
push {r4, lr}
bl #0x1000c6a0
ldr r3, =0x10007050
ldr r3, [r3]
tst.w r3, #0x20
beq done
movs r0, #9
bl #0x10000684
bl #0x1000c840
ldr r3, =0xe000e280
mov.w r2, #0x200
str r2, [r3]
ldr r3, =0x1000d388
mov.w r2, #-1
str r2, [r3]
ldr r3, =0x10000064
ldr r2, =0x100037b5
str r2, [r3]
dsb sy
isb sy
done:
pop {r4, pc}
.align 2
.ltorg
