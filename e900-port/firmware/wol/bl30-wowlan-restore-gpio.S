/* Restore only the added GPIO1/channel1 edge/polarity and filter fields.
 * Original BL30 saves/restores PIN_03_SEL itself, but does not restore these.
 * State is captured before original setup; preserve every unrelated channel.
 */
ldr r0, =0x1000c9f0
ldr r3, =0xc1109880
ldr r1, [r0]
ldr r2, =0x20002
and.w r1, r1, r2
ldr.w ip, [r3]
bic.w ip, ip, r2
orr.w r1, r1, ip
str r1, [r3]
ldr r3, =0xc110988c
ldr r1, [r0, #4]
and.w r1, r1, #0xf0
ldr r2, [r3]
bic.w r2, r2, #0xf0
orrs r2, r1
str r2, [r3]
bx lr
.align 2
.ltorg
