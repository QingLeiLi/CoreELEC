/* Run original resume cleanup first. Only touch ETH when it was advertised.
 * The handler already masks IRQ23; the cleanup also covers a different wake
 * source winning the race. No MAC/PHY MMIO is guessed here.
 */
push {r4, lr}
bl #0x10003800
ldr r3, =0x10007050
ldr r3, [r3]
tst.w r3, #0x200
beq done
movs r0, #23
bl #0x10000684
ldr r3, =0xe000e280
mov.w r2, #0x800000
str r2, [r3]
ldr r3, =0x1000d3a8
mov.w r2, #-1
str r2, [r3]
ldr r3, =0x1000009c
ldr r2, =0x1000016f
str r2, [r3]
dsb sy
isb sy
done:
pop {r4, pc}
.align 2
.ltorg
