#!/usr/bin/env python3
"""Preinstall the pinned official Kodi 21 Chinese language resource, offline."""
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import zipfile

VERSION = '11.0.105'
ADDON = 'resource.language.zh_cn'
ARCHIVE = f'{ADDON}-{VERSION}.zip'
SHA256 = '3afd256581ffb40c6439c8f55f00db747459d97b0e664f97b84aab6a81821a9a'
SOURCE = f'https://mirrors.kodi.tv/addons/omega/{ADDON}/{ARCHIVE}'
NAMES = {'addon.xml', 'icon.png', 'resources/langinfo.xml', 'resources/strings.po'}
REGIONAL_DEFAULTS = {
    'locale.language': ADDON,
    # Estuary's Default fontset lacks CJK; its Arial fontset uses the bundled
    # Unicode arial.ttf. A language resource alone does not select this fontset.
    'lookandfeel.font': 'Arial',
    'locale.country': 'Beijing (12h)',
    'locale.timezonecountry': 'China',
    'locale.timezone': 'Asia/Shanghai',
}


def overlay(port):
    path = Path(port) / 'vendor/kodi' / ARCHIVE
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError('Changed Chinese language archive')
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) != len(NAMES) or set(z.namelist()) != {ADDON + '/' + n for n in NAMES}:
            raise ValueError('Unexpected language archive contents')
        if any(i.file_size > 2 * 1024 * 1024 for i in z.infolist()):
            raise ValueError('Oversized language resource')
        files = {'usr/share/kodi/addons/' + n: z.read(n) for n in z.namelist()}
    metadata = dict(addon=ADDON, version=VERSION, source=SOURCE, archive_sha256=SHA256,
                    files={n: hashlib.sha256(b).hexdigest() for n, b in files.items()})
    files['usr/share/e900/language-zh-cn.json'] = (json.dumps(metadata, indent=2) + '\n').encode()
    # EnvironmentFile=/storage/.cache/timezone in the original service takes
    # precedence over Environment=, so later user timezone choices still win.
    files['usr/lib/systemd/system/tz-data.service.d/20-e900-region.conf'] = (
        '[Service]\nEnvironment=TIMEZONE=' + REGIONAL_DEFAULTS['locale.timezone'] + '\n').encode()
    return files


def prepare(image):
    image = Path(image).resolve()
    metadata_path = image / 'usr/share/e900/language-zh-cn.json'
    metadata = json.loads(metadata_path.read_text())
    if (metadata['addon'], metadata['version'], metadata['archive_sha256']) != (ADDON, VERSION, SHA256):
        raise ValueError('Unexpected language image provenance')
    expected = {'usr/share/kodi/addons/' + ADDON + '/' + n for n in NAMES}
    if set(metadata['files']) != expected:
        raise ValueError('Incomplete language image')
    for name, digest in metadata['files'].items():
        path = image / name
        if not path.resolve().is_relative_to(image) or path.is_symlink():
            raise ValueError('Language resource outside image')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError('Modified language image resource: ' + name)
    addon = ET.parse(image / 'usr/share/kodi/addons' / ADDON / 'addon.xml').getroot()
    if addon.get('id') != ADDON or addon.get('version') != VERSION:
        raise ValueError('Unexpected language addon identity')
    extension = addon.find("extension[@point='kodi.resource.language']")
    if extension is None or extension.get('locale') != 'zh_CN':
        raise ValueError('Missing Chinese language extension')
    if extension.find('charsets/gui').get('unicodefont') != 'true':
        raise ValueError('Chinese resource must request Unicode fonts')
    # This exact Kodi source ships arial.ttf for non-Latin text. Do not change
    # users' language, skin or font choices during image assembly/update.
    font = image / 'usr/share/kodi/media/Fonts/arial.ttf'
    if not font.is_file() or font.stat().st_size < 1024:
        raise ValueError('Missing bundled Unicode font arial.ttf')
    # kodi-config copies this template only when the user's guisettings.xml
    # does not exist. Never edit /storage or reset an existing user profile.
    defaults = image / 'usr/share/kodi/config/guisettings.xml'
    default_tree = ET.parse(defaults)
    if default_tree.getroot().tag != 'settings':
        raise ValueError('Unexpected Kodi default settings')
    for ident, value in REGIONAL_DEFAULTS.items():
        entries = default_tree.getroot().findall("setting[@id='" + ident + "']")
        if len(entries) > 1:
            raise ValueError('Duplicate regional default: ' + ident)
        entry = entries[0] if entries else ET.SubElement(default_tree.getroot(), 'setting', id=ident)
        entry.attrib.pop('default', None)
        entry.text = value
    manifest = image / 'usr/share/kodi/system/addon-manifest.xml'
    tree = ET.parse(manifest)
    if tree.getroot().tag != 'addons':
        raise ValueError('Unexpected Kodi addon manifest')
    entries = [n for n in tree.getroot().findall('addon') if n.text == ADDON]
    if not entries:
        ET.SubElement(tree.getroot(), 'addon').text = ADDON
        tree.write(manifest, encoding='utf-8', xml_declaration=True)
    elif len(entries) != 1:
        raise ValueError('Duplicate Chinese addon manifest entry')
    default_tree.write(defaults, encoding='utf-8', xml_declaration=True)
    print('Chinese (Simple) language bundled and registered; existing user preferences preserved')


if __name__ == '__main__':
    prepare(sys.argv[1])
