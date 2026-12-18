#!/usr/bin/env bash
# Every published target must retain the exact images that were tested.
# The Analyzer Bridge must be the image published with the pinned OpenELIS
# build: OpenELIS activates an analyzer only on that build's Bridge contract.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 - "$@" <<'PYCODE'
import pathlib,re,sys
files=sys.argv[1:] or ['docker-compose.yml','docker-compose.analyzers.yml']
errors=[]
openelis=set()
bridges=[]
for name in files:
    refs=re.findall(r'^\s+image:\s+(\S+)',pathlib.Path(name).read_text(),re.M)
    if not refs: errors.append(name+': no images found')
    for ref in refs:
        if '/e2e-cache/' in ref:errors.append(name+': temporary CI-cache image cannot be a deployment pin: '+ref)
        if not re.fullmatch(r'[^\s@]+@sha256:[a-f0-9]{64}',ref):errors.append(name+': image requires an immutable digest: '+ref)
        repo,_,tag=ref.split('@')[0].rpartition(':')
        if repo.rsplit('/',1)[-1]=='openelis-global-2':openelis.add(tag)
        if 'analyzer-bridge' in repo:bridges.append((name,ref,repo,tag))
for name,ref,repo,tag in bridges:
    if len(openelis)!=1 or repo!='itechuw/openelis-global-2-analyzer-bridge' or tag not in openelis:
        errors.append(name+': the Analyzer Bridge must be the image published with the pinned OpenELIS build '
                      '(itechuw/openelis-global-2-analyzer-bridge:'+(', '.join(sorted(openelis)) or '<OpenELIS tag>')+'): '+ref)
if errors:sys.exit('\n'.join(errors))
print('All target images have immutable digests; the Analyzer Bridge comes from the pinned OpenELIS build.')
PYCODE
