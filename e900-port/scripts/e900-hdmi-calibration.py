#!/usr/bin/env python3
"""Apply a Kodi calibration only when the recorded HDMI EDID is present."""
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import xml.etree.ElementTree as ET


def connected_edid(connector):
    hpd = connector / 'hpd_state'
    try:
        if hpd.read_text().strip() != '1':
            return None
        edid = bytes.fromhex((connector / 'rawedid').read_text())
        if hpd.read_text().strip() != '1':
            return None
    except (OSError, ValueError):
        return None
    if not edid.startswith(b'\x00\xff\xff\xff\xff\xff\xff\x00'):
        return None
    if len(edid) < 128 or len(edid) != 128 * (edid[126] + 1):
        return None
    if any(sum(edid[i:i + 128]) % 256 for i in range(0, len(edid), 128)):
        return None
    return hashlib.sha256(edid).hexdigest()


def write_atomic(path, content, mode):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            os.fchmod(output.fileno(), mode)
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def matching_resolutions(resolutions, description):
    return [
        entry for entry in resolutions.findall('resolution')
        if entry.findtext('description', '').casefold() == description.casefold()
    ]


def has_values(entry, preset):
    try:
        return (
            int(entry.findtext('subtitles', '')) == preset['subtitles']
            and float(entry.findtext('pixelratio', '')) == preset['pixelratio']
            and all(int(entry.findtext(f'overscan/{side}', '')) == value
                    for side, value in preset['overscan'].items())
        )
    except ValueError:
        return False


def apply_calibration(settings, preset_file, edid):
    preset = json.loads(preset_file.read_text())
    state = settings.with_name('.e900-hdmi-calibration.json')
    match = edid == preset['edid_sha256']
    if not settings.is_file() or (not match and not state.is_file()):
        return None

    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    root = ET.parse(settings, parser=parser).getroot()
    if root.tag != 'settings':
        return None
    resolutions = root.find('resolutions')
    if resolutions is None:
        resolutions = ET.SubElement(root, 'resolutions')
    mode = stat.S_IMODE(settings.stat().st_mode)

    managed = {}
    if state.is_file():
        previous = json.loads(state.read_text())
        if 'description' in previous:
            # State from the original 60 Hz-only preset.
            managed = {previous['description']: previous}
        else:
            managed = previous['modes']

    if match:
        added = {}
        for description, values in preset['modes'].items():
            if matching_resolutions(resolutions, description):
                continue
            entry = ET.SubElement(resolutions, 'resolution')
            ET.SubElement(entry, 'description').text = description
            for name in ('subtitles', 'pixelratio'):
                ET.SubElement(entry, name).text = str(values[name])
            overscan = ET.SubElement(entry, 'overscan')
            for side, value in values['overscan'].items():
                ET.SubElement(overscan, side).text = str(value)
            added[description] = values
        if not added:
            return None
        # Record ownership before changing Kodi's file so a restart can undo our entries.
        managed.update(added)
        write_atomic(state, (json.dumps({'modes': managed}) + '\n').encode(), 0o600)
        write_atomic(settings, ET.tostring(root, encoding='utf-8', xml_declaration=True), mode)
        return 'Applied HDMI calibration for ' + preset['display']

    removed = False
    for description, values in managed.items():
        entries = matching_resolutions(resolutions, description)
        if len(entries) == 1 and has_values(entries[0], values):
            resolutions.remove(entries[0])
            removed = True
    if removed:
        write_atomic(settings, ET.tostring(root, encoding='utf-8', xml_declaration=True), mode)
    state.unlink()
    return 'Removed managed calibration after HDMI display changed' if removed else None


if __name__ == '__main__':
    board = Path('/proc/device-tree/coreelec-dt-id')
    if board.is_file() and board.read_bytes().rstrip(b'\0') == b'gxlx2_p291_1g_e900v21c':
        message = apply_calibration(
            Path('/storage/.kodi/userdata/guisettings.xml'),
            Path('/usr/share/kodi/config/e900-hdmi-calibration.json'),
            connected_edid(Path('/sys/class/amhdmitx/amhdmitx0')),
        )
        if message:
            print(message)
