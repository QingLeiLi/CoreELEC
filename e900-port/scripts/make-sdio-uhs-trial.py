#!/usr/bin/env python3
"""Make an offline E900 SDIO UHS trial DTB; never deploy or touch a device.

Use only with a kernel containing 0051/0052. Normal image stays non-UHS.
The input must be the current, complete source-built board, including its
wireless/TF/WOL changes. This does not generate a whole firmware image.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

PORT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('e900_trial_board',PORT/'scripts/validate-board.py')
board=importlib.util.module_from_spec(spec);spec.loader.exec_module(board)
MODES={'sdr25':(['SDR12','SDR25'],50000000),
       'sdr50':(['SDR12','SDR25','SDR50'],100000000),
       'sdr104':(['SDR12','SDR25','SDR50','SDR104'],200000000)}


def prepare(source,output,mode,frequency,dtc):
    source=Path(source).resolve();output=Path(output).resolve()
    if source==output or output.exists():
        raise ValueError('Keep the normal DTB; output must be a new path')
    board.validate(source)
    modes,maximum=MODES[mode]
    if not 25000000<=frequency<=maximum:
        raise ValueError('Clock outside this mode trial range')
    before=board.read_fdt(source.read_bytes())
    caps=['MMC_CAP_4_BIT_DATA','MMC_CAP_MMC_HIGHSPEED','MMC_CAP_SD_HIGHSPEED',
          'MMC_CAP_NONREMOVABLE','MMC_PM_KEEP_POWER','MMC_CAP_SDIO_IRQ']
    caps+=['MMC_CAP_UHS_'+value for value in modes]
    override='/ { sdio@d0070000 { max-frequency = <'+str(frequency)+'>; sdio { f_max = <'+str(frequency)+'>; caps = '+', '.join(json.dumps(c) for c in caps)+'; }; }; };\n'
    with tempfile.TemporaryDirectory(prefix='e900-uhs-dtb-') as temporary:
        root=Path(temporary);text=root/'trial.dts';candidate=root/'trial.dtb'
        subprocess.run([dtc,'-q','-I','dtb','-O','dts','-o',str(text),str(source)],check=True)
        with text.open('a') as stream:stream.write(override)
        subprocess.run([dtc,'-q','-I','dts','-O','dtb','-o',str(candidate),str(text)],check=True)
        data=candidate.read_bytes();after=board.read_fdt(data)
        expected={name:dict(props) for name,props in before.items()}
        encoded=frequency.to_bytes(4,'big')
        expected['/sdio@d0070000']['max-frequency']=encoded
        expected['/sdio@d0070000/sdio']['f_max']=encoded
        expected['/sdio@d0070000/sdio']['caps']=b'\0'.join(c.encode() for c in caps)+b'\0'
        if after!=expected:
            raise ValueError('Unexpected DT changes outside the SDIO mode/clock')
        output.write_bytes(data)
    output.with_suffix(output.suffix+'.json').write_text(json.dumps(dict(schema=1,
        status='experimental-not-hardware-validated',mode=mode,frequency=frequency,
        required_kernel_patches=['0051','0052'],source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        output_sha256=hashlib.sha256(data).hexdigest(),deployment_performed=False),indent=2)+'\n')
    print('Prepared offline UHS trial:',output,mode,frequency,'Hz; not deployed')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--mode',choices=MODES,required=True)
    parser.add_argument('--frequency',type=int,required=True)
    parser.add_argument('--dtc',default=shutil.which('dtc'))
    args=parser.parse_args()
    if not args.dtc:parser.error('Specify the built host tool with --dtc')
    prepare(args.source,args.output,args.mode,args.frequency,args.dtc)
