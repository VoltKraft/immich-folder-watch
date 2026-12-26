"""Generate the private companion from the Rust writer's actual embedded streams."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from linux_support import binaries, require
import application_licenses
import inventory


def material(msi, inputs, facts):
    revision = facts['revision']
    portable = inputs / ('immich-folder-watch-windows-' + facts['architecture'] + '.zip')
    originals, spdx = inventory.portable_members(portable, facts)
    originals[inventory.MESSAGE] = facts['eventMessages']['sha256']
    files = inventory.cabinet_files(msi, originals, inventory.product_directory(msi, facts))
    guard = inventory.stream(msi, inventory.GUARD_STREAM)
    with TemporaryDirectory() as tmp:
        image = Path(tmp) / 'process-guard.dll'
        image.write_bytes(guard)
        members = inventory.guard_inputs(image, facts)
    message = binaries.git('cat-file', 'blob', revision + ':' + inventory.MESSAGE_SOURCE)
    receipt = (inputs / 'message-resource/compiler.json').read_bytes()
    require(inventory.sha(receipt) == facts['eventMessages']['compilerSha256'], 'Different event compiler')
    evidence = inventory.project_evidence(facts, files, json.loads(receipt))
    require(evidence['reviewedResource'] and evidence['reviewedSource'], 'Review changed event inputs')
    evidence['applications'] = application_licenses.inspect(portable, facts, files, evidence['documentGrant'])
    require(evidence['applications'] == facts['portableReview']['applications'], 'Different installed evidence')
    doc = inventory.spdx_document(facts, files, guard, spdx, message, members, evidence)
    entry = dict(stream=inventory.GUARD_STREAM, sha256=inventory.sha(guard),
                 entryPoints=[facts['processGuard']['export']], sourceCommit=revision,
                 sourceSha256=facts['processGuard']['sourceSha256'], license=inventory.PROJECT_LICENSE,
                 builderSha256=facts['processGuard']['builderSha256'],
                 receiptSha256=inventory.sha(members[inventory.GUARD_RECEIPT]))
    report = dict(revision=revision, msiSha256=facts['sha256'], portableSha256=facts['archiveSha256'],
                  installed=files, installerAction=entry, projectLicenseEvidence=evidence,
                  linuxSupport=facts['linuxSupport'])
    members['project/Messages.mc'] = message
    members['project/message-compiler.json'] = receipt
    members['portable.spdx.json'] = spdx
    for name, obj in [('installer.spdx.json', doc), ('inventory.json', report)]:
        members[name] = (json.dumps(obj, indent=2, sort_keys=True) + '\n').encode()
    return members
