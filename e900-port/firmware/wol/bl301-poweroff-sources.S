/* Explicit experimental wired poweroff variant. Preserve the complete vendor
 * response, including its distinct poweroff mask/GPIO records; add only ETH9.
 * The shared IRQ23 arm/poll/disarm code also runs with suspend_from == 0.
 * This does NOT change DDR rails, vendor power callbacks or BL31 reset flow.
 */
push {r4, lr}
mov r4, r0
bl #0x1000a770
ldr r3, [r4, #4]
orr.w r3, r3, #0x200
str r3, [r4, #4]
pop {r4, pc}
