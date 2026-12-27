#!/usr/bin/env python3
"""Exercise offline language image installation and real localized pairing prompts."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import types
from urllib.parse import parse_qs, urlsplit
import xml.etree.ElementTree as ET
import zipfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent / 'coreelec-audit'))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


language = load('chinese_image_test', PORT / 'scripts/language-image.py')
installer = load('chinese_installer_test', PORT / 'scripts/install-patches.py')
assert language.REGIONAL_DEFAULTS == {
    'locale.language': 'resource.language.zh_cn',
    'lookandfeel.font': 'Arial',
    'lookandfeel.skin': 'skin.e900.simple',
    'lookandfeel.startupaction': '1',
    'videoplayer.adjustrefreshrate': '2',
    'locale.country': 'Beijing (12h)',
    'locale.timezonecountry': 'China',
    'locale.timezone': 'Asia/Shanghai',
}


def catalog(path):
    # Inspect only the simple messages added by this patch (no plural entries).
    text = path.read_text()
    messages = {}
    for block in text.split('\n\n'):
        match = re.search(r'msgctxt "#(\d+)"\nmsgid (".*")\nmsgstr (".*")', block)
        if match:
            messages[int(match[1])] = (json.loads(match[2]), json.loads(match[3]))
    return messages


with tempfile.TemporaryDirectory(prefix='e900-chinese-') as tmp:
    root = Path(tmp)
    files = language.overlay(PORT)
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    font = root / 'usr/share/kodi/media/Fonts/arial.ttf'
    font.parent.mkdir(parents=True)
    # Image wiring fixture only; actual pinned Kodi arial CJK coverage audited separately.
    font.write_bytes(bytes(2048))
    manifest = root / 'usr/share/kodi/system/addon-manifest.xml'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('<addons><addon>resource.language.en_gb</addon><addon>service.coreelec.settings</addon></addons>')
    stock = root / 'usr/share/kodi/addons/skin.estuary'
    (stock / 'xml').mkdir(parents=True)
    stock_home = '<window><defaultcontrol>9000</defaultcontrol><controls><control id="9000">' \
                 '<content><item><label>Movies</label></item></content></control></controls></window>'
    (stock / 'xml/Home.xml').write_text(stock_home)
    (stock / 'xml/Includes.xml').write_text('<includes />')
    (stock / 'xml/Font.xml').write_text('<fonts><fontset id="Default" /><fontset id="Arial">'
                                       '<font><filename>arial.ttf</filename></font></fontset></fonts>')
    stock_seek_bar = ('<window><controls><control type="group"><bottom>0</bottom><height>190</height>'
                      '<control type="image"><left>-40</left><width>120%</width><height>200</height>'
                      '<texture flipy="true">frame/osdfade.png</texture></control>'
                      '</control></controls></window>')
    (stock / 'xml/DialogSeekBar.xml').write_text(stock_seek_bar)
    stock_fullscreen = ('<window><controls><control type="group" id="1">'
                        '<visible>Player.Caching + Integer.IsGreater(Player.CacheLevel,0)</visible>'
                        '</control></controls></window>')
    (stock / 'xml/VideoFullScreen.xml').write_text(stock_fullscreen)
    (stock / 'addon.xml').write_text('<addon id="skin.estuary"><extension point="xbmc.gui.skin" />'
                                    '<extension point="xbmc.addon.metadata" /></addon>')
    defaults = root / 'usr/share/kodi/config/guisettings.xml'
    defaults.parent.mkdir(parents=True)
    defaults.write_text('<settings version="2"><general><settinglevel>2</settinglevel></general>'
                        '<setting id="locale.language" default="true">resource.language.en_gb</setting></settings>')
    user = root / 'storage/.kodi/userdata/guisettings.xml'
    user.parent.mkdir(parents=True)
    user.write_text('<settings><setting id="locale.language">resource.language.de_de</setting></settings>')
    user_before = user.read_bytes()
    language.prepare(root)
    once = manifest.read_bytes()
    defaults_once = defaults.read_bytes()
    language.prepare(root)
    assert manifest.read_bytes() == once
    assert defaults.read_bytes() == defaults_once
    assert user.read_bytes() == user_before
    tree = ET.parse(defaults)
    assert tree.findtext('general/settinglevel') == '2'
    for ident, value in language.REGIONAL_DEFAULTS.items():
        entries = tree.getroot().findall("setting[@id='" + ident + "']")
        assert len(entries) == 1 and entries[0].text == value and 'default' not in entries[0].attrib
    timezone = root / 'usr/lib/systemd/system/tz-data.service.d/20-e900-region.conf'
    assert timezone.read_text() == '[Service]\nEnvironment=TIMEZONE=Asia/Shanghai\n'
    assert [n.text for n in ET.parse(manifest).getroot()] == [
        'resource.language.en_gb', 'service.coreelec.settings', 'resource.language.zh_cn',
        'skin.e900.simple', *[p['addon'] for p in language.IPTV_PACKAGES]]
    skin = stock.with_name(language.SIMPLE_SKIN)
    assert ET.parse(skin / 'addon.xml').getroot().get('id') == language.SIMPLE_SKIN
    assert (stock / 'xml/Home.xml').read_text() == stock_home
    assert (stock / 'xml/DialogSeekBar.xml').read_text() == stock_seek_bar
    assert (stock / 'xml/VideoFullScreen.xml').read_text() == stock_fullscreen
    fullscreen = ET.parse(skin / 'xml/VideoFullScreen.xml')
    assert fullscreen.findtext('controls/control/visible') == (
        'Player.Caching + Integer.IsGreater(Player.CacheLevel,0) + !VideoPlayer.Content(LiveTV)')
    seek_group = ET.parse(skin / 'xml/DialogSeekBar.xml').find('./controls/control')
    assert [seek_group.findtext(tag) for tag in ('bottom', 'height')] == ['0', '190']
    fade = seek_group.find("control[@type='image']")
    assert [fade.findtext(tag) for tag in ('left', 'width', 'height')] == ['0', '100%', '100%']
    assert fade.find('texture').get('flipy') == 'true'
    assert ET.parse(skin / 'xml/Font.xml').findtext("fontset[@id='Default']/font/filename") == 'arial.ttf'
    selector = ET.parse(skin / 'xml/Home.xml')
    assert [(n.text, n.get('condition')) for n in selector.findall('include')] == [
        ('E900SimpleHome', '!Skin.HasSetting(e900_full_home)'),
        ('E900FullHome', 'Skin.HasSetting(e900_full_home)')]
    assert len(ET.parse(skin / 'xml/Includes.xml').findall("include[@file='Includes_E900Home.xml']")) == 1
    layouts = ET.parse(skin / 'xml/Includes_E900Home.xml')
    home = layouts.find("include[@name='E900SimpleHome']")
    full = layouts.find("include[@name='E900FullHome']")
    assert full.findtext('defaultcontrol') == '9000'
    full_items = full.findall(".//control[@id='9000']/content/item")
    assert [n.findtext('label') for n in full_items] == ['Movies', '极简模式']
    assert [n.text for n in full_items[1].findall('onclick')] == [
        'Skin.SetBool(e900_full_home,false)', 'ReloadSkin']
    assert [n.text for n in home.findall("controls/control[@id='50']/onclick")] == [
        'Skin.SetBool(e900_full_home,true)', 'ReloadSkin']
    assert home.findtext("controls/control[@id='40']/onright") == '50'
    assert home.findtext('defaultcontrol') == '10'
    assert home.findtext("controls/control[@id='10']/onclick") == 'Action(PlayPvrTV)'
    content = home.find("controls/control[@id='20']/content")
    plugin = urlsplit(content.text)
    assert plugin.netloc == 'plugin.video.jellycon'
    options = parse_qs(plugin.query)
    items = urlsplit(options['url'][0])
    assert options['mode'] == ['GET_CONTENT'] and items.path == '/Users/{userid}/Items'
    assert options['media_type'] == ['mixed']
    query = parse_qs(items.query)
    assert query['IncludeItemTypes'] == ['Movie,Series']
    assert query['Recursive'] == ['True']
    assert 'IsNotFolder' not in ','.join(query.get('Filters', []))
    assert query['Limit'] == [content.get('limit')]
    assert content.get('target') == 'videos'
    tiles = home.find("controls/control[@id='20']")
    enabled = tiles.findtext('visible')
    empty = '!Integer.IsGreater(Container(20).NumItems,0)'
    updating = 'Container(20).IsUpdating'
    status_group = home.find("controls/control[@type='group'][control]")
    assert [status_group.findtext(k) for k in ('left', 'top')] == [
        tiles.findtext(k) for k in ('left', 'top')]
    status = {int(node.get('id')): node for node in status_group.findall('control')}
    assert all(node.get('type') == 'label' and node.find('animation') is None
               for node in status.values())
    assert status[60].findtext('label') == '正在加载 Jellyfin 影视…'
    assert status[61].findtext('label').startswith('暂无电影或剧集')
    assert status[62].findtext('label') == '请通过「全部影视」安装或启用 JellyCon'
    assert [status[i].findtext('visible') for i in (60, 61, 62)] == [
        f'{enabled} + {empty} + {updating}',
        f'{enabled} + {empty} + !{updating}',
        f'!{enabled}',
    ]
    assert home.findtext("controls/control[@id='30']/onclick[@condition='!System.AddonIsEnabled(plugin.video.jellycon)']") == 'ActivateWindow(AddonBrowser)'
    focus_background = next(control for control in tiles.findall('focusedlayout/control')
                            if control.find("texture[@colordiffuse='FF177169']") is not None)
    assert focus_background.findtext('visible') == 'Control.HasFocus(20)'
    assert (tiles.find('itemlayout/control/texture').get('colordiffuse') ==
            tiles.find('focusedlayout/control/texture').get('colordiffuse') ==
            home.find("controls/control[@id='10']/texturenofocus").get('colordiffuse'))
    artwork = layouts.findall("variable[@name='E900HomeArtwork']/value")
    assert [value.text for value in artwork] == [
        '$INFO[ListItem.Art(poster)]', '$INFO[ListItem.Art(tvshow.poster)]',
        '$INFO[ListItem.Art(thumb)]', 'DefaultVideo.png',
    ]
    assert all(value.get('condition') == f'!String.IsEmpty({value.text[6:-1]})' for value in artwork[:-1])
    for layout_name in ('itemlayout', 'focusedlayout'):
        textures = home.findall(f"controls/control[@id='20']/{layout_name}/control/texture")
        assert any(texture.text == '$VAR[E900HomeArtwork]' for texture in textures)
    # The same final-image hook must register the whole native IPTV closure,
    # reject a damaged binary, and recover idempotently after restoration.
    iptv_ids = {p['addon'] for p in language.IPTV_PACKAGES}
    installed_ids = [n.text for n in ET.parse(manifest).getroot()]
    assert all(installed_ids.count(ident) == 1 for ident in iptv_ids)
    for package in language.IPTV_PACKAGES:
        addon_path = root / 'usr/share/kodi/addons' / package['addon']
        addon = ET.parse(addon_path / 'addon.xml').getroot()
        assert addon.get('version') == package['version']
        for dep in addon.findall('requires/import'):
            assert dep.get('addon').startswith('kodi.') or dep.get('addon') in iptv_ids
        library = next(n.get('library_linux') for n in addon.findall('extension') if n.get('library_linux'))
        binary = addon_path / library
        original = binary.read_bytes()
        binary.write_bytes(original[:64])
        try:
            language.prepare(root)
        except ValueError as error:
            assert 'Modified IPTV image resource' in str(error)
        else:
            raise AssertionError('Accepted damaged bundled IPTV library')
        binary.write_bytes(original)
        inventory = root / 'usr/share/e900/iptv-addons.json'
        saved_inventory = inventory.read_bytes()
        records = json.loads(saved_inventory)
        record = next(item for item in records if item['addon'] == package['addon'])
        del record['files'][binary.relative_to(root).as_posix()]
        inventory.write_text(json.dumps(records))
        binary.unlink()
        try:
            language.prepare(root)
        except ValueError as error:
            assert 'Missing IPTV entry library in image inventory' in str(error)
        else:
            raise AssertionError('Accepted omission of the bundled IPTV entry library')
        finally:
            binary.write_bytes(original)
            inventory.write_bytes(saved_inventory)
    language.prepare(root)
    assert manifest.read_bytes() == once
    assert defaults.read_bytes() == defaults_once and user.read_bytes() == user_before
    assert not (root / 'storage/iptv').exists(), 'User-specific channels must not enter firmware'
    print('PASS: all four official ARM32 IPTV addons registered once; corrupt binary rejected; no household playlist or profile overwrite')
    stock_pvr = root / 'usr/share/kodi/addons/pvr.iptvsimple'
    old_addon = (stock_pvr / 'addon.xml').read_bytes()
    pvr_tree = ET.fromstring(old_addon)
    pvr_tree.set('version', '21.11.1.1')
    library = next(n.get('library_linux') for n in pvr_tree.findall('extension') if n.get('library_linux'))
    built = root / 'pvr.iptvsimple-21.11.1.1.zip'
    with zipfile.ZipFile(built, 'w') as z:
        z.writestr('pvr.iptvsimple/addon.xml', ET.tostring(pvr_tree))
        z.writestr('pvr.iptvsimple/' + library, (stock_pvr / library).read_bytes())
    try:
        os.environ['E900_BUILT_IPTV_SIMPLE'] = str(built)
        language.prepare(root)
        inventory = root / 'usr/share/e900/iptv-addons.json'
        source_inventory = inventory.read_bytes()
        upgraded = next(r for r in json.loads(source_inventory) if r['addon'] == 'pvr.iptvsimple')
        assert upgraded['version'] == '21.11.1.1'
        assert upgraded['sha256'] == hashlib.sha256(built.read_bytes()).hexdigest()
        assert not (stock_pvr / 'resources').exists()
        assert manifest.read_bytes() == once and user.read_bytes() == user_before
        language.prepare(root)
        assert inventory.read_bytes() == source_inventory
    finally:
        os.environ.pop('E900_BUILT_IPTV_SIMPLE', None)
    print('PASS: source-built ARM addon replaces stock in the generated image and retains manifest provenance')
    resource = root / 'usr/share/kodi/addons/resource.language.zh_cn/resources/strings.po'
    resource.write_text('damaged')
    try:
        language.prepare(root)
    except ValueError:
        pass
    else:
        raise AssertionError('Accepted damaged language resources')

    rows = json.loads((PORT / 'tests/source-fixtures.json').read_text())
    source = root / 'settings'
    for row in rows:
        if row['repo'] != 'CoreELEC/service.coreelec.settings':
            continue
        data = (AUDIT / 'sources' / row['path'].replace('/', '__')).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        path = source / row['path']
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    subprocess.run(['git', 'apply', str(PORT / 'patches/settings/0001-bluetooth-localized-prompts.patch')],
                   cwd=source, check=True)
    wizard_patch = 'settings/0002-wizard-offline-chinese.patch'
    assert wizard_patch in installer.selected_patches('decoder')
    subprocess.run(['git', 'apply', str(PORT / 'patches' / wizard_patch)],
                   cwd=source, check=True)
    wizard_tree = ast.parse((source / 'src/resources/lib/oeWindows.py').read_text())
    wizard = next(n for n in ast.walk(wizard_tree)
                  if isinstance(n, ast.FunctionDef) and n.name == 'wizard_set_language')
    # Execute the real wizard callback: package presence alone did not expose it.
    for current, selection in [('English', 'Chinese (Simple) / 简体中文'),
                               ('Chinese (Simple)', 'Chinese (Simple) / 简体中文'),
                               ('unknown current language', None), ('English', 'English')]:
        writes, errors, seen = [], [], []
        def select(title, options, preselect):
            assert 'Chinese (Simple) / 简体中文' in options
            assert options[preselect] == ('Chinese (Simple) / 简体中文'
                                          if current == 'Chinese (Simple)' else 'English')
            seen.append(options)
            return options.index(selection) if selection is not None else -1
        env = dict(xbmc=types.SimpleNamespace(getLanguage=lambda: current),
                   xbmcDialog=types.SimpleNamespace(select=select))
        exec(compile(ast.fix_missing_locations(ast.Module(body=[wizard], type_ignores=[])),
                     '<actual-language-wizard>', 'exec'), env)
        oe = types.SimpleNamespace(_=str, LOGDEBUG=0,
                                   dbg_log=lambda *args: errors.append(args) if 'ERROR:' in str(args) else None,
                                   write_setting=lambda *args: writes.append(args))
        window = types.SimpleNamespace(oe=oe, wizWinTitle=1, buttons={1: {'id': 2}},
                                       getControl=lambda _: types.SimpleNamespace(setLabel=lambda _: None),
                                       wizard_set_language=lambda: None)
        for name in ['set_wizard_title', 'set_wizard_text', 'set_wizard_button_title',
                     'set_wizard_button_1', 'showButton', 'setFocusId']:
            setattr(window, name, lambda *args: None)
        oe.winOeMain = window
        env['wizard_set_language'](window)
        assert seen and not errors
        if selection is None:
            assert not writes and 'lang_str' not in env
        else:
            addon = 'resource.language.en_gb' if selection == 'English' else 'resource.language.zh_cn'
            assert env['lang_str'] == 'SetGUILanguage(' + addon + ')'
            assert writes == [('system', 'language', '' if selection == 'English' else addon)]
    english = catalog(source / 'language/resource.language.en_gb/strings.po')
    chinese = catalog(source / 'language/resource.language.zh_cn/strings.po')
    for ident in range(32600, 32619):
        en, zh = english[ident][1], chinese[ident][1]
        assert zh and zh != en
        assert re.findall(r'%\d*[su]', en) == re.findall(r'%\d*[su]', zh)
    module = ast.parse((source / 'src/resources/lib/modules/bluetooth.py').read_text())
    cls = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == 'bluetoothAgent')
    selected = []
    for method in cls.body:
        if isinstance(method, ast.FunctionDef) and method.name in ['RequestConfirmation', 'RequestPasskey']:
            method.decorator_list = []
            selected.append(method)
    agent_class = ast.ClassDef(name='Agent', bases=[], keywords=[], body=selected, decorator_list=[])
    program = ast.fix_missing_locations(ast.Module(body=[agent_class], type_ignores=[]))
    dialogs = []

    class Dialog:
        def yesno(self, title, text):
            dialogs.append((title, text))
            return 1

        def numeric(self, kind, title, default):
            dialogs.append((title, default))
            return '000123'

    env = dict(xbmcgui=types.SimpleNamespace(Dialog=Dialog), dbus=types.SimpleNamespace(UInt32=int))
    exec(compile(program, '<actual-pairing-methods>', 'exec'), env)
    agent = env['Agent']()
    agent.oe = types.SimpleNamespace(_=lambda ident: chinese[ident][1], LOGDEBUG=0, LOGERROR=1,
                                    dbg_log=lambda *a: None, input_request=False)
    agent.busy = lambda: None
    agent.RequestConfirmation('/device', 123)
    assert dialogs[-1][0] == '蓝牙' and '000123' in dialogs[-1][1]
    assert agent.RequestPasskey('/device') == 123
    assert '配对码' in dialogs[-1][0]
    xml = ET.parse(source / 'skins/Default/1080i/service-CoreELEC-Settings-getPasskey.xml')
    controls = [xml.find(f".//control[@id='{i}']") for i in [1701, 1702, 1703, 1704]]
    for before, after in zip(controls, controls[1:]):
        assert int(before.findtext('top')) + int(before.findtext('height')) <= int(after.findtext('top'))

    previous = dict(pins=installer.PINS, profile='decoder', patches=[])
    updated = dict(previous, patches=[dict(source='settings/0001-bluetooth-localized-prompts.patch', sha256='new')])
    assert installer.invalidated_packages(previous, updated) == ['CoreELEC-settings']
    # Older managed image hooks must upgrade without losing local-edit protection.
    repo = root / 'repo'
    (repo / 'scripts').mkdir(parents=True)
    upstream = (PORT.parent / 'scripts/image').read_text()
    upstream = upstream.replace(installer.HWDB_IMAGE_HOOK, '', 1).replace(installer.PREVIOUS_HWDB_IMAGE_HOOK, '', 1)
    assert hashlib.sha256(upstream.encode()).hexdigest() == installer.IMAGE_SCRIPT_SHA256
    old = upstream.replace('# Create squashfs file,', installer.PREVIOUS_HWDB_IMAGE_HOOK + '# Create squashfs file,', 1)
    (repo / 'scripts/image').write_text(old)
    fix = installer.image_build_fix(repo, True, dict(sha256=hashlib.sha256(old.encode()).hexdigest()))
    assert fix[1].count('scripts/e900-language-image.py') == 1
    assert fix[1].count('scripts/e900-prebuild-hwdb.py') == 1

print('PASS: offline Chinese resource/manifest; real first-run wizard Chinese selection, reselection, cancellation and English; localized passkeys and layout')
print('PASS: settings-only patch invalidation preserves kernel/toolchain; previous image hook upgrades cleanly')
print('PENDING: full image build and actual language-selection/font rendering on the box')
