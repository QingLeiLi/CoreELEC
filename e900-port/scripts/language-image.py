#!/usr/bin/env python3
"""Offline Kodi 21 locale, living-room skin and ARM32 IPTV dependencies."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

VERSION = '11.0.105'
ADDON = 'resource.language.zh_cn'
ARCHIVE = f'{ADDON}-{VERSION}.zip'
SHA256 = '3afd256581ffb40c6439c8f55f00db747459d97b0e664f97b84aab6a81821a9a'
SOURCE = f'https://mirrors.kodi.tv/addons/omega/{ADDON}/{ARCHIVE}'
NAMES = {'addon.xml', 'icon.png', 'resources/langinfo.xml', 'resources/strings.po'}
SIMPLE_SKIN = 'skin.e900.simple'
SIMPLE_SKIN_VERSION = '1.1.5'
SIMPLE_HOME = 'usr/share/e900/e900-kodi-home.xml'
REGIONAL_DEFAULTS = {
    'locale.language': ADDON,
    # Estuary's Default fontset lacks CJK; its Arial fontset uses the bundled
    # Unicode arial.ttf. A language resource alone does not select this fontset.
    'lookandfeel.font': 'Arial',
    'lookandfeel.skin': SIMPLE_SKIN,
    # Native Kodi startup action: Play TV once the PVR manager is ready.
    'lookandfeel.startupaction': '1',
    # 50 Hz desktop for live TV, but match the film cadence when supported.
    'videoplayer.adjustrefreshrate': '2',  # On start/stop
    'locale.country': 'Beijing (12h)',
    'locale.timezonecountry': 'China',
    'locale.timezone': 'Asia/Shanghai',
}


# Official CoreELEC 21.3 Amlogic-ng ARM32 binaries, exercised on this image.
# Keep the dependency closure together; the kernel itself remains ARM64.
IPTV_PACKAGES = [
    {
        "addon": "inputstream.adaptive",
        "version": "21.5.24.1",
        "url": "https://addons.coreelec.org/Amlogic-ng/21.3/arm/inputstream.adaptive/inputstream.adaptive-21.5.24.1.zip",
        "bytes": 1355701,
        "sha256": "6c0eb6d2012e81f404cd233d4cf87210304387fdf120dad3bff860c2ae2ff5c8",
        "zip": "inputstream.adaptive-21.5.24.1.zip"
    },
    {
        "addon": "pvr.iptvsimple",
        "version": "21.11.0.1",
        "url": "https://addons.coreelec.org/Amlogic-ng/21.3/arm/pvr.iptvsimple/pvr.iptvsimple-21.11.0.1.zip",
        "bytes": 1225690,
        "sha256": "aebbbc4548b64d6aba45c9487cc30945343c6628d0c47740bb79e9cb81f73d98",
        "zip": "pvr.iptvsimple-21.11.0.1.zip"
    },
    {
        "addon": "inputstream.rtmp",
        "version": "21.1.2.1",
        "url": "https://addons.coreelec.org/Amlogic-ng/21.3/arm/inputstream.rtmp/inputstream.rtmp-21.1.2.1.zip",
        "bytes": 269493,
        "sha256": "2b2feffdf764a21c91759074608cb42d8080b598ef7a224e69f4c9604ee1a153",
        "zip": "inputstream.rtmp-21.1.2.1.zip"
    },
    {
        "addon": "inputstream.ffmpegdirect",
        "version": "21.3.8.1",
        "url": "https://addons.coreelec.org/Amlogic-ng/21.3/arm/inputstream.ffmpegdirect/inputstream.ffmpegdirect-21.3.8.1.zip",
        "bytes": 541613,
        "sha256": "8a1390b834eef2ae8bb52aa87a7499b28d9b16bd971428da8ef1c738ef4c0e4e",
        "zip": "inputstream.ffmpegdirect-21.3.8.1.zip"
    }
]


def extract_iptv_archive(archive, package):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != package['sha256']:
        raise ValueError('Changed IPTV archive: ' + package['addon'])
    extracted = {}
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            name = Path(info.filename)
            if (name.is_absolute() or '..' in name.parts or
                    not name.parts or name.parts[0] != package['addon']):
                raise ValueError('Unexpected IPTV archive path')
            if info.is_dir():
                continue
            dest = 'usr/share/kodi/addons/' + info.filename
            if dest in extracted:
                raise ValueError('Duplicate IPTV archive file')
            extracted[dest] = z.read(info)
    prefix = 'usr/share/kodi/addons/' + package['addon'] + '/'
    addon = ET.fromstring(extracted[prefix + 'addon.xml'])
    if addon.get('id') != package['addon'] or addon.get('version') != package['version']:
        raise ValueError('Unexpected IPTV addon identity')
    extension = next(n for n in addon.findall('extension') if n.get('library_linux'))
    library = extracted[prefix + extension.get('library_linux')]
    if library[:6] != b'\x7fELF\x01\x01' or int.from_bytes(library[18:20], 'little') != 40:
        raise ValueError('IPTV addon requires little-endian ARM32 ELF')
    return extracted, dict(package, files={n: hashlib.sha256(v).hexdigest() for n, v in extracted.items()})


def iptv_overlay(port):
    files, records = {}, []
    for package in IPTV_PACKAGES:
        archive = Path(port) / 'vendor/kodi' / package['zip']
        extracted, record = extract_iptv_archive(archive, package)
        files.update(extracted)
        records.append(record)
    files['usr/share/e900/iptv-addons.json'] = (json.dumps(records, indent=2) + '\n').encode()
    return files


def prepare_iptv(image, manifest_tree):
    metadata_path = image / 'usr/share/e900/iptv-addons.json'
    records = json.loads(metadata_path.read_text())
    declared = [{k: r[k] for k in IPTV_PACKAGES[0]} for r in records]
    built_archive = os.environ.get('E900_BUILT_IPTV_SIMPLE')
    built = None
    allowed = [IPTV_PACKAGES]
    if built_archive:
        archive = Path(built_archive)
        if archive.name != 'pvr.iptvsimple-21.11.1.1.zip':
            raise ValueError('Unexpected source-built IPTV package version')
        package = dict(addon='pvr.iptvsimple', version='21.11.1.1',
                       url='https://github.com/kodi-pvr/pvr.iptvsimple/tree/21.11.0-Omega',
                       bytes=archive.stat().st_size,
                       sha256=hashlib.sha256(archive.read_bytes()).hexdigest(), zip=archive.name)
        extracted, built = extract_iptv_archive(archive, package)
        allowed.append([package if p['addon'] == 'pvr.iptvsimple' else p for p in IPTV_PACKAGES])
    if declared not in allowed:
        raise ValueError('Unexpected IPTV image provenance')

    ids = {p['addon'] for p in IPTV_PACKAGES}
    for record in records:
        prefix = 'usr/share/kodi/addons/' + record['addon'] + '/'
        if prefix + 'addon.xml' not in record['files']:
            raise ValueError('Missing IPTV addon manifest')
        for name, digest in record['files'].items():
            path = image / name
            if (not name.startswith(prefix) or not path.resolve().is_relative_to(image)
                    or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest):
                raise ValueError('Modified IPTV image resource: ' + name)
        addon = ET.parse(image / prefix / 'addon.xml').getroot()
        if addon.get('id') != record['addon'] or addon.get('version') != record['version']:
            raise ValueError('Unexpected IPTV addon identity')
        libraries = [node.get('library_linux') for node in addon.findall('extension')
                     if node.get('library_linux')]
        if not libraries or any(prefix + library not in record['files'] for library in libraries):
            raise ValueError('Missing IPTV entry library in image inventory: ' + record['addon'])
        for dep in addon.findall('requires/import'):
            if not dep.get('addon').startswith('kodi.') and dep.get('addon') not in ids and dep.get('optional') != 'true':
                raise ValueError('Missing bundled IPTV dependency: ' + dep.get('addon'))
        existing = [n for n in manifest_tree.getroot().findall('addon') if n.text == record['addon']]
        if not existing:
            ET.SubElement(manifest_tree.getroot(), 'addon').text = record['addon']
        elif len(existing) != 1:
            raise ValueError('Duplicate IPTV addon manifest entry')


    if built:
        manifest_name = 'usr/share/kodi/addons/pvr.iptvsimple/addon.xml'
        for dep in ET.fromstring(extracted[manifest_name]).findall('requires/import'):
            if (not dep.get('addon').startswith('kodi.') and dep.get('addon') not in ids
                    and dep.get('optional') != 'true'):
                raise ValueError('Missing source-built IPTV dependency: ' + dep.get('addon'))

    if built and declared == IPTV_PACKAGES:
        # The stock overlay is verified before replacement in the generated image tree.
        destination = image / 'usr/share/kodi/addons/pvr.iptvsimple'
        if destination.is_symlink() or not destination.resolve().is_relative_to(image):
            raise ValueError('Source-built addon destination outside image')
        shutil.rmtree(destination)
        for name, data in extracted.items():
            path = image / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        records = [built if record['addon'] == 'pvr.iptvsimple' else record for record in records]
        metadata_path.write_text(json.dumps(records, indent=2) + '\n')


def install_simple_skin(addons, home):
    stock = addons / 'skin.estuary'
    tree = ET.parse(stock / 'addon.xml')
    addon = tree.getroot()
    skin = addon.find("extension[@point='xbmc.gui.skin']")
    if addon.get('id') != stock.name or skin is None or not (stock / 'xml/Home.xml').is_file():
        raise ValueError('Missing Kodi Estuary base for E900 skin')
    addon.set('id', SIMPLE_SKIN)
    addon.set('name', 'E900 大字桌面')
    addon.set('version', SIMPLE_SKIN_VERSION)
    metadata = addon.find("extension[@point='xbmc.addon.metadata']")
    for tag in ('summary', 'description', 'disclaimer'):
        for node in metadata.findall(tag):
            metadata.remove(node)
    ET.SubElement(metadata, 'summary', lang='zh_CN').text = '大字电视入口和 Jellyfin 电影剧集海报'
    ET.SubElement(metadata, 'summary', lang='en_GB').text = 'Large TV and Jellyfin tiles, based on Estuary'
    assets = metadata.find('assets')
    if assets is not None:
        for node in assets.findall('screenshot'):
            assets.remove(node)
    simple_home = ET.parse(home).getroot()
    if simple_home.tag != 'window':
        raise ValueError('Invalid E900 Kodi home')
    full_home = ET.parse(stock / 'xml/Home.xml').getroot()
    menu = full_home.find(".//control[@id='9000']/content")
    if menu is None or menu.find('item') is None:
        raise ValueError('Missing Kodi Estuary home menu')
    shortcut = ET.Element('item')
    ET.SubElement(shortcut, 'label').text = '极简模式'
    ET.SubElement(shortcut, 'thumb').text = 'icons/sidemenu/livetv.png'
    ET.SubElement(shortcut, 'property', name='id').text = 'e900_simple_home'
    ET.SubElement(shortcut, 'onclick').text = 'Skin.SetBool(e900_full_home,false)'
    ET.SubElement(shortcut, 'onclick').text = 'ReloadSkin'
    menu.insert(list(menu).index(menu.find('item')) + 1, shortcut)

    # Resolve the mode before Kodi builds the window. Only the active home
    # creates list providers, and both layouts keep their own default control.
    selector = ET.Element('window')
    layouts = ET.Element('includes')
    artwork = ET.SubElement(layouts, 'variable', name='E900HomeArtwork')
    for art in ('poster', 'tvshow.poster', 'thumb'):
        item_art = f'ListItem.Art({art})'
        ET.SubElement(artwork, 'value', condition=f'!String.IsEmpty({item_art})').text = f'$INFO[{item_art}]'
    ET.SubElement(artwork, 'value').text = 'DefaultVideo.png'
    for name, layout, condition in (
            ('E900SimpleHome', simple_home, '!Skin.HasSetting(e900_full_home)'),
            ('E900FullHome', full_home, 'Skin.HasSetting(e900_full_home)')):
        ET.SubElement(selector, 'include', condition=condition).text = name
        ET.SubElement(layouts, 'include', name=name).extend(layout)
    includes = ET.parse(stock / 'xml/Includes.xml')
    ET.SubElement(includes.getroot(), 'include', file='Includes_E900Home.xml')
    fonts = ET.parse(stock / 'xml/Font.xml')
    default = fonts.find("fontset[@id='Default']")
    arial = fonts.find("fontset[@id='Arial']")
    if default is None or arial is None:
        raise ValueError('Missing Kodi Estuary default or Arial fontset')
    # Kodi can load Default when switching skins on an existing profile.
    # Use the same Unicode faces for the Chinese labels in either fontset.
    default[:] = deepcopy(list(arial))
    seek_bar = ET.parse(stock / 'xml/DialogSeekBar.xml')
    fades = seek_bar.findall("./controls/control[@type='group']/control[@type='image'][texture='frame/osdfade.png']")
    if len(fades) != 1:
        raise ValueError('Missing unique Kodi Estuary seek bar background')
    # The window is scaled to the active calibration rectangle. Keep the fade
    # inside its bottom-aligned parent so it ends at the same calibrated edges.
    fade = fades[0]
    fade.find('left').text = '0'
    fade.find('width').text = '100%'
    fade.find('height').text = '100%'
    fullscreen_video = ET.parse(stock / 'xml/VideoFullScreen.xml')
    buffering = fullscreen_video.findall(
        "./controls/control[@type='group']/visible"
        "[.='Player.Caching + Integer.IsGreater(Player.CacheLevel,0)']"
    )
    if len(buffering) != 1:
        raise ValueError('Missing unique Kodi Estuary fullscreen buffering indicator')
    buffering[0].text += ' + !VideoPlayer.Content(LiveTV)'
    destination = addons / SIMPLE_SKIN
    shutil.copytree(stock, destination, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('screenshot-*.jpg'))
    tree.write(destination / 'addon.xml', encoding='utf-8', xml_declaration=True)
    fonts.write(destination / 'xml/Font.xml', encoding='utf-8', xml_declaration=True)
    seek_bar.write(destination / 'xml/DialogSeekBar.xml', encoding='utf-8', xml_declaration=True)
    fullscreen_video.write(destination / 'xml/VideoFullScreen.xml', encoding='utf-8',
                           xml_declaration=True)
    includes.write(destination / 'xml/Includes.xml', encoding='utf-8', xml_declaration=True)
    ET.ElementTree(layouts).write(destination / 'xml/Includes_E900Home.xml',
                                  encoding='utf-8', xml_declaration=True)
    ET.ElementTree(selector).write(destination / 'xml/Home.xml', encoding='utf-8', xml_declaration=True)
    return destination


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
    files.update(iptv_overlay(port))
    files[SIMPLE_HOME] = (Path(port) / 'config/e900-kodi-home.xml').read_bytes()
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
    install_simple_skin(image / 'usr/share/kodi/addons', image / SIMPLE_HOME)
    for ident in (ADDON, SIMPLE_SKIN):
        entries = [n for n in tree.getroot().findall('addon') if n.text == ident]
        if not entries:
            ET.SubElement(tree.getroot(), 'addon').text = ident
        elif len(entries) != 1:
            raise ValueError('Duplicate Kodi addon manifest entry: ' + ident)
    prepare_iptv(image, tree)
    tree.write(manifest, encoding='utf-8', xml_declaration=True)
    default_tree.write(defaults, encoding='utf-8', xml_declaration=True)
    print('Chinese defaults, E900 living-room skin and IPTV dependencies bundled')


if __name__ == '__main__':
    prepare(sys.argv[1])
