/* Called instead of the one original call to configure wake sources. Preserve
 * all original GPIO/timer/IR/CEC work; add IRQ23 only if source bit9 is present.
 * Clear the shared slot and NVIC pending bit BEFORE unmasking the interrupt.
 */
push {r4, lr}
mov r4, r0
bl #0x10003ca4
ldr r3, [r4, #4]
tst.w r3, #0x200
beq done
ldr r3, =0x1000d3a8
mov.w r2, #-1
str r2, [r3]
ldr r3, =0xe000e280
mov.w r2, #0x800000
str r2, [r3]
/* Install only after the BL301 transfer has completed, never at reset. */
ldr r3, =0x1000009c
ldr r2, =0x1000c601
str r2, [r3]
dsb sy
isb sy
movs r0, #23
bl #0x10000648
done:
pop {r4, pc}
.align 2
.ltorg
