#!/usr/bin/env python3
"""Install the image IPTV Simple instance before Kodi creates the first profile."""
from pathlib import Path
import tempfile


def seed_instance(board, profile, defaults):
    if not board.is_file() or board.read_bytes().rstrip(b'\0') != b'gxlx2_p291_1g_e900v21c':
        return False
    if (profile / 'settings.xml').exists() or any(profile.glob('instance-settings-*.xml')):
        return False

    data = defaults.read_bytes()
    profile.mkdir(parents=True, exist_ok=True)
    instance = profile / 'instance-settings-1.xml'
    with tempfile.NamedTemporaryFile(dir=profile) as temporary:
        temporary.write(data)
        temporary.flush()
        try:
            instance.hardlink_to(temporary.name)
        except FileExistsError:
            return False
    return True


if __name__ == '__main__':
    if seed_instance(
        Path('/proc/device-tree/coreelec-dt-id'),
        Path('/storage/.kodi/userdata/addon_data/pvr.iptvsimple'),
        Path('/usr/share/kodi/config/e900-iptv-simple-default.xml'),
    ):
        print('Installed the E900 IPTV Simple default instance')
