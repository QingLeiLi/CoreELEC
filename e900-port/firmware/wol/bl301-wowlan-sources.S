/* Opt-in P291 only. Keep the complete wired+vendor response, append one GPIO.
 * GPIO indices here are peripheral-local: 86 + BL30's 10 = IRQ mux96/X7.
 * IRQ9/channel1/slot2 are distinct from vendor BT IRQ8 and wired IRQ23.
 * Pin high matches the existing Linux/WCN GPIO_IRQ_HIGH contract.
 */
push {r4, r5, r6, lr}
mov r4, r0
mov r5, r1
bl #0x1000c700
cmp r5, #0
beq done
ldr r3, [r4, #4]
orr.w r3, r3, #0x20
str r3, [r4, #4]
/* Exact pinned vendor response has two records; third begins at +68. */
add.w r6, r4, #68
movs r3, #0x20
str r3, [r6]
movs r3, #86
str r3, [r6, #4]
movs r3, #0
str r3, [r6, #8]
mov.w r3, #-1
str r3, [r6, #12]
str r3, [r6, #16]
movs r3, #9
str r3, [r6, #20]
movs r3, #1
str r3, [r6, #24]
movs r3, #3
str r3, [r4, #8]
done:
pop {r4, r5, r6, pc}
