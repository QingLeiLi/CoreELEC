/* Enter at the original loop head, BEFORE its CEC slot load. A fresh ETH23
 * message is consumed exactly once, then the vendor return epilogue runs.
 * Otherwise replay the two displaced instructions and keep the entire vendor
 * timer/IR/CEC/GPIO/BT loop. Never jump straight to an arbitrary resume address.
 */
ldr r3, =0x1000d3a8
ldr r2, [r3]
cmp r2, #23
bne original
mov.w r2, #-1
str r2, [r3]
movs r6, #10
b.w #0x1000b830
original:
ldr r3, =0x1000d398
ldr r2, [r3]
b.w #0x1000b72a
.align 2
.ltorg
