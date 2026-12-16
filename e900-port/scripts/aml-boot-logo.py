"""Replace only the boot pictures in the pinned E900 AML_RES v2 component."""
import struct
import zlib

BOOT_PICTURES = {b'bootup': (1920, 1080), b'bootup_1080': (1920, 1080),
                 b'bootup_720': (1280, 720)}


def bitmap_offset(bitmap, width, height):
    pixel_offset = 70
    end = pixel_offset + width * height * 2
    if (len(bitmap) < end or bitmap[:2] != b'BM' or
            struct.unpack_from('<I', bitmap, 10)[0] != pixel_offset or
            struct.unpack_from('<iiHHI', bitmap, 18) != (width, height, 1, 16, 3) or
            struct.unpack_from('<III', bitmap, 54) != (0xf800, 0x7e0, 0x1f)):
        raise ValueError('Unexpected RGB565 boot bitmap format')
    return pixel_offset


def replace_boot_pictures(container, splash):
    crc, version, magic, size, count, align = struct.unpack_from('<II8sIII', container)
    if (version, magic, size, count, align) != (2, b'AML_RES!', len(container), 10, 16):
        raise ValueError('Unexpected AML logo container')
    if crc != (zlib.crc32(container[4:]) ^ 0xffffffff):
        raise ValueError('AML logo input CRC mismatch')

    offset = bitmap_offset(splash, 1920, 1080)
    full = splash[offset:offset + 1920 * 1080 * 2]
    # The source and destination are both bottom-up, unpadded RGB565 rows.
    scaled = bytearray()
    for y in range(720):
        row = (y * 3 // 2) * 1920 * 2
        for group in range(0, 1920 * 2, 6):
            # Keep the first two pixels of each three-pixel source group.
            scaled.extend(full[row + group:row + group + 4])
    image = bytearray(container)
    seen = set()
    previous_end = 64 * (count + 1)
    for index in range(count):
        off = 64 * (index + 1)
        marker, _, length, start = struct.unpack_from('<4I', container, off)
        name = container[off + 32:off + 64].split(b'\0', 1)[0]
        if marker != 0x27051956 or start % align or start < previous_end or start + length > size:
            raise ValueError('Invalid AML logo descriptor bounds')
        previous_end = start + length
        if name not in BOOT_PICTURES:
            continue
        if name in seen:
            raise ValueError('Duplicate AML boot picture')
        seen.add(name)
        width, height = BOOT_PICTURES[name]
        pixel_start = start + bitmap_offset(container[start:previous_end], width, height)
        pixels = scaled if width == 1280 else full
        image[pixel_start:pixel_start + len(pixels)] = pixels
    if seen != BOOT_PICTURES.keys():
        raise ValueError('Incomplete AML boot pictures')
    struct.pack_into('<I', image, 0, zlib.crc32(image[4:]) ^ 0xffffffff)
    return bytes(image)
