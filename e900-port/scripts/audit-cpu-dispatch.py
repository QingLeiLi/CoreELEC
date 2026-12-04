#!/usr/bin/env python3
"""Inventory pinned full sources + effective E900 patches; never infer hardware support."""
import argparse, collections, hashlib, importlib.util, json, pathlib, re, subprocess, tarfile, tempfile, gzip
P=pathlib.Path(__file__).resolve().parents[1]
TOKEN=re.compile(r'\b(?:__)?(?:AM_)?MESON_CPU_\w+|\b(?:meson_vpp_has_g12a_layout|meson_di_capability_id|di_get_capability_id|e900_di_cpu_after_eq|get_cpu_type|get_cpu_major_id|get_meson_cpu_version|cpu_after_eq|cpu_after|cpu_before|is_meson_\w+)\b')
def strip_comments(s):
 # Keep newlines and offsets so the inventory points to effective source lines.
 return re.sub(r'/\*.*?\*/|//[^\n]*',lambda m:''.join('\n' if c=='\n' else ' ' for c in m[0]),s,flags=re.S)
def inventory(package,path,s):
 clean=strip_comments(s);lines=clean.splitlines();original=s.splitlines();rows=[]
 for i,line in enumerate(lines):
  if not TOKEN.search(line):continue
  lo=max(0,i-2);hi=min(len(lines),i+4);context='\n'.join(lines[lo:hi])
  kind=('definition' if re.match(r'\s*#\s*define',line) else 'numeric-order' if ('cpu_after_eq' in line or re.search(r'(?<![-<>])[<>]=?(?![<>=])',line)) else 'identity/table/other')
  rows.append(dict(package=package,path=path,line=i+1,kind=kind,text=original[i].strip(),context='\n'.join(original[lo:hi]),nearby_gxlx2_guard='is_meson_gxlx2_cpu' in context or 'AM_MESON_CPU_MAJOR_ID_GXLX2' in context,domain_policy=any(n in line for n in ['e900_di_cpu_after_eq','meson_vpp_has_g12a_layout','meson_di_capability_id','di_get_capability_id'])))
 return rows
def tree(path,revision):
 obj=json.loads(path.read_text());assert obj['sha']==revision and not obj.get('truncated'),path
 return {r['path']:r for r in obj['tree'] if r['type']=='blob' and r.get('mode')!='120000' and r['path'].endswith(('.c','.h'))}
def verify(data,row):
 assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==row['sha'],row['path']
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 for name in ['kernel-archive','kernel-tree','media-root','media-tree','fixtures','output']:ap.add_argument('--'+name,type=pathlib.Path,required=True)
 args=ap.parse_args();pins=json.loads((P/'pins.json').read_text())
 kt=tree(args.kernel_tree,pins['linux']);mt=tree(args.media_tree,pins['media_modules'])
 coverage={};out=[]
 with tempfile.TemporaryDirectory(prefix='e900-cpu-dispatch-') as td:
  root=pathlib.Path(td);kernel=root/'kernel';media=root/'media';kernel.mkdir();media.mkdir()
  seen=set();selected={}
  with tarfile.open(args.kernel_archive,'r|gz') as tar:
   for member in tar:
    if not member.isfile() or '/' not in member.name:continue
    path=member.name.split('/',1)[1]
    if path not in kt:continue
    data=tar.extractfile(member).read();verify(data,kt[path]);seen.add(path)
    if TOKEN.search(data.decode(errors='replace')):selected[path]=data
  assert seen==set(kt),('incomplete kernel archive',len(seen),len(kt))
  coverage['kernel']=dict(revision=pins['linux'],verified_c_headers=len(seen),candidate_files=len(selected),source='complete archive, every regular C/header Git blob checked; symlink aliases excluded')
  for path,data in selected.items():
   p=kernel/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  # Include pinned patch targets without CPU tokens (DTS/assembly/diagnostic dependencies).
  for row in json.loads((P/'tests/source-fixtures.json').read_text()):
   if row['repo']!='CoreELEC/linux-amlogic' or row['path']=='firmware/video_ucode.bin':continue
   data=(args.fixtures/'sources'/row['path'].replace('/','__')).read_bytes();assert hashlib.sha256(data).hexdigest()==row['sha256']
   p=kernel/row['path'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  for path,row in mt.items():
   data=(args.media_root/path).read_bytes();verify(data,row)
   p=media/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  coverage['media']=dict(revision=pins['media_modules'],verified_c_headers=len(mt),source='complete tree, every C/header Git blob checked')
  spec=importlib.util.spec_from_file_location('installer',P/'scripts/install-patches.py');installer=importlib.util.module_from_spec(spec);spec.loader.exec_module(installer)
  for package,directory in [('linux',kernel),('media',media)]:
   for patch in sorted((P/'patches'/package).glob('*.patch')):
    data=installer.patch_content(package+'/'+patch.name);temp=root/'apply.patch';temp.write_bytes(data)
    subprocess.run(['git','apply',str(temp)],cwd=directory,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   for p in sorted(directory.rglob('*')):
    if p.suffix in {'.c','.h'}:out.extend(inventory('kernel' if package=='linux' else 'media',p.relative_to(directory).as_posix(),p.read_text(errors='replace')))
  # Full builds include optional VDIN and early diagnostics in this maximal inventory.
  result=dict(schema=1,scope='all pinned kernel and external media C/headers; all E900 source patches including optional diagnostics',coverage=coverage,counts=dict(total=len(out),by_package=dict(collections.Counter(r['package'] for r in out)),by_kind=dict(collections.Counter(r['kind'] for r in out))),rows=out)
  result['effective_patches_sha256']={str(q.relative_to(P)):hashlib.sha256(q.read_bytes()).hexdigest() for pkg in ['linux','media'] for q in sorted((P/'patches'/pkg).glob('*.patch'))}
  args.output.parent.mkdir(parents=True,exist_ok=True)
  data=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode()
  if args.output.suffix=='.gz':args.output.write_bytes(gzip.compress(data,mtime=0))
  else:args.output.write_bytes(data)
  print(json.dumps({k:v for k,v in result.items() if k!='rows'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
