/* Keep the vendor response and GPIO records. Advertise internal PHY only for
 * suspend_from != 0, leaving the untested poweroff path byte-for-byte intact.
 * Wake reason10 and source bit9 are DIFFERENT numbering spaces.
 */
push {r4, r5, r6, lr}
mov r4, r0
mov r5, r1
bl #0x1000a770
cmp r5, #0
beq done
ldr r3, [r4, #4]
orr.w r3, r3, #0x200
str r3, [r4, #4]
done:
pop {r4, r5, r6, pc}
