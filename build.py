"""Build into a disposable directory, never into a user's plugin profile."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('engine', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--panel-only', action='store_true')
parser.add_argument('--native-only', action='store_true')
parser.add_argument('--simulation-sdk', type=Path, help='AIVERSE Simulation SDK checkout (default: pinned download)')
opt = parser.parse_args()
engine = opt.engine.resolve()
out = opt.output.resolve() / 'hospital-sdk'
out.mkdir(parents=True, exist_ok=True)
web = engine / 'apps/studio-web'
module = out / 'plugin.module'
if not opt.panel_only:
    sys.path.insert(0, str(root / 'tools'))
    import simulation_sdk
    simulation_include = simulation_sdk.resolve(root / 'build', opt.simulation_sdk)
    # Fingerprint source inputs relevant to the synthetic model; not a signed build identity.
    model = hashlib.sha256()
    model_inputs = [('sdk/engine.lock.json', root / 'engine.lock.json')]
    model_inputs += [('sdk/' + p.relative_to(root).as_posix(), p) for p in sorted((root / 'src').rglob('*')) if p.is_file() and p.suffix in ('.h', '.cpp')]
    model_inputs += [('engine/' + p.relative_to(engine).as_posix(), p) for p in sorted((engine / 'libraries/include/aiverselib/process').glob('*.h'))]
    model_inputs += [('engine/libraries/include/aiverselib/algorithms/Random.h', engine / 'libraries/include/aiverselib/algorithms/Random.h')]
    model_inputs += [('simulation-sdk/' + rel, simulation_include.parent / rel) for rel, _ in simulation_sdk.headers()]
    for name, path in model_inputs:
        model.update(name.encode() + b'\0' + hashlib.sha256(path.read_bytes()).digest())
    model_flag = '-DAIVERSE_HOSPITAL_MODEL_FINGERPRINT="' + model.hexdigest() + '"'
    flags = ['-std=c++20', '-fPIC', '-shared', '-O2', '-fvisibility=hidden', model_flag, '-I', engine, '-I', engine / 'libraries/include', '-I', simulation_include,
             *[f'-ffile-prefix-map={folder}=.' for folder in (root, engine, out, simulation_include.parent, Path.home())]]
    subprocess.run([os.environ.get('CXX', 'c++'), *flags, root / 'src/Plugin.cpp',
                    engine / 'engine/data/Json.cpp', engine / 'engine/core/Fixed.cpp', engine / 'engine/pack/Sha256.cpp',
                    engine / 'engine/core/FixedMath.cpp', engine / 'engine/roads/RoadNet.cpp',
                    engine / 'engine/roads/RoadNetworkData.cpp', engine / 'engine/roads/RoadTypes.cpp',
                    '-lsqlite3', *(['-Wl,-install_name,@rpath/plugin.module'] if sys.platform == 'darwin' else []),
                    '-o', module], check=True)
    if sys.platform == 'darwin':
        subprocess.run(['strip', '-x', module], check=True)
        subprocess.run(['codesign', '--force', '--sign', '-', module], check=True)
    if opt.native_only:
        sys.exit(0)
js = out / 'panel.js'
subprocess.run([web / 'node_modules/.bin/esbuild', 'panel/index.jsx', '--bundle', '--format=esm',
                '--minify', '--target=es2022', '--jsx=automatic', '--loader:.webp=dataurl',
                '--alias:studio-ui=' + str(web / 'src/ui'), '--outfile=' + str(js)],
               cwd=root, env={**os.environ, 'NODE_PATH': str(web / 'node_modules')}, check=True)
info = {'id':'hospital-sdk', 'version':(root / 'VERSION').read_text().strip(), 'abi':'aiverse-studio-1',
        'requires':json.loads((root / 'dependencies.json').read_text())['requires'],
        'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (module, js, js.with_suffix('.css'))}}
(out / 'plugin.json').write_text(json.dumps(info,indent=2)+'\n')
