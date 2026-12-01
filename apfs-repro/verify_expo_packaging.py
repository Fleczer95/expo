"""Run the actual packaging tail without invoking Xcode or touching app installs.
Usage: python3 verify_expo_packaging.py SCRIPT [REAL_BUILD_PRODUCTS]
"""
import ctypes, hashlib, json, os, pathlib, stat, struct, subprocess, sys, tempfile
P=pathlib.Path
class Attr(ctypes.Structure):
    _fields_=[('count',ctypes.c_ushort),('reserved',ctypes.c_ushort),('common',ctypes.c_uint),('vol',ctypes.c_uint),('dir',ctypes.c_uint),('file',ctypes.c_uint),('fork',ctypes.c_uint)]
lib=ctypes.CDLL(None,use_errno=True)
def attr(p,mask,fmt):
    a=Attr(5,0,0x80000000,0,0,0,mask);b=ctypes.create_string_buffer(256)
    if lib.getattrlist(os.fsencode(p),ctypes.byref(a),b,len(b),0x20):raise OSError(ctypes.get_errno(),str(p))
    if not struct.unpack_from('=6I',b.raw)[5]&mask:raise RuntimeError('unsupported attribute')
    return struct.unpack_from('='+fmt,b.raw,24)[0]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest(root):
    out={}
    for p in root.rglob('*'):
        s=p.lstat();rel=str(p.relative_to(root))
        if p.is_symlink():out[rel]=['link',os.readlink(p)]
        elif p.is_file():out[rel]=['file',digest(p),stat.S_IMODE(s.st_mode),s.st_mtime_ns]
    return out
require_clones = "--require-clones" in sys.argv
if require_clones: sys.argv.remove("--require-clones")
script=P(sys.argv[1]).resolve();text=script.read_text()
tail=text.split('  local product_path=',1)[1].split('\n}\n',1)[0]
body='  local product_path='+tail
with tempfile.TemporaryDirectory(prefix='expo packaging ') as tmp:
    root=P(tmp);products=root/'products';out=root/'output';package=root/'package';derived=root/'derived'
    public=package/'Sources/ExpoModulesJSI-Cxx/include/Public';public.mkdir(parents=True)
    (public/'NativeState.h').write_text('// public header\n')
    results=[]
    for platform in ['iphonesimulator','macosx']:
        builddir='Release' if platform=='macosx' else 'Release-iphonesimulator'
        product=products/builddir;framework=product/'PackageFrameworks/ExpoModulesJSI.framework'
        content=framework/'Versions/A' if platform=='macosx' else framework
        content.mkdir(parents=True)
        (content/'ExpoModulesJSI').write_bytes(os.urandom(2*1024*1024));(content/'ExpoModulesJSI').chmod(0o755)
        if platform=='macosx':
            (framework/'Versions/Current').symlink_to('A');(framework/'ExpoModulesJSI').symlink_to('Versions/Current/ExpoModulesJSI')
        dsym=product/'ExpoModulesJSI.framework.dSYM/Contents/Resources/DWARF';dsym.mkdir(parents=True)
        (dsym/'ExpoModulesJSI').write_bytes(os.urandom(4*1024*1024))
        modules=product/'ExpoModulesJSI.swiftmodule';modules.mkdir()
        (modules/'arm64.swiftmodule').write_bytes(os.urandom(1024*1024))
        (modules/'arm64.swiftinterface').write_text('public struct Keep {}\n')
        (modules/'arm64.private.swiftinterface').write_text('private interface\n')
        (modules/'Project').mkdir();(modules/'Project/file').write_text('not shipped')
        maps=derived/'Build/Intermediates.noindex'/('GeneratedModuleMaps' if platform=='macosx' else 'GeneratedModuleMaps-'+platform)
        maps.mkdir(parents=True);(maps/'ExpoModulesJSI-Swift.h').write_text('// generated\n')
        if len(sys.argv)>2 and platform=='iphonesimulator':
            # Replace only the isolated fixture with clone copies of real build products.
            import shutil
            for name in ['PackageFrameworks','ExpoModulesJSI.framework.dSYM','ExpoModulesJSI.swiftmodule']:
                src=P(sys.argv[2])/name;dst=product/name
                if src.exists():
                    shutil.rmtree(dst)
                    subprocess.run(['/bin/cp','-ac',str(src),str(dst)],check=True)
        before=manifest(product)
        env=dict(os.environ,BUILD_PRODUCTS_PATH=str(products),PACKAGE_NAME='ExpoModulesJSI',XCFRAMEWORK_PATH=str(out),DERIVED_DATA_PATH=str(derived),PACKAGE_DIR=str(package),current_hash='version-one',platform=platform,build_dir_name=builddir,slice_id=platform)
        harness='set -euo pipefail\npackage_slice() {\n'+body+'\n}\npackage_slice\n'
        subprocess.run(['/bin/bash','-c',harness],env=env,check=True)
        destination=out/platform;total=0;clones=0;files=0
        for source,target in [(framework,destination/framework.name),(product/'ExpoModulesJSI.framework.dSYM',destination/'ExpoModulesJSI.framework.dSYM')]:
            for f in source.rglob('*'):
                if f.is_symlink():assert os.readlink(f)==os.readlink(target/f.relative_to(source));continue
                if not f.is_file():continue
                t=target/f.relative_to(source)
                assert digest(f)==digest(t)
                assert stat.S_IMODE(f.stat().st_mode)==stat.S_IMODE(t.stat().st_mode)
                assert f.stat().st_mtime_ns==t.stat().st_mtime_ns
                assert f.stat().st_ino!=t.stat().st_ino
                total+=attr(t,8,'q');clones+=int(attr(f,0x100,'Q')==attr(t,0x100,'Q'));files+=1
        module_target=destination/'ExpoModulesJSI.framework'/('Versions/A/Modules' if platform=='macosx' else 'Modules')/'ExpoModulesJSI.swiftmodule'
        module_private=0;module_files=0;module_clones=0
        for f in modules.iterdir():
            if not f.is_file() or f.name.endswith(('.private.swiftinterface','.package.swiftinterface','.swiftinterface')):continue
            t=module_target/f.name
            assert digest(f)==digest(t) and f.stat().st_ino!=t.stat().st_ino
            module_private+=attr(t,8,'q');module_files+=1
            module_clones+=int(attr(f,0x100,'Q')==attr(t,0x100,'Q'))
        assert not (module_target/'Project').exists()
        assert not list(module_target.glob('*.private.swiftinterface'))
        results.append({'platform':platform,'private_framework_and_dsym':total,'private_modules':module_private,'module_files':module_files,'module_clone_ids':module_clones,'files':files,'matching_clone_ids':clones})
        targetbinary=destination/'ExpoModulesJSI.framework'/('Versions/A/ExpoModulesJSI' if platform=='macosx' else 'ExpoModulesJSI')
        with targetbinary.open('r+b') as f:f.write(b'changed')
        assert manifest(product)==before
        (destination/'obsolete').write_text('old version')
        env['current_hash']='version-two';subprocess.run(['/bin/bash','-c',harness],env=env,check=True)
        assert not (destination/'obsolete').exists()
        assert (destination/'.build-hash').read_text().strip()=='version-two'
        # Failure must retain the previously complete slice and its version marker.
        saved=manifest(destination);env['current_hash']='version-three'
        modules.rename(product/'removed-modules')
        failed=subprocess.run(['/bin/bash','-c',harness],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        assert failed.returncode!=0 and manifest(destination)==saved
        (product/'removed-modules').rename(modules)
        subprocess.run(['/bin/bash','-c',harness],env=env,check=True)
        assert (destination/'.build-hash').read_text().strip()=='version-three'
    print(json.dumps(results,indent=2))
    if require_clones:
        assert all(r['private_framework_and_dsym']==0 and r['matching_clone_ids']==r['files'] and r['private_modules']==0 and r['module_clone_ids']==r['module_files'] for r in results)
