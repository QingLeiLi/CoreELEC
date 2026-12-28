#!/usr/bin/env python3
"""Reject mixed-run, altered and incomplete AML inputs without invoking a device."""
import importlib.util
import json
from pathlib import Path
import tempfile

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
spec = importlib.util.spec_from_file_location('aml_inputs', SCRIPTS/'aml-inputs.py')
inputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inputs)
spec = importlib.util.spec_from_file_location('aml_workspace', SCRIPTS/'prepare-aml-workspace.py')
workspace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workspace)


def rejected(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError('Invalid input was accepted')


with tempfile.TemporaryDirectory(prefix='e900-aml-inputs-') as temporary:
    root = Path(temporary).resolve()
    files = {}
    for role in inputs.ROLES:
        path = root/role
        path.write_bytes(('synthetic '+role).encode())
        files[role] = path
    provenance = root/'provenance.json'
    source = dict(commit='a'*40, run=123, files={p.name: dict(
        bytes=p.stat().st_size, sha256=inputs.digest(p)) for p in files.values()})
    provenance.write_text(json.dumps(source))
    metadata = root/'usb.json'
    usb = dict(schema=2, run_id='123', sha256='b'*64, build_filename='test',
               board=dict(board='gxlx2_p291_1g_e900v21c', sha256=inputs.digest(files['board.dtb'])),
               fat_readback={name: inputs.digest(files[role]) for role, name in inputs.ROLES.items()})
    metadata.write_text(json.dumps(usb))
    manifest = root/'inputs.json'
    report = inputs.create(manifest, provenance, metadata, files)
    actual, selected = inputs.load(manifest)
    assert actual == report and selected == files
    # Existing manifests cannot be overwritten and source identities cannot mix.
    rejected(lambda: inputs.create(manifest, provenance, metadata, files))
    usb['run_id'] = '124'
    metadata.write_text(json.dumps(usb))
    rejected(lambda: inputs.create(root/'mixed.json', provenance, metadata, files))
    assert not (root/'mixed.json').exists()
    usb['run_id'] = '123'
    usb['port_source_commit'] = 'b'*40
    metadata.write_text(json.dumps(usb))
    rejected(lambda: inputs.create(root/'mixed-commit.json', provenance, metadata, files))
    assert not (root/'mixed-commit.json').exists()
    usb['port_source_commit'] = source['commit']
    metadata.write_text(json.dumps(usb))
    assert inputs.create(root/'matched-commit.json', provenance, metadata, files)['source']['commit'] == source['commit']
    files['board.dtb'].write_bytes(b'runtime override')
    rejected(lambda: inputs.load(manifest))
    rejected(lambda: inputs.create(root/'override.json', provenance, metadata, files))
    files['board.dtb'].write_bytes(b'synthetic board.dtb')
    incomplete = dict(report, files={k:v for k,v in report['files'].items() if k != 'SYSTEM'})
    manifest.write_text(json.dumps(incomplete))
    rejected(lambda: inputs.load(manifest))
    manifest.write_text(json.dumps(report))
    rejected(lambda: workspace.prepare('unused', 'unused', root, root/'out', None, manifest))
    assert not (root/'out').exists()
    image = root/'usb.img.gz'
    image.write_bytes(b'synthetic USB artifact')
    usb['sha256'] = inputs.digest(image)
    metadata.write_text(json.dumps(usb))
    cached = root/'cached.json'
    report = inputs.create(cached, provenance, metadata, files)
    inputs.validate_cached(cached, image, usb)
    image.write_bytes(b'wrong artifact under the original filename')
    rejected(lambda: inputs.validate_cached(cached, image, usb))
    image.write_bytes(b'synthetic USB artifact')
    files['SYSTEM'].write_bytes(b'wrong but self-consistent cached payload')
    report['files']['SYSTEM'].update(bytes=files['SYSTEM'].stat().st_size,
                                     sha256=inputs.digest(files['SYSTEM']))
    cached.write_text(json.dumps(report))
    inputs.load(cached)
    rejected(lambda: inputs.validate_cached(cached, image, usb))
print('PASS: matching AML inputs, run/digest/DTB/role guards and legacy override exclusion')
print('PASS: AML cache reuse rejects a changed USB image or self-consistent mismatched FAT payload')
print('PENDING: internal eMMC integration, final AML and physical flash validation')
