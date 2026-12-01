/* Experimental: fixed-address Thumb, not a replacement community bootloader.
 * Match the vendor IRQ wrapper's bookkeeping and scheduler exit. Mask the
 * level IRQ before publishing it: the MAC/PHY is not acknowledged until Linux
 * resumes, so leaving it enabled could starve the BL301 polling task.
 * IRQ23 is the COMMUNITY routing hypothesis, not hardware-verified on GXLX2.
 */
mov r0, lr
push {r0, lr}
bl #0x10000810
movs r0, #23
bl #0x10000684
movs r0, #23
movs r1, #10
bl #0x100036f8
pop {r0, lr}
b.w #0x10000b0c
