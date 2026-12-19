"""Install the private Windows guest, build offline as its standard user, and read the closed output disk."""
import argparse
from contextlib import ExitStack
from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import signal
import subprocess
import tempfile
import time
import zipfile
import xml.etree.ElementTree as ET
from PIL import Image
from guest_media import CANDIDATES

HERE = Path(__file__).resolve().parent
VM = HERE.parents[2] / 'windows-local'
DESKTOP = runpy.run_path(str(VM / 'desktop-connection/install.py'))
SHARED = runpy.run_path(str(VM / 'publication-powercut/supervisor.py'))
DISK = runpy.run_path(str(VM / 'desktop-connection/encrypted_disk.py'))
FAT = runpy.run_path(str(VM / 'desktop-connection/prototype_msi_disc.py'))
SHA = SHARED['digest']
SAVE = SHARED['save']
BOOT = DESKTOP['bootstrap']
REV = '6dc70469977e364a35faf196b97430897ff9f048'
DVD_SHA = 'e65142806b09db2183109670a7cb0d6dea9fe6d4271ab9dbaa3e17a79addb7dc'
INPUT_SHA = 'b074febcc671e43853e7a296ec771c9f3503287af8f40c85d7ca2c7a28554a79'
PORTABLE_SHA = '3ae545dd2ea8533ea7365c0a47857fb12cb3d5c9ed310f299c261720123056f0'
REFERENCE_SHA = 'd0bc1c972efab8fd395c7c4810564ec3f1748e53cf08d632427a6890773a907a'
BASE = HERE.parents[4] / 'artifacts/rust/prototype/6dc7046'
CURRENT_REV = '589014bd62d2fed1c67958b826e7429aeced0bf1'
UPDATE_REV = '170eb55a178f121aa570d42730b572cfc4bf9093'


@dataclass(frozen=True)
class Build:
    revision: str
    dvd: str
    manifest: str
    portable: str
    reference: str
    isolated: Path
    capture_coff: bool = False
    hosted_checkout: bool = False
    observe_cargo_outputs: bool = False

    @property
    def base(self):
        return HERE.parents[4] / 'artifacts/rust/prototype' / self.revision[:7]

    @property
    def reference_path(self):
        if self.revision in CANDIDATES:
            return self.base/self.isolated/'kit/reference/portable-package.json'
        return self.base/'checks/windows-package.json'


HISTORICAL = Build(REV, DVD_SHA, INPUT_SHA, PORTABLE_SHA, REFERENCE_SHA, Path('offline/isolated'))
CANDIDATE_MEDIA = {
    '56a250079d0ebbe4f2751c9714648ad801ea706e': (
        '09fc44d7c6fad577205fab2beecefc5253609a26a2e12813e27373e46a027dd1',
        'bdd5b0f782bc4743d3a1ce49bead120a87d2f3b08f70d8129e88bf6db6b9a62c'),
    '6db1b8ece884a478711654c55f791936b1730699': (
        'f5f86cacda46418bc9777da2872ceccc1b673259c3efe5ba028badf143d6efa3',
        '96dea105fcbd0d274f3b02fcf2dc85f3ed6edb2c729ff3e69b4912fd9d1078bf'),
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': (
        'f7ace90c19f26a549667b8ac0bfdd86233c39bd172819cbcf2b6ad57c41a57ba',
        '5fe216c971e9f5462b652fff1dddb4f38254cc667586dd0b2e1718b2a60c64f3'),
    'd0e8d92e854256ad7416fcade700aa41049c9293': (
        '03da1b607816e893d834e4c5b1280819d657bd83cb4939b309b5556203e10757',
        '9a33727aad03b8d5813fadb45cd562f5441abb49feca390754777ad8b12a58fa'),
    'bc7b7918849bf5d16f182fd3b583315599b774b5': (
        'bfcd17bc1cf9d619ee7236a12f562829932ae0abd33cc78df54b734b39e7c4e4',
        '26d0a19dd60e3999df194adfaf9346bdd358a6eb22b9263fa0cac67785dd2152'),
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395': (
        '3b7ecf64d2a84e0f764a19484d35c081f96fe978e539895786457a5f5ef44c93',
        '945c9c4cb4e6494894ac56b5943fddeefc4f04e9554d6fd40e8b38f72d104ab4'),
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc': (
        'bcc16a96db296d3e442d30065b5000310e85d1f3b64dda86a7eac45a7d8e4d51',
        '2dbc618238fb080a79130ed2789191f7438d602baa7d08bd09fc6957d2a1762c'),
    '83b43f00850439d494ff33454609e686cacbaa27': (
        '60787c5c99e7b59c91a7a2847c4d200f9f1508559ab8f32f4bd29311de68f78f',
        '9470eb0870ddd1e54ef1db75746c5cb1a039098b664f15e044b8a524089b5622'),
    'f6ca516cc64acf0c6591f03946548c9c3cc12851': (
        '2118d662f0e956b083ba64aef49ba22bb7594ece4f6e0596b97b28794d14d127',
        '19ccbd9c04859e6e930bb328920e8a3745407bd7d8608b806bf0d3479a0787bc'),
    '58d546665ad7dd1b74c445563b025ea3dc1974db': (
        'f436fe2e1ba251b5a4b316ae66e35bbe4e23be6984cfc54fc7622a772db3bbed',
        '0f2d8515a414e585837b61115586f0100081dc442070cd826e2a3c5928a5595f'),
    '2d37d9187c717f32d2100b5fd269165bedfc8515': (
        '09a526b056ba302a11c347da8e6161ff48372c8cb7652ac3e81e726f4130d768',
        '43f8e2ff228efe02b8217c519ee6aac58c02ca30c412953fb6bf678da394cf8d'),
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917': (
        '981d9560c80e5f10e002d8255b085619bdac158a559051a925869e2f47a4be70',
        '7b4044f26d03b0696e68bf6f04d21edbdcede8eb70a5f5ac67e40eb1fa975421'),
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170': (
        '802a77debf68e63fe18ca41aebb51577f37a302f895c59993339d47f98444f05',
        '937bd10a268f9ebec522d98f1fa869cd69a72fd2393dbdc2dbb721591983d48b'),
    '00ef48f4fca976135323ff8f360a69aab3244cb1': (
        '8d623601bf7b8c1f06aa5c4e7a9ee738a51ad391461d4ff28a426ed9f8ec888c',
        '30bde49898f9ba75b017394f8384dfd459cde26d72d749c4626d97e520d2fbef'),
    '567c847299727fc1e7bd24791f043bf2f77c0102': (
        'c0d1acce454afff9bba901c73bf2597716ee937365a2d8adc923d263d7298bcb',
        'b1b83978c57d9173f47eaae3f8b8653a06efeba594771f033ae151b31bc1fc47'),
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0': (
        'b577f23af2be767da46e44a5524c54663174c48923dc92b108eb557703f8d5f4',
        '83ffa4e11bb1d3a4b18fcc4ec2cae385116d4aadb97db7fcf6294ce86889b5f6'),
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5': (
        'a902ce7b429d6aa267497e6e47047c3140f6edf7f8d8cf2d6af5be38c1edf73c',
        'ba99a5a51b50749c11e985606c13687df0916e967a239f2fcbb7c0532e866712'),
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac': (
        'a3249e93e886a9648388f65a714445ca280295c1b12d10d4da01ad9e8dbfd6bb',
        '49b6602a587f7488e7d490661405f83e89261daf75be89f6cd35a768cbf2639b'),
    'edbe202430b4232cd4c49c5e3728d214f0820b07': (
        '1815847704f34f96e066b84196b24b4504819ca35b0c9492b91575925626e645',
        'cbe4d7f51ff5c5b4fe9c7a0ba7588521416b6e6e0d92fdd05d308efaaa0d3bda'),
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f': (
        'a9a7e43350f7bc90f1d28afc900a979423f045d1ee7077507ab7597237235d91',
        '899608657113a67ff0d2bb1fc8929fe382d8512cf8100798a65610376d85b1c8'),
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62': (
        'e4e67e13ec3ff6b33cbd7035bedf6317d8fa4e501ebc5231b3f61300a355afe8',
        '2197e1a455d538f6dcc774a8f9d933c3a884edd155960860e6d6bb9f6bf4c97d'),
    '0b717dbc23217861094403bd0d29c20d08ca4e2e': (
        'd278697871e04773e823b906251754079c1c14867b7081f40b243363b8ef682e',
        'a5ba7dcaa3d2a69b4c0db478c6ec4a7f0dc73e8bfbe7eebcf5e98f75a732b68a'),
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722': (
        '66e81a64cda37dfe498525ac465cb02f9e2667abd1a978959529260646eee316',
        '515a7f805ccaffbae00c3a8e6ee7248fc6d42a3032a9c42503f29fe19650ab54'),
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e': (
        '65d72dc8863e3b2d5b340a721b3d8ccfb3632058766872f1f6ff7b3c53c81136',
        'd4ee5525dc7a842adf324b5ce7a6b1f193794fe04ab4d17c35a2f4c2c02a52b2'),
    '49860d2b5153e6279359a7bc939666a216916aef': (
        '3d4224d09786e55654a9ece8b59723bc75906c09419964fabeb952c3a637080c',
        '054d5fba755c61025d82c3c554cb8ad39388faed8220d093a93a1679ed8b640a'),
    'a83ecf87cebfabf171644a777eec9df0002b400d': (
        'f47711bb65dd90645dc8927ddfc0f62bb23290ee7c0459045da420e670dc856c',
        'd065cd959164d907022caf9ec4157e2536e93af4bec0e102c9af513d204861ab'),
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe': (
        '7f9297df421a483d513057d2e25a0bc6191f0e1561e363716152e8067046a46f',
        'b0b605bd8242e4cf173397454acce2eead8e62580764fe23a173a98ae1ca3749'),
    '9153d990cc4868b043839c9288f9c14f4ef56579': (
        'dba8d8b4225fc1e75a1aae1071f1ca3a924536ed59f5fb22d03dc9440f9fae4e',
        'c60ca2009e789b3fc0f66c497444c11528d6f0826711d0b0f0b32f6aa4ebde42'),
    'b38fec328663985b84575b55d61cb08c5c904332': (
        'f410d95ac1748d15d0be7fc84d42d6366862325c40e6833249690e3a19806ef6',
        'aa118995f3a77472c39c50f141a0a9f3ed1dc4bfe26e13b4122442c03486f868'),
    '1782c07f84f89d880aa7639234373b7d5db6f225': (
        'fcc7a70699d60bf39ce3824653cdb531d543f6c81a6b35b27aa59ce2e0100df0',
        'e034e8eef9ee49495613ae4f1aea9579b734621b657291c3c26d1ca26f5167a3'),
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976': (
        '65d648a6cb4ad61581cba4ab7b4a8796294296c16172955334999f36147bd870',
        '3d429b62a7fa033f5bdbefa06c615601f2a950bb69bf9b176c2160c4d2a34c33'),
    '78c476695b51adba2a429bcdaad1e8462fb63ecc': (
        'c6febbbd0e943c047a9786f3df4b118ce8058b10e7f54ef9e1ac15f7c00460ca',
        '22db83e81d1fcd0d36f5b2d1bbed91428a620dc5b97eb5b88ea092fb9a9d0118'),
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66': (
        '2ff830895eb3c5050f2d2a10aa89f2ced17a50c8ac12c3605be1f5f690d67b12',
        'e6e7b4dc34f19570d069571c54474837d1a11193969e86b54d4148ce2541f783'),
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d': (
        'a519cef871f2b74709d4821d69016e4468a3bacb4040552d2a3128faafc0584e',
        '7f8b637f865db988133ea0130500ea5dab8474ecdb03d7147d233394f510d88d'),
    '982ec3a9725a353a7140da1e1c8948528c978d6e': (
        'be883045b5beb28308d8f9fc02505d2e2226957aedf482d681958cb12281553d',
        'ab09c120d93a77020d34fc7d1f655e175075a0ce55f60fff6c08205721041ff4'),
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf': (
        '84b809b9d4ce53df5db93d8a54fe498705d4b4ed72441ac460b1801fce44cada',
        'd9759bb085be34ea4bb410f09e16a761b0f6edd30f4a7b8399a0740911ab3609'),
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1': (
        'b4e176a98e5818c335da5861706ce9ad37ea6405d617abfaa82dec7ea0e533e2',
        'f951e1146ccfaa256d21b09011cdd72d054ad7905b375067dea65c04476d88c2'),
    '659dcc94dbef2d72ad33e375680aad1db17186ba': (
        '2cb05f857daacb6509e22ed8c9709c973733bf21c97cd6371bcfcef6eb161e75',
        '4a139c18f88205ae91c97f4a85d7b30fbab92417d500489934729b2bfc21d93a'),
    '473eca1e0359b33561aef7531243c9dc78895991': (
        'f29f5897fbc45facb67ac0c06eb26455b195db5e6da1c71556835b07ba6e0545',
        '5984319059abebbfcfe2441e706e73c56fa00f8375fea92a526b446c1fbe75a5'),
    'c4612411aa52b1e4f570326342305e8452f4096e': (
        'd0bb94fe752e984bf00d1455069ad5ef6e6291d6e7aa9c40c686bf0ad05c8850',
        '6c76ac0ee9bf442908d763cd47de0e2ad3de98c9f36bee9eec6e50866f9fe8a4'),
    '25221fec504d627563d0a3a29d1b8dc0cbdf080f': (
        '73b6c08b865f3e1ed0e849b8d365172b0d8687048b4ac60bf2dfbfcaea355f83',
        '3db1fd79d9b03f9f228c9819254ceb436e2c2fa4962360d748dccf075f9b59f4'),
    'db0ade092c6d1b91a3b24a41c5075acbea7eb93c': (
        'fec0869b3dbc8c2c9789a08fadcdf2c8ad1edf70ccf0d4ad7f7e3e5017cd42fe',
        '2eb86778add00323b2fb0774d26b2322ca830f3219208480a895281d09b9463b'),
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06': (
        'c9cb9e69cba06fa716a38333f0eb4dc3b85112206f0546aed79fbb2427d0ee7a',
        '5b0ac6f093c3b4c4fa73b6ba4642580f14d1e0413ca300d16a096a24c59e42b4'),
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e': (
        '21d1660c65e6c5f037c3d349c6b4f7319ce0858df96e200ee7a4d5e38658964b',
        '96b3e6d363111c2d7f418eb24f466ad3be5675821aa4ac393cb753ac9ea5da8a'),
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d': (
        '7c9852d162226ef9f20de4414387c36e0cdf3c9698a2ff5a4744dd8e4cee78cb',
        '7f55f8762c90abb454b5544742272518ad2c56814201542ae0770c3c1bf315e9'),
    'a531bdfd6b57fc6ccd0288ec58f2847142db4e78': (
        '2c40ecc5a0be0a938bc851e0b6fc84025ea7c1c38a9961d42d7cb3666401914f',
        '4a6759ebdb1d725481d9c28449d6e34fea1ee3bf460f0ba9bd6c39b82054b645'),
    '08551812640401294e09668d7d0e70f6f52bc3ea': (
        'e8a989ae4476726157304ea3104b6865ad3811fa34888d058b0e528ce462eaba',
        '20792c020c12fdeb45599cabc41a74c9a0411c9b6777d5ff66292a6d94678e3b'),
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b': (
        '2d9e7f4a803bc7c3e38329535c8d586a1c17c4cae15bfa98e02d3cf88c708240',
        'e3df61feda1b40577ed1703f292c3fe4ab5872aaf3d18b720737729af81df5c7'),
}
BUILDS = {
    **{revision: Build(revision, dvd, manifest, CANDIDATES[revision]['portable'],
                       CANDIDATES[revision]['reference'], Path('offline/windows-current/isolated'),
                       capture_coff=True, hosted_checkout=True)
       for revision, (dvd, manifest) in CANDIDATE_MEDIA.items()},
    REV: HISTORICAL,
    CURRENT_REV: Build(CURRENT_REV,
                       '43721820a01c614192ee302ddce5691d2cc217847c4dee253fb2dfa14a90896d',
                       '2eb2614db64c460e6d74c945c7598ba4abf28f930646a8f40757e75c4fee2981',
                       '2aae8a7b1de30c0b4a03389c8b4e2bb9022b8045b4a3af4c66dec699aae08bab',
                       '844f61cf10935643b015247f5f705a44665268c18537da030edfa76270eb7008',
                       Path('offline/windows-current/isolated'), capture_coff=True),
    UPDATE_REV: Build(UPDATE_REV,
                      'f1832cb31ce51dac34b3d7ea850ef8888069cf486b7adc43b630626d6ad6b026',
                      '8ce4af4a8700f168766d2fa8aa7cfb21bce8d9db971a7ad0078d5119c649714a',
                      'b8fa6dcfc16b6400d06d31f4da1ab8de7a82872d492c2953077ff629b9643db8',
                      '4f3164164d952f8c597d7bdb4e6c13c4adc195fe4d463f1989144a515a59e18d',
                      Path('offline/windows-current/isolated'), capture_coff=True, hosted_checkout=True),
}
HOSTED_DIAGNOSTIC = replace(BUILDS[CURRENT_REV], dvd='6496343e61c45e780503570080d95423f012ca1ef7460b72d167f946e2104698',
                            manifest='b5337cdf4fb2064b40b4ea08da81cc82552817ae68ec985370bfadef03122de3', hosted_checkout=True)
PROGRAMS = {'desktop':'immich-folder-watch.exe', 'worker':'immich-folder-watch-worker.exe',
            'starter':'Start-Immich-Folder-Watch.exe'}
GUEST_FILES = {'stdout.log', 'stderr.log','result.json','smoke.json','sources.json','pe.json','portable.zip',
               *(r+s for r in PROGRAMS for s in ('.exe','.json'))}


@dataclass(frozen=True)
class MsiBuild:
    """The packaging-only input disc is independent of the same revision's source kit."""
    revision: str
    dvd: str
    manifest: str
    bootstrap: str
    portable: str
    reference: str
    installer: str
    message_tools: tuple[tuple[str, str], ...] = ()
    collection: str = 'local-1213'
    hosted_checkout = False
    capture_coff = False
    observe_cargo_outputs = False

    @property
    def reference_path(self):
        return HERE.parents[4]/'artifacts/rust/prototype'/self.revision/self.collection/'private-rust-msi-x64/build.json'


MSI_BUILD = MsiBuild(
    revision='77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e',
    dvd='e9864dd3414dbbded2a0941a99a2ee942dc2256baf983bd92f488b7932200c25',
    manifest='3c7262fafc627e01210e4a620d3e6cf0c454e337b5e31c4183a7844c542ee132',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='35cdd2a727718efb90d921b86c085a0c020af2f4d057722f9625eaf711a93922',
    reference='6393ef9dac0f482902bc1364aca449f07ff4fb53fff5a84b0b1605523702886a',
    installer='dddad1ebb502ba5a7a04de39d2ae3803ab03faa85c19eb9f78692c53c6523cf7')
MSI_UPDATE_1965 = MsiBuild(
    revision='dab7a4d5637924fb013f96e0e300b31bbb11ae06',
    dvd='d3b77f655ad85cf6934e76ed570908fc8e63e92fe84c5b4b8987475c7d90b9be',
    manifest='09e206567bace801af6e9548e63699560e1dc8532ce1f35346623c6af97386bd',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='3f5ac0af6bcea75c10fb265c882e1a905ce873cca226298662495fb2d8fc1393',
    reference='0a75f092a6e7fee82c5d37e9a3259c9164e2f555a9df324e026c43bb502db1e3',
    installer='3e5a4490672dc6015ab6a664a424b008bf5df647857e415df917db96730d40ce')
MSI_UPDATE_2020 = MsiBuild(
    revision='db0ade092c6d1b91a3b24a41c5075acbea7eb93c',
    dvd='348ec92034ab175dfc9ad5aee19dcc32252fc40a107d70adf78461e8516051ef',
    manifest='d2aaa132edf4bd27b53997bd3cfe980423e1bbf2b606f0e83fc397c948e1b05f',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='b8464276919e9f13e8c49892e7e1a9a9ad19c6ed7c90bf27a44136dcca9bd78d',
    reference='82a4e08541c7c848f75b06dcf3d0829c93e9f42db72963cc7750bca58aeacdc9',
    installer='ded150b017587025b22377d5508722cc8325274c4825933d5f4751df4de0b478',
    message_tools=(
        ('mc.exe', '2775d7d6839cff1723f3b921dfa3e4d908c1a5ab012258ce083917b35c87510e'),
        ('rc.exe', '9e2ee68da28b3318f50a9f1008d64567a9b402bda384a007a9b71a3f16bd011b'),
        ('rust-lld.exe', '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62')))
MSI_UPDATE_2028 = MsiBuild(
    revision='25221fec504d627563d0a3a29d1b8dc0cbdf080f',
    dvd='a8aa178e3f313f34ff9cce19ba8f7b59f0fee6e5438143b7d5fc699f51569d2c',
    manifest='2781d2cb23253ae265770ff15cce50af3cadc0957755aaa6180c6933e1d3afef',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='0b986afa3541cfa8a268de3c2178f51dda161999f8b1f9767ae8ee65ce5b3306',
    reference='5c26c75ff69a6d431bbb7f3e41216257b464992bcf9cf4d3467846b706959c14',
    installer='92a0b51e245eb3c1164b2f17d17afda93b31ac6c6159615e0901cd45e7b276ee',
    message_tools=(
        ('mc.exe', '2775d7d6839cff1723f3b921dfa3e4d908c1a5ab012258ce083917b35c87510e'),
        ('rc.exe', '9e2ee68da28b3318f50a9f1008d64567a9b402bda384a007a9b71a3f16bd011b'),
        ('rust-lld.exe', '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62')))
MSI_UPDATE_2038 = MsiBuild(
    revision='c4612411aa52b1e4f570326342305e8452f4096e',
    dvd='62b6f520685a70bb25d45443b23fa66400c5286583dbd239a1c16b62c08c283a',
    manifest='bee9938cd23ca0787605ed4fb2b48390440d7917a002e4903ae073fd5f02c47e',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='18e46b35c4ade68ccd3350ff08dea9eda4592217c43313464fddb432c0322611',
    reference='2d00d3e21ef2622c44e65486a999eec33c826ca51db7a7d1c233e4629d36b3f9',
    installer='34542dcd5042228679fcdee4e6214af3bcf6baddb250232ff1f9291c2ef63025',
    message_tools=(
        ('mc.exe', '2775d7d6839cff1723f3b921dfa3e4d908c1a5ab012258ce083917b35c87510e'),
        ('rc.exe', '9e2ee68da28b3318f50a9f1008d64567a9b402bda384a007a9b71a3f16bd011b'),
        ('rust-lld.exe', '9f3aa9de13df67e33628e552f0560d72923b45d7c9f81f9f3cd2b8191f3c8e62')))
MSI_UPDATE_2061 = MsiBuild(
    revision='473eca1e0359b33561aef7531243c9dc78895991',
    dvd='97281e97690e507214307dfcf1b1c2c9546385c7b6bd323e34a85c90ba4c1bb9',
    manifest='dcd92754a0d41247afda7053bcb0d49cef61a42aff00abc52321aac5037da203',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='a2b4dfc0b5e6872dbed03c60f7bcdac1d4820c6a3b3acef6b7b59cfa3fd9ff4d',
    reference='deefd0c5d1e5738edd46cb9e20ce05ece610cb821e183d0c6f7f5ffa712d8567',
    installer='f4a842449db2161cc81f61820bf632ced814568ce71a030519627c32d4ba65fe',
    message_tools=MSI_UPDATE_2038.message_tools)
MSI_UPDATE_2071 = MsiBuild(
    revision='659dcc94dbef2d72ad33e375680aad1db17186ba',
    dvd='214b5d07a9172601e22614d08c32a7e87e80a8156d7bc99272b8c5497f7e4f97',
    manifest='4f07ce9ea44fa54a5211cef729e34a9fb4c73575d8303c49637aae47fd02ac88',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='fd94aa4933bec1badd4acfb75778dcf64e0718f1e663ebd311dfedf05aa9052e',
    reference='804c632152c5ceecdb6d68b108b3f398ab2eb7886c95a2f4b855ab19651e27cb',
    installer='db397beb6b479c40d77eb9a27e611b535df881aeae8eb0ef160180c01560c4e3',
    message_tools=MSI_UPDATE_2061.message_tools)
MSI_UPDATE_2079 = MsiBuild(
    revision='6d89e7d45497f7c485250cc57811d31cc8cd56e1',
    dvd='9c9e5174c156d012017e26601d98c5656562d4bb3cb9f3b7c6ce3ac958defd0f',
    manifest='211013e31ad3878d8bdb627bcb1013362c2dae1c00e1ad9dab3a86e1d138be7a',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='c5ce2ce16b8d78cc97efbec1728bca09daea8bf61b0a53b04272b2c7ce7fd052',
    reference='f6c4edd01a755510fd94ebbda2750ebe5bff298a3c18df798ad38070dec62874',
    installer='9f0f98d88a82a4e2a241e463c921f431224718429c3c1255a6089bb108dae039',
    message_tools=MSI_UPDATE_2071.message_tools)
MSI_UPDATE_2091 = MsiBuild(
    revision='fea47882d9e42d8743e26b331e1b099eb1ec18bf',
    dvd='5f1326ae8681d551720b53ef31961f6194f6ab2b6df6719e157b9b50d7c11978',
    manifest='d64d58703d1a7fe81fdb2f62f235cba6a09ac32b8f0226fb4563c3157c769554',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='902d328d6592a60e0b93a512780bd546a996b17f8f59a634f9cd5c0131f18aee',
    reference='e34bd4e2a93f5d36c37b2caadb23d2f84dfa96d09ab1003eef45cb6d1a5dcf5f',
    installer='336ec78f1923bd391c70d41b97f5ca0269cd4b141536ff4868e4df1c9af398bc',
    message_tools=MSI_UPDATE_2079.message_tools)
MSI_UPDATE_2105 = MsiBuild(
    revision='e1b3b728279c123a30ac6ce01f2177bb688e5f4d',
    dvd='1112a394ae102a319991e26cadd69b14c171afc4aefd8710de2ce5333f5aeeed',
    manifest='bae2fa556b6022d7b67c063ab058a3bf12e5766167ad7d89446c58ba3a6f478d',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='f776e219270945ebe61577579a2376941cb7cf4e67caf8af57b8b147f72cb27d',
    reference='1cba27fe127511e1e3dbae145dac8a38c25212122bc004ca4992ddf4ec9d74a3',
    installer='1a263af41c2614bbeb4f03547511878298de8d781f532b220acd8e55349700b3',
    message_tools=MSI_UPDATE_2091.message_tools)
MSI_UPDATE_2113 = MsiBuild(
    revision='e9d077f76a81cac14e33350b6c82d2c8d582cb66',
    dvd='0a4b814b65dd6be956e1ae32f926bd859b7f37ff3b713bc58970041d34f4bc78',
    manifest='aa791562677d252c9fa8d56be17769c1afd539a156c61050c5bf14c5c8e29ac3',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='58f089b7141a0afa0f6d3688f3076fe55493fa40e461bb7503ed4085fdd35d40',
    reference='9e99f16e20e01446173fa4d0f64207f297b448003136dac407f672bc24f3f7fd',
    installer='3e2620d2841a992c546948c064f1fd6485b99cc7c48c135f8e825ffca537b140',
    message_tools=MSI_UPDATE_2105.message_tools)
MSI_UPDATE_2126 = MsiBuild(
    revision='78c476695b51adba2a429bcdaad1e8462fb63ecc',
    dvd='14a898047693da43982bb591c5670220e5da7732734bbc3c02aca5fa2a40f9a3',
    manifest='533499948e4733c04d2c9103b945f6671368ac065c5d5cf9474ddbae7f3b2b56',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='bf963a666ecae11bacfaed53b9cde747be853985edfb593b57904c674de00de9',
    reference='657e833b8b7aa1775f9fdd6796698603bb5d89afdab0926a0b816e02bafe8a46',
    installer='8940705b9e5768ab763f31792cf963aecba2abbde03c9d86372401116d06cfbc',
    message_tools=MSI_UPDATE_2113.message_tools)
MSI_UPDATE_2135 = MsiBuild(
    revision='600e58ab6a2d083fbb72faaf840f9a3d32cbd976',
    dvd='b43e905a28ca5d74d86ae4d46d2faf5f2a18c10dc6141cd55da0d3b54222c852',
    manifest='78b103b8e59cdb10152f78838ef7890cf21ffc030fec3eba79ff850d6456dee4',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='ac443404937acebc355ff074eba3937ac9a73ce5c985613c05970e11eee8202a',
    reference='ea8c97eff375ee9517efb5baa2151d9837ca0e25ee75fbf03bb916cc1509af35',
    installer='49ede02d96ffcfff25fec79dc1e3bb4da9578a1a0bc3c4e0ad0e589485d1a256',
    message_tools=MSI_UPDATE_2126.message_tools)
MSI_UPDATE_2138 = MsiBuild(
    revision='1782c07f84f89d880aa7639234373b7d5db6f225',
    dvd='5effceb3405c0f9daf986d55c1433c32b18ba8f24113c21cc73a618dd60be10d',
    manifest='e90ae146675a7853de4238ba7acf31885711624eef65ad7075c624ba12551152',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='b407a672fdeee94ac62349b7d6440827ccfe2d912727ab628380d993f49931cb',
    reference='8e56f4079ec9b780fa537f24dd777f1dd0b633a4c4b134dad0beee155c461177',
    installer='0b0e801015e94bb67c4ef488862fba78ac662a3244bc002259a0d2121265aa5a',
    message_tools=MSI_UPDATE_2135.message_tools)
MSI_UPDATE_2155 = MsiBuild(
    revision='b38fec328663985b84575b55d61cb08c5c904332',
    dvd='e5a9cd30f4b4d65f5c85ad6f60390ed3c044a77f84b5ffadcb25dcaa097c73dc',
    manifest='4fe0c37dd5d2b4d2835c01f4f4ea3046ca13907aade80b79d3059f3e1d185dcb',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='e30be87ef190e3d2d872ee373419784f45848aae773f1d563d02a1c401495819',
    reference='cd7ca2498486a7084c60c6ea93b1fce918855d79cc59ff88cec589e5814940d6',
    installer='116bdbdfbd2d81967ffa9fd83a7a0f38fdb0c66d7e18cae2469662caaee25199',
    message_tools=MSI_UPDATE_2138.message_tools, collection='local-1214')
MSI_UPDATE_2162 = MsiBuild(
    revision='9153d990cc4868b043839c9288f9c14f4ef56579',
    dvd='cbaafca6cf6eeebab1c0838178123d18fd2468fb5cd70d49e6f43d0ff4e92f91',
    manifest='b4951e24b674eb72664a5811448616cc1500b83ba44080db6262d758a4d13163',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='492fd7b9d23eea8bd2c2c4907a516038f63c73ce2dcfa276499b1c1e8508ea21',
    reference='d2fb2e693622b14941cdea684618eba8353c55d54493b74bc593a548dec50b00',
    installer='678141baf7478b1caef8b80355dac2f57f6ab6e4270af1cd9dccd23a426bfe13',
    message_tools=MSI_UPDATE_2155.message_tools, collection='local-1214')
MSI_UPDATE_2167 = MsiBuild(
    revision='49418a6fdc5cf8088b27f03eabd72e73af66c2fe',
    dvd='983feed5d8b8aa9f036a1ea055ca38e67790567c4f8ff4aa25d412a5037d65ce',
    manifest='ceb0385a03a4e923a2a9a5ff0253c89a6240b227393eceaf2a8c0d8341c6ed56',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='a8d7da6051b47d84eb95ded279e82722c877c2fa22a517d771fb77581671d5c6',
    reference='06dfd8b5131a328bb2507de301cf9bfe567752c67d80136012b93223d81cacdb',
    installer='07e8d4aaa8f9ed35f0a6e76e587eaf07de5b32be3a7d0db1cc2ddfd9858203d9',
    message_tools=MSI_UPDATE_2162.message_tools, collection='local-1214')
MSI_UPDATE_2171 = MsiBuild(
    revision='a83ecf87cebfabf171644a777eec9df0002b400d',
    dvd='cba5b5e942b0956d3a5e9a6b3ade1792c0057467ab30362ef7cc6c692c0f8579',
    manifest='d062f758b0416c4c3ec3ef979531ec8ebba459a2e1c364b3319b598261167c7e',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='ca073e993ce3637c49e5e940bffe67e3a0013e928a47e51b70e215424cf9ed7c',
    reference='3705912c301d2b26c9d53b89304a5ac58266df1992ac24a1d0117b550c336423',
    installer='d57c30065bd5606d9ba42bbbcb37ee61ef6ed08e80a47b1a8906587f223f67f4',
    message_tools=MSI_UPDATE_2167.message_tools, collection='local-1214')
MSI_UPDATE_2180 = MsiBuild(
    revision='49860d2b5153e6279359a7bc939666a216916aef',
    dvd='472218741fc583b2b1e6441dc95fa1699b2c038c08297ce1c3129a57b287bc99',
    manifest='cb4c767f3f8873936851c07479c515e0aeebdd80c9173c971e5197a9d9d96f8c',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='072445924a5af4b466e2637effef9c566df056f3ceb35f93ad7e77d8f735f987',
    reference='b3eec54b33253dad02df51939dc1c7f416b83f218f7db8f758411c7f2f6fe76d',
    installer='4d685d6ab6b5b2dfd0a3f9bfdc964d8520450a5bfccfafcf8c43376dfc74d0e0',
    message_tools=MSI_UPDATE_2171.message_tools, collection='local-1214')
MSI_UPDATE_2182 = MsiBuild(
    revision='635d0c64ed1022f2ad0df6ce4316b3325ba34e7e',
    dvd='7280f70ccfc580f66095538324f385eeedcd092719f3ef751675ca82cfe8bcd6',
    manifest='a10c243fdc0223f82dbbe2c5994e10fb68bdd5c581942c43bd02ccf6485bd8a9',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='2c0f9e5b581ac3ca3db7b8ff9624f02b51889628af9d31ec8e973b6e7a9640c5',
    reference='f0dcefc609f56b10876ddb0e7082add51b04d6286ec1a4542c87805e4ef9b0b5',
    installer='2fcec40a1244a5147896d019207a124c7e61a807267922dfd501af16394adab4',
    message_tools=MSI_UPDATE_2180.message_tools, collection='local-1214')
MSI_UPDATE_2184 = MsiBuild(
    revision='d1ef8a39f8e51c0bc53666b2eacb09e37447d722',
    dvd='25beda0e79c4b1195c613a2eabd3c58904df1f55546337161023825b7cc2c73a',
    manifest='d94ef98fd6df651152afe1c8186b14fba20ec3f82d5e26f1dd60be2d5688e9cf',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='011db50926959a0bb2939695e207b0a8b3409d3cb526b6153ba28687ba97dfef',
    reference='8d3f64d3278063eaf689aa21895e21e83ffaf98628c47e18d7b87ceb0a9c9986',
    installer='2574e1fbbfdb9e5621acbecec777c693a329e02016dd524772c832f85b3f6287',
    message_tools=MSI_UPDATE_2182.message_tools, collection='local-1214')
MSI_UPDATE_2187 = MsiBuild(
    revision='0b717dbc23217861094403bd0d29c20d08ca4e2e',
    dvd='b1c07e456f0c49fc630a9e60a08895d4486644ec96b1657f4dbb35eb77b9cf37',
    manifest='d96ed8719a27936ae58135477769fbf8aa1af987c6ac009b625d6557d7d7fcbb',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='70aedce80743a34b0170d9e58a606787301bb6ba37152e11aa923a559bd0ee8e',
    reference='ac8cfb4a5a5713a81b4d7a0e97eae3ea602cd79dd1cd7b81ae2ce283543698e9',
    installer='6c63bfd236d2af043454635018578f0e340e6132ede32ea3081c8487d00e6146',
    message_tools=MSI_UPDATE_2184.message_tools, collection='local-1214')
MSI_UPDATE_2189 = MsiBuild(
    revision='0c18cca72fdcdac1ca9908f3b77394f2d7177c62',
    dvd='5e6700cc4d72b0c18d65dc91c5baddbf2d02fdcc2860636096a00e8ccee6d08a',
    manifest='95618831274573dbee6dc9fd1694f695938acaef13020a17ed85ba345352851c',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='980d58d860301a144d568c69fa89cdd2f5d54249384da626e61bb39301ab34c3',
    reference='b9012aa863328bcbfd94abbe83926aaba5b212c0d0eabaecea35c6b5c8281689',
    installer='1e4a34aed91c951778fc864ab7327bb255d412a31d2d6ce95453bfe3deaf58db',
    message_tools=MSI_UPDATE_2187.message_tools, collection='local-1214')
MSI_UPDATE_2190 = MsiBuild(
    revision='01d419856ec34dfb4d6ad291c8882dbc5d7aa67f',
    dvd='f60fa422fab90884c70677b829a2ec93818cf2f9366a653a5a98c0588726f56c',
    manifest='480eedf43e50e3252a052ee40817b3a4fdaea60826e3a2ffe5fd0b9be59c0f82',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='e72f1b1c381f801f2dc28179a777a12d2847ba70e0f5f17bfd4a36fff8aaae55',
    reference='067434adee35927156f2b452d966bf744efb74ca188d462e179c67928b3e175f',
    installer='ca0b2e8d84886c86623f3b89a1afea90d052b1500c26a166a339c48654404c37',
    message_tools=MSI_UPDATE_2189.message_tools, collection='local-1214')
MSI_UPDATE_2197 = MsiBuild(
    revision='edbe202430b4232cd4c49c5e3728d214f0820b07',
    dvd='3f9b7882ef08de08032e8a70014fa17a1180e69aa0137bd7a04eab788d7a5b8c',
    manifest='f1202f6814fa14e01b6c8edad91e37b3ed90a67984338a99340380a8edb639a5',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='d918586514e710590d6d83719b2814f551db923eb70b815c1dd0a0b8eb2a2075',
    reference='346854f4e55842092d9453bf3d01008829426ab96a0d7ee4be6ee64be396a655',
    installer='9b109526059c8dfd1eb2c5215cbd59a2e491d0886f4eb2c174f52e83f126ed4c',
    message_tools=MSI_UPDATE_2190.message_tools, collection='local-1214')
MSI_UPDATE_2209 = MsiBuild(
    revision='f20c4f99ec6b2361dfea179085f974b7c0ea2eac',
    dvd='5466fbb8e82fb3b5d82fbb8a70f8d6de7a820a68a0d86c4b9146ee967f207d52',
    manifest='89246b8ab5cc476770ed941b10041478939726dfd98276941901519dda388f59',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='37a2c7f60e429590c521406aaa6245c6ae6ad42871e11fa67760e8f2eb66de85',
    reference='737649bd5d50d7d9580fecc8b074801d5fbc190f5cfbb435aa91adb36016f2c3',
    installer='b2d79a9e682eb2915e45551d81fb2dbf38d4089365841a51be5f52d49afa07e7',
    message_tools=MSI_UPDATE_2197.message_tools, collection='local-1214')
MSI_UPDATE_2217 = MsiBuild(
    revision='11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5',
    dvd='5572ac7439dc932674dae5b3f8f3a6562c119d5ac01fb0a754b39bf98c4e6259',
    manifest='89b4f4af33b23d7de40432ed81d22301c69d6c35b2d73dfcc50de19c0ea10a9d',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='167908236cbbc63e5aa7e275061e9bbbf9eb40c5ef9c4ff37d34d87558f9990d',
    reference='afadb5ed92b21b4e0bffbfc5780325d45ae890af6c05f7b581788dc6f141df54',
    installer='966b056f43d5ae828fc423b0a37228285f284992eb1b96e854357b6fc89563a3',
    message_tools=MSI_UPDATE_2209.message_tools, collection='local-1214')
MSI_UPDATE_2222 = MsiBuild(
    revision='7fb475ba29d8080d4d36cf66206a2e1b81611cf0',
    dvd='a945fc91f873a162c9c489e57c7170f19a67b921c8fad20e3bbb89b8c55c3bb7',
    manifest='efae24b44bb326863b047b3361c9216c051bc6b7d9ae067443fadd3ff6545084',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='7c8b262ad576e854984080e6ae5db5fc8c194a1c8ef07b972e38ae5ce900c721',
    reference='cbcf5b40ef4975863789ecfd43f9c847e16fd256efd2810fa7b49317ca8b2093',
    installer='8e6e01c6c219c343175dc9adff15225fdbe17981ace44df3ba3039cd9fca8d45',
    message_tools=MSI_UPDATE_2217.message_tools, collection='local-1214')
MSI_UPDATE_2231 = MsiBuild(
    revision='567c847299727fc1e7bd24791f043bf2f77c0102',
    dvd='b5c34b71eceff0514afa557e40e2c4d1f6bf564d84e2828aeed0dcc0562d83db',
    manifest='de54f30d4ac2834f4b8bde9e87f0b1ced8e53449919cb7102bdb2fcf7659c6ed',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='0c8cf3ddb96c8cefb6b3123eb52910dea1931131d1a5a8f65ca408c1888d269f',
    reference='a0b878fdaf767f6d020fe84cdcf5e70fa1824fa518d306e16d428f593934a5c0',
    installer='b9d4dccaa98b19bc4453965fef6d4ad629a807cba50790b0fd12eb1393b79218',
    message_tools=MSI_UPDATE_2222.message_tools, collection='local-1214')
MSI_UPDATE_2237 = MsiBuild(
    revision='00ef48f4fca976135323ff8f360a69aab3244cb1',
    dvd='0bc5bb248be562eb9207e45f91736d3ceb41b17fc6880916ccca4a0c5f73ef03',
    manifest='af1905a335c638514285f078a0317bfffeabda4a18a3ef88aa73477c7dc1dd64',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='887aa3965b51d39ba037f4ef0d24c23e38bfba9b879b4ee443a2c51f5827a018',
    reference='5eb24ceca45e0cf9308544f704a3cf429fb3fb505b44f20d9234e96da3358cf4',
    installer='3b4b82c61676891d4f08134b38aa8b1ed4d2916e8d33c0ad485257f6a4b02d67',
    message_tools=MSI_UPDATE_2231.message_tools, collection='local-1214')
MSI_UPDATE_2255 = MsiBuild(
    revision='bb98cf11ca2b64e9f710f77fe8d7f1dbee013170',
    dvd='21ab0f724466d8cccd551a1601981967234d890215b3e4da3cb011bd4c7c9eef',
    manifest='01be8990e81c42d0c0cde8234d23c20da2d43b5330a3cbf8b1abfb49f2f2a2ec',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='c258cb35462ca28c0438a9de4ff6b783cbc410f40ffaebe6a7d97b2a426d6ea0',
    reference='ff5914b775f664ece324918cfb250f3bdeeccba3619fb590d916f0e5a2e89c30',
    installer='7d4d31521d3fd16096375a078cbeaef441d21a8ac9979389f2637ea8bce5f33a',
    message_tools=MSI_UPDATE_2237.message_tools, collection='local-1214')
MSI_UPDATE_2264 = MsiBuild(
    revision='37a79e7706d19b9ec4c5e167e1f9dca2fa01c917',
    dvd='585242057a29232f98d9ced1490bcc06b852baef9e71e747657444e80e415ef9',
    manifest='9f55ee651c9abcb250937b9c524770cf5eb369b51143da6ed87d1ffea3568d49',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='ae2d019e6af12c9877bac2574d2e27087d8e3868f8daeae1531d2f7e522ec06c',
    reference='e688829608b5c2b351426c7fa2033a9da2ed2132450bca4f77fe765196ad5dbe',
    installer='879d690ed2c0710078cb351c9482eace40188b7b8902b9236aa5798ddbd67d27',
    message_tools=MSI_UPDATE_2255.message_tools, collection='local-1215')
MSI_UPDATE_2269 = MsiBuild(
    revision='2d37d9187c717f32d2100b5fd269165bedfc8515',
    dvd='acbc0cadc48ca92f6ee438525df4e3f695dde4178705fddeb017e1bf822c8e15',
    manifest='d36453087a42f4786f165010ab5579a71a5b1aace865e7877b584f2df42dec6a',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='5bfeb40760cece0b20525effe3e867d336ec296eeb41624cab036bd49444df53',
    reference='1a12f37136f103f04c1155a3bbcb1e98b8fa99a08fbda66bec58e1fa2c98ed98',
    installer='87f3a0430a3b2a203011f21a6881c0fb4a68c696c7b21497780a5005502f8135',
    message_tools=MSI_UPDATE_2264.message_tools, collection='local-1215')
MSI_UPDATE_2273 = MsiBuild(
    revision='58d546665ad7dd1b74c445563b025ea3dc1974db',
    dvd='befa75bea9bfe9072284ec03ef71fb1dc34e675913088a9e4c2e8289b39f5c2e',
    manifest='4ea7169e5603934d7cf7f8d83b945161cfe05623736d5126f614857b60f4e0dc',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='5c435c93755ec04e463139aa3cdd3384d4c37a92dcf583a8f45065861b5b04e0',
    reference='21986280165ba8bb1fc3ce7676118a4608cdd23b82f89fa9845c80671bb86e8c',
    installer='ba9d23857294016c1ca555169c94cfc87d2253d8dac1fa5858b416f6ea816c59',
    message_tools=MSI_UPDATE_2269.message_tools, collection='local-1215')
MSI_UPDATE_2277 = MsiBuild(
    revision='f6ca516cc64acf0c6591f03946548c9c3cc12851',
    dvd='97c2e04c93c7ebcc87a85f5459a48cc11ec48c294b78aefa0a9c990061895c53',
    manifest='48d7639f9a39bb0a71264af9055cea5b83a478f9974cb1a351f233a87bc650ad',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='6d4d84bdcea7d970cc07540dacb60b7d6e6ce8526661e7eb7dce659d806243e3',
    reference='b327ce6a305d4f73f71f29c5ed10875d40621fae68bffa1df0ba4b9fdaa7c156',
    installer='6197a600202e71d8c5ee95127df84be1e9dba80edd5fcd2abbb38177c6112ed7',
    message_tools=MSI_UPDATE_2273.message_tools, collection='local-1215')
MSI_UPDATE_2302 = MsiBuild(
    revision='83b43f00850439d494ff33454609e686cacbaa27',
    dvd='fa50528f06d48ad8a9810fa5cd11f89b2b67323147fdac2e8f25df19bf18aac4',
    manifest='f7517dd444ebd39b17aa78e3e82c5a0658d4d2dee6d87f47beaa8bdfdf0a9efd',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='09862cbb1a964233a6342fa2777f4cbdc312fbab7eb78255e4e6a6da30726720',
    reference='267ec8325999b83c3e4c070146be13221b7b8fc56686de103004f95ebd01ae3d',
    installer='0451a7862f71d968b92a34a1b2ec98ec5506c1b904b1b813c59027e1199bf60e',
    message_tools=MSI_UPDATE_2277.message_tools, collection='local-1216')
MSI_UPDATE_2307 = MsiBuild(
    revision='ebfbe9f5d7c3e378711365d47216f0a448ed8cdc',
    dvd='89f05f7ec08137335f5cac02ae1a1e68ccf9aecc1d2812e0ad2c79f50abfc022',
    manifest='d37bd9fb07d8102b693992155eb1acafe92991de8a52c509f2f5d46963a88eea',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='1a51057c7a980f1cf42399bfec626534b69bf8a2de9e1373a6b657677a92af88',
    reference='a801b0bbb9acbc588a8f52e290f52551cdb9fa1fcc37c9b31d635deb84173264',
    installer='cbc0c78e52f67c6243b993cf1622315f4097c959d705d148faa442ec599d59b8',
    message_tools=MSI_UPDATE_2302.message_tools, collection='local-1216')
MSI_UPDATE_2313 = MsiBuild(
    revision='9bd98eb0b94a4d401a4d246d66b240247d0b6395',
    dvd='1d9c280a77826b776517e255b5983e768a4e71235dc0acdc810bc05ca97e783e',
    manifest='000fc123aa08b0f6cd8e8dd7224ab718d962fc0eaca03c9a79a18d8dc8a8ac6c',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='246bad1612e1b31163df4c112e917048000005b81b2ca262ee2ac822b6955cbc',
    reference='46c69bcbdbc8703e7426bc5e94a0f0c09dfc3a9824c22a9c83b78c3f0266d24c',
    installer='c4805eb99d126e6318c52c2f31ff09a78fc129aafd66e906b628e64904e86f15',
    message_tools=MSI_UPDATE_2307.message_tools, collection='local-1216')
MSI_UPDATE_2335 = MsiBuild(
    revision='bc7b7918849bf5d16f182fd3b583315599b774b5',
    dvd='b0bc1fc3ae8fa13053560484de1550c3064786a38421f3d95660d6bf7d50d294',
    manifest='6e7c0fe91cee937a3670f49d24c15379161b81c9dfcaf2861eb91864571e1c71',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='c2897b09587def96c2a58cb818705985370f635e9aae9ac08824398676e3a57e',
    reference='9605498972d6e7487dfc187f45168d7b161b00724dc17b630c2033ecb236c621',
    installer='76be7a46a7119eabb8bea41f5a8a308174244ff09436502c46c4948b7cfca810',
    message_tools=MSI_UPDATE_2313.message_tools, collection='local-1216')
MSI_UPDATE_2370 = MsiBuild(
    revision='d0e8d92e854256ad7416fcade700aa41049c9293',
    dvd='f7897e39a9cca391ac8610f956af3cd74fbecd8fa660d320702dbca45f39ae08',
    manifest='dd894efaa8d81168063f527f27ecf8a185b4449ce9b37f98a95a55e8af9a52a0',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b',
    reference='e8514d88cab71d65ae72ef2be2c480467b2ab5a9f3abcfcb81531cacd36770fb',
    installer='75c979b01b744e2f7109f7b68a0271dbb6e13f3208e9d754d773af9688ba4bb6',
    message_tools=MSI_UPDATE_2335.message_tools, collection='local-1217')
MSI_UPDATE_2395 = MsiBuild(
    revision='bcb582c189ec9a4f81e98ce75241614e716cdd5d',
    dvd='fd1945fc7117d082d6786b912ed32296613f63defbae73cc4a17f6b3d28ef0ae',
    manifest='7415121d7e2ba21e12c53d5ec4a5f2ac57e944e4da4322ca423a0c2c05004eba',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f',
    reference='f37a64624f8c9cd7bc03a71e5db9b0508f52370087a4b462e754ac841cd03956',
    installer='48fd844128e2589035d08d5692bb5e15adefb66f8f90e29035192a3adc15fd8f',
    message_tools=MSI_UPDATE_2370.message_tools, collection='local-1218')
MSI_UPDATE_2407 = MsiBuild(
    revision='6db1b8ece884a478711654c55f791936b1730699',
    dvd='569ec0adb6b97ffa47934277290edb1692a4fad2eeeb7b8d063acfedb5b0ddd1',
    manifest='9ccde06efc3b6fdd322f537c779dc090640894ab79a0b9bf3354432902bb6dbd',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='08a3b72167a356a07083cd7f862f8a119dfdd76bd64f27dab86ec1a6b209076d',
    reference='f9e6842d73cc936a996d919fbc052e68a69eb11dc56152903e23a07a21049b7e',
    installer='de9733b1ffb26c8f73268e80dc25796e5d4352450accbe7ba671cfc64900ce6c',
    message_tools=MSI_UPDATE_2395.message_tools, collection='local-1218')
MSI_UPDATE_2420 = MsiBuild(
    revision='56a250079d0ebbe4f2751c9714648ad801ea706e',
    dvd='6b328c5a2807307c9b46bea1e1e10466917ce4098bceac70096d95fc0a65a548',
    manifest='8ba9448f36259850c0d0606c079a6e72211ca22815f6879e10359abbcfdb2073',
    bootstrap='43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b',
    portable='0bd25c8d00eb58db765de5901c22c75f07f0e577ca781bdd97d5d9b2dd1ff0ee',
    reference='e0b4492bcf6bebcaff996ac71282c0d13f001f33f8085ea4df2303f214d03e7a',
    installer='103ff95f0f83706ca792c918c45ff35d583de570f19fb256d6639ca904f5b461',
    message_tools=MSI_UPDATE_2407.message_tools, collection='local-1218')
MSI_BUILDS = {build.revision: build for build in (
    MSI_BUILD, MSI_UPDATE_1965, MSI_UPDATE_2020, MSI_UPDATE_2028, MSI_UPDATE_2038, MSI_UPDATE_2061,
    MSI_UPDATE_2071, MSI_UPDATE_2079, MSI_UPDATE_2091, MSI_UPDATE_2105, MSI_UPDATE_2113, MSI_UPDATE_2126,
    MSI_UPDATE_2135, MSI_UPDATE_2138, MSI_UPDATE_2155, MSI_UPDATE_2162, MSI_UPDATE_2167, MSI_UPDATE_2171,
    MSI_UPDATE_2180, MSI_UPDATE_2182, MSI_UPDATE_2184, MSI_UPDATE_2187, MSI_UPDATE_2189, MSI_UPDATE_2190,
    MSI_UPDATE_2197, MSI_UPDATE_2209, MSI_UPDATE_2217, MSI_UPDATE_2222, MSI_UPDATE_2231,
    MSI_UPDATE_2237, MSI_UPDATE_2255, MSI_UPDATE_2264, MSI_UPDATE_2269, MSI_UPDATE_2273, MSI_UPDATE_2277,
    MSI_UPDATE_2302, MSI_UPDATE_2307, MSI_UPDATE_2313, MSI_UPDATE_2335, MSI_UPDATE_2370, MSI_UPDATE_2395,
    MSI_UPDATE_2407, MSI_UPDATE_2420)}
MSI_FILES = {'stdout.log', 'stderr.log', 'prototype.msi', 'build.json'}


def read(path):
    return json.loads(path.read_bytes())


def setup_boot_menu(path):
    with Image.open(path) as image:
        image.thumbnail((720,480))
        rgb=image.convert('RGB')
        thumbnail=hashlib.sha256(rgb.tobytes()).hexdigest()
        heading=hashlib.sha256(rgb.crop((80,10,632,125)).tobytes()).hexdigest()
    return (thumbnail=='4e591630832174fa0472847a202e5f42d753294d36922ca7f52adf6f54444c37'
            or heading=='9708ef26758c968a341a4a7fa49073b75322eb50aa3cd2726c3006cb11ef199b')


def extract_inputs(args, output, build):
    for path, digest in [(args.windows_iso, BOOT.ISO_SHA), (args.compiler_iso, build.dvd), (args.python, BOOT.PYTHON_SHA)]:
        if SHA(path) != digest:
            raise ValueError(f'Unexpected archived VM input {path.name}')
    drivers = [HERE/'guest_vm.py', HERE/'guest_session.ps1', VM/'guest_slot.py',
               VM/'desktop-connection/encrypted_disk.py', VM/'desktop-connection/install.py',
               VM/'desktop-connection/provision.ps1', VM/'desktop-connection/reserve_watch.py',
               VM/'core-worker/finish.ps1', VM/'core-worker/unattend.xml', VM/'publication-powercut/supervisor.py']
    options = {}
    if isinstance(build, MsiBuild):
        options.update(mode='msi-only', msiSha256=build.installer, bootstrapSha256=build.bootstrap)
    elif build.revision in CANDIDATES:
        drivers.append(HERE/'guest_media.py')
        options['sourceKitSha256'] = CANDIDATES[build.revision]['sources']
    if build.hosted_checkout:
        observer = runpy.run_path(str(HERE/'guest_checkout.py'))
        options['hostedCheckout'] = str(observer['HOSTED'])
        drivers.extend([HERE/'guest_checkout.py', HERE/'guest_checkout_layout.ps1'])
    if build.observe_cargo_outputs:
        drivers.extend([HERE/'cargo_outputs.ps1', HERE/'cargo_outputs.py', HERE/'coff_inputs.py'])
        options['observeCargoOutputs'] = True
    SAVE(output / 'inputs.json', dict(revision=build.revision, windowsIso=BOOT.ISO_SHA, dvd=build.dvd, python=BOOT.PYTHON_SHA,
                                     mediaReceipt=build.manifest, originalPackage=build.portable, packageReceipt=build.reference,
                                     memoryMiB=args.ram, user='ifw-ui', network='none',
                                     drivers={str(p.relative_to(HERE.parents[4])):SHA(p) for p in drivers}, **options))


def partition_answer(path):
    ns = 'urn:schemas-microsoft-com:unattend'
    wcm = 'http://schemas.microsoft.com/WMIConfig/2002/State'
    ET.register_namespace('', ns)
    ET.register_namespace('wcm', wcm)
    def tag(name):
        return f'{{{ns}}}{name}'
    tree = ET.parse(path)
    disk = tree.find('.//' + tag('DiskConfiguration') + '/' + tag('Disk'))
    create, modify = disk.find(tag('CreatePartitions')), disk.find(tag('ModifyPartitions'))
    if (disk.findtext(tag('DiskID')) != '0' or disk.findtext(tag('WillWipeDisk')) != 'true'
            or [e.findtext(tag('Order')) for e in create] != ['1','2','3']
            or create[-1].findtext(tag('Extend')) != 'true'
            or tree.findtext('.//' + tag('InstallTo') + '/' + tag('PartitionID')) != '3'):
        raise ValueError('Unexpected disposable Windows setup partition layout')
    create[-1].remove(create[-1].find(tag('Extend')))
    ET.SubElement(create[-1], tag('Size')).text = '32768'
    for parent, element, values in [
        (create,'CreatePartition',dict(Order='4',Type='Primary',Size='8192')),
        (create,'CreatePartition',dict(Order='5',Type='Primary',Extend='true')),
        (modify,'ModifyPartition',dict(Order='3',PartitionID='4',Format='NTFS',Label='IFWCHECKOUT',Letter='W')),
        (modify,'ModifyPartition',dict(Order='4',PartitionID='5',Format='NTFS',Label='IFWRecovery',
                                        TypeID='de94bba4-06d1-4d40-a16a-bfd50179d6ac')),
    ]:
        entry = ET.SubElement(parent,tag(element),{f'{{{wcm}}}action':'add'})
        for name, value in values.items():
            ET.SubElement(entry,tag(name)).text = value
    tree.write(path, encoding='utf-8', xml_declaration=True)


def session_script(token, build):
    template = (HERE/'guest_session.ps1').read_text()
    bootstrap = build.bootstrap if isinstance(build, MsiBuild) else ''
    # Keep every other session byte-identical to the ordinary cold-build script.
    marker = '    # @CARGO_OUTPUTS@\n'
    if template.count(marker) != 1:
        raise ValueError('Missing or ambiguous Cargo observer location')
    observation = ''
    if build.observe_cargo_outputs:
        from cargo_outputs import REVISIONS
        if build.revision not in REVISIONS or not build.capture_coff or not build.hosted_checkout:
            raise ValueError('The extra archive check requires a supported compiler guest')
        observation = (HERE/'cargo_outputs.ps1').read_text(encoding='ascii')
    template = template.replace(marker, observation)
    return (template.replace('@VOLUME_TOKEN@', token).replace('@INPUTS_SHA@', build.manifest)
            .replace('@MSI_BOOTSTRAP_SHA@', bootstrap))


def seed(work, python, build):
    folder = work/'seed'
    folder.mkdir()
    DESKTOP['answer'](folder, True)
    if build.hosted_checkout:
        partition_answer(folder/'Autounattend.xml')
        shutil.copyfile(HERE/'guest_checkout_layout.ps1', folder/'guest_checkout_layout.ps1')
    FAT['create_evidence_disk'](work, folder)
    token = (folder/'BOUND.ID').read_text(encoding='ascii')
    session = session_script(token, build)
    (folder/'session.ps1').write_text(session,encoding='ascii')
    parent = VM/'desktop-connection'
    shutil.copyfile(parent/'clear-logon.ps1',folder/'clear-logon.ps1')
    shutil.copyfile(VM/'core-worker/finish.ps1',folder/'finish.ps1')
    shutil.copyfile(parent/'provision.ps1',folder/'desktop-provision.ps1')
    shutil.copyfile(python,folder/'python.zip')
    start_provision = "& (Join-Path $PSScriptRoot 'desktop-provision.ps1')\n"
    if build.hosted_checkout:
        # Locate the provisioning DVD again after assigning the checkout volume.
        start_provision = (". (Join-Path $PSScriptRoot 'guest_checkout_layout.ps1')\n"
                           "$seed = Initialize-HostedCheckout\n"
                           "& (Join-Path $seed 'desktop-provision.ps1')\n")
    (folder/'provision.ps1').write_text(
        "$ErrorActionPreference='Stop'\n"
        "$account = Get-LocalUser -Name ifw-ui\n"
        "New-Item -ItemType Directory 'C:\\q' | Out-Null\n"
        "& icacls.exe 'C:\\q' /grant ('*'+$account.SID.Value+':(OI)(CI)M') | Out-Null\n"
        "if ($LASTEXITCODE) { throw 'Cannot give the test account a fresh build directory.' }\n"
        + start_provision, encoding='ascii')
    DESKTOP['make_dvd'](work/'seed.iso','IFWGUISEED',folder)
    shutil.rmtree(folder)
    return token


def qemu(work, os_iso, compiler_iso, disk, ram):
    bios = BOOT.FIRMWARE
    shutil.copyfile(bios/'OVMF_VARS_4M.qcow2',work/'uefi.qcow2')
    return ['qemu-system-x86_64','-name','ifw-desktop-connection','-nodefaults','-no-user-config',*disk.qemu_args,
            '-machine','q35,accel=kvm','-cpu','host,hv-relaxed=on,hv-vapic=on,hv-time=on','-smp','2','-m',f'{ram}M',
            '-nic','none','-display','none','-device','VGA,vgamem_mb=16','-device','qemu-xhci','-device','usb-tablet',
            '-drive',f'if=pflash,unit=0,format=qcow2,readonly=on,file={bios}/OVMF_CODE_4M.qcow2',
            '-drive','if=pflash,unit=1,format=qcow2,file=uefi.qcow2',
            '-drive','if=none,id=os,discard=unmap,detect-zeroes=unmap,'+disk.drive,
            '-device','ide-hd,drive=os,bus=ide.0,bootindex=1',
            '-drive',f'if=none,id=install,format=raw,media=cdrom,readonly=on,file={os_iso}',
            '-device','ide-cd,drive=install,bus=ide.1,bootindex=2',
            '-drive','if=none,id=seed,format=raw,media=cdrom,readonly=on,file=seed.iso',
            '-device','ide-cd,id=seed-disc,drive=seed,bus=ide.2',
            '-drive',f'if=none,id=compiler,format=raw,media=cdrom,readonly=on,file={compiler_iso}',
            '-device','ide-cd,drive=compiler,bus=ide.3',
            '-drive','if=none,id=result,format=raw,cache=writethrough,file=msi-results.fat',
            '-device','usb-storage,drive=result,removable=on',
            '-qmp','unix:monitor.sock,server=on,wait=off','-serial','file:serial.log',
            '-chardev','socket,id=console,path=console.sock,server=on,wait=off',
            '-mon','chardev=console,mode=control',
            '-serial','unix:finish.sock,server=on,wait=off']


def native(args, work, output, disk, slot_fd, token, build):
    argv = qemu(work,args.windows_iso,args.compiler_iso,disk,args.ram)
    slot = SHARED['SLOT']
    slot.validate(argv)
    argv.extend(['-add-fd',f'fd={slot_fd},set=0,opaque=ifw-guest-slot'])
    SAVE(output/'qemu.json',argv)
    with SHARED['supervised_guest'](argv,work,'cold-build',slot_fd) as (proc,_), ExitStack() as stack:
        # With an encrypted disk the existing guard pins this precise QEMU pidfd.
        guard = stack.enter_context(DESKTOP['independent_guard'](work,output,proc.pid,disk))
        start=time.monotonic()
        while not (work/'monitor.sock').exists():
            if proc.poll() is not None or time.monotonic()-start>20:
                raise RuntimeError('The isolated QEMU monitor did not start')
            time.sleep(.2)
        monitor=DESKTOP['Monitor'](work,output,stack)
        size=monitor.call('query-memory-size-summary')
        if size!={'base-memory':args.ram*1024**2,'plugged-memory':0}:
            raise RuntimeError('Unexpected Windows guest memory')
        disks=monitor.call('query-block')
        drives={d.get('device'):d['inserted'] for d in disks if 'inserted' in d}
        if (not all(drives[n]['ro'] for n in ('install','seed','compiler')) or drives['os']['ro']
                or drives['os']['image'].get('backing-filename') or drives['result']['ro']):
            raise RuntimeError('Unexpected boot disk or writable input medium')
        SAVE(output/'devices.json',dict(memory=size,devices=disks))
        result=None
        started=None
        ejected=False
        shutdown=None
        fw_key=False
        next_sample=0
        next_screen=0
        setup_key=False
        with (output/'resources.jsonl').open('x') as history:
            while time.monotonic()-start<100*60:
                elapsed=time.monotonic()-start
                lines=(work/'serial.log').read_bytes().decode('utf-8',errors='replace').splitlines()
                if not fw_key and any('DVD-ROM' in line and 'starting' in line for line in lines):
                    for _ in range(4):
                        monitor.call('send-key',{'keys':[{'type':'qcode','data':'ret'}]})
                        time.sleep(.4)
                    fw_key=True
                elif elapsed<9:
                    monitor.call('send-key',{'keys':[{'type':'qcode','data':'spc'}]})
                if any(line.startswith('IFW-DESKTOP RELEASE-SEED') for line in lines) and not ejected:
                    monitor.call('eject',{'id':'seed-disc','force':True})
                    (work/'seed.iso').unlink()
                    ejected=True
                if started is None:
                    reports=[line[15:] for line in lines if line.startswith('IFW-COLD START ')]
                    if reports:
                        started=json.loads(reports[-1])
                        if (not ejected or started['token']!=token or started['inputsSha256']!=build.manifest
                                or started['username'].lower()!='ifw-ui' or started['administrator'] is not False
                                or started['session']<1 or started['build']!=26100 or not re.fullmatch(r'S-1-5-21-(\d+-){3}\d+',started['sid'])):
                            raise ValueError('Wrong guest, account, medium or session')
                        SAVE(output/'standard-account.json',started)
                if shutdown is None:
                    done=[line.removeprefix('IFW-COLD FINISHED ') for line in lines if line.startswith('IFW-COLD FINISHED ')]
                    error=[line for line in lines if line.startswith(('IFW-COLD ERROR ','IFW-DESKTOP ERROR '))]
                    if done or error:
                        result=json.loads(done[-1]) if done else None
                        if result is not None and (not started or result['actor']!=started):
                            raise ValueError('Final serial result does not identify this user')
                        acknowledged=BOOT.request_guest_shutdown(work)
                        if not acknowledged:
                            monitor.call('system_powerdown')
                        SAVE(output/'shutdown-request.json',dict(acknowledged=acknowledged,error=error))
                        shutdown=time.monotonic()
                if proc.poll() is not None or shutdown is not None:
                    try:
                        monitor.drain()
                    except (ConnectionResetError,BrokenPipeError):
                        pass
                if proc.poll() is not None:
                    events=[r['data'] for r in map(json.loads,(output/'qmp.jsonl').read_text().splitlines()) if r['event']=='SHUTDOWN']
                    if proc.returncode or guard.wait(timeout=5) or not any(e.get('guest') and e.get('reason')=='guest-shutdown' for e in events):
                        raise ValueError('Windows did not power off cleanly')
                    SAVE(output/'shutdown.json',dict(exitCode=proc.returncode,events=events))
                    return result
                if shutdown and time.monotonic()-shutdown>110:
                    raise TimeoutError('Windows did not finish shutting down')
                if elapsed>=next_sample:
                    print(json.dumps(dict(seconds=round(elapsed),hostAvailable=BOOT.available(),**disk.sample())),
                          file=history,flush=True)
                    next_sample=elapsed+15
                if started is None and shutdown is None and elapsed>=next_screen:
                    monitor.call('screendump',{'filename':str(work/'setup.ppm')})
                    if not setup_key and setup_boot_menu(work/'setup.ppm'):
                        monitor.call('send-key',{'keys':[{'type':'qcode','data':'ret'}]})
                        setup_key=True
                        SAVE(output/'setup-menu.json',dict(confirmedWindowsSetup=True, seconds=round(elapsed)))
                    next_screen=elapsed+20
                time.sleep(.7)
    raise TimeoutError('The guest did not return a result by the build deadline')


def check_link_indexes(directory):
    """Bind the two guest relinks to the actual returned PEs and original linker."""
    roles = ('worker', 'desktop')
    with zipfile.ZipFile(directory/'coff.zip') as archive:
        if sorted(archive.namelist()) != sorted(f'{role}/index.json' for role in roles):
            raise ValueError('Unexpected guest COFF index members')
        summary = {}
        for role in roles:
            index = json.loads(archive.read(f'{role}/index.json'))
            if (index['imageSha256'] != SHA(directory/(role+'.exe'))
                    or index['linkerSha256'] != read(directory/(role+'.json'))['codegen']['linkerSha256']
                    or not index['orderedResponse'] or not index['rawResponseLines']
                    or set(index['capturedFileOrder']) != set(index['files']) or not index['files']):
                raise ValueError('Unbound guest COFF index: '+role)
            summary[role] = dict(image=index['imageSha256'], linker=index['linkerSha256'],
                                 capture=index['captureSha256'], inputs=len(index['files']))
    return summary


def message_comparison(log, receipt, build):
    """Require the separate message DLL comparison on media that rebuild the resource."""
    prefix = b'IFW-MSI-MESSAGE '
    with log.open('rb') as stream:
        rows = [line for line in stream if line.startswith(prefix.rstrip())]
    if len(rows) != 1 or not rows[0].startswith(prefix):
        raise ValueError('Missing or repeated MSI message comparison')
    record = json.loads(rows[0][len(prefix):])
    original = receipt['eventMessages']
    if (not isinstance(record, dict)
            or set(record) != {'revision', 'dllSha256', 'originalReceiptSha256', 'rebuiltReceiptSha256',
                               'toolSha256', 'matchedExceptToolPaths'}
            or record['revision'] != build.revision or record['dllSha256'] != original['sha256']
            or record['originalReceiptSha256'] != original['compilerSha256']
            or not isinstance(record['rebuiltReceiptSha256'], str)
            or not re.fullmatch('[a-f0-9]{64}', record['rebuiltReceiptSha256'])
            or record['toolSha256'] != dict(build.message_tools) or record['matchedExceptToolPaths'] is not True):
        raise ValueError('The MSI message resource comparison differs from the original build')
    return record


def readback_msi(dest, report, reference, build):
    """Require the original installer and receipt, even if COM1 reports success."""
    if (type(report['exitCode']) is not int or report['exitCode'] != 0
            or report['actor'].get('mode') != 'msi-only'
            or report['actor'].get('inputsSha256') != build.manifest):
        raise ValueError('The MSI packaging session did not finish successfully')
    if SHA(reference) != build.reference or SHA(dest/'build.json') != build.reference:
        raise ValueError('The returned MSI receipt differs from the original build')
    receipt = read(dest/'build.json')
    digest = SHA(dest/'prototype.msi')
    if (receipt['revision'] != build.revision or receipt['architecture'] != 'x64'
            or receipt['archiveSha256'] != build.portable or digest != build.installer
            or receipt['sha256'] != digest or receipt['repeatedSha256'] != digest):
        raise ValueError('The independently linked MSI differs from the original package')
    result = dict(revision=build.revision, mode='msi-only', standardAccount=report['actor'],
                  originalPortableSha256=build.portable, nativeMsiSha256=digest, expectedMsiSha256=build.installer,
                  nativeMsiByteIdentical=True, buildReceiptSha256=build.reference, files=report['files'])
    if build.message_tools:
        result['eventMessages'] = message_comparison(dest/'stdout.log', receipt, build)
    return result


def readback(work, output, report, token, reference, build):
    dest=output/'returned'
    dest.mkdir()
    disk=work/'msi-results.fat'
    def copy(name):
        subprocess.run(['mcopy','-i',disk,'::'+name,dest/name],check=True,capture_output=True)
    copy('BOUND.ID')
    if (dest/'BOUND.ID').read_text()!=token:
        raise ValueError('The returned output disk differs from the private guest binding')
    if not report:
        raise ValueError('No completed build reported on COM1')
    copy('guest.json')
    expected_files = MSI_FILES if isinstance(build, MsiBuild) else GUEST_FILES | ({'coff.zip'} if build.capture_coff else set())
    if build.hosted_checkout:
        expected_files.add('checkout.json')
    if build.observe_cargo_outputs:
        import cargo_outputs
        expected_files.update(cargo_outputs.FILES)
    if read(dest/'guest.json')!=report or not set(report['files']) <= expected_files:
        raise ValueError('Guest report differs between COM1 and the closed output disk')
    for name,value in report['files'].items():
        copy(name)
        if SHA(dest/name)!=value:
            raise ValueError('Guest readback hash differs: '+name)
    if build.hosted_checkout and 'checkout.json' in report['files']:
        runpy.run_path(str(HERE/'guest_checkout.py'))['verify'](read(dest/'checkout.json'), build.revision)
    if build.capture_coff and 'coff.zip' in report['files']:
        SAVE(output/'coff-indexes.json', check_link_indexes(dest))
    if not expected_files <= set(report['files']):
        raise RuntimeError('The Windows build stopped before it could return every artifact. See the saved logs.')
    if isinstance(build, MsiBuild):
        return readback_msi(dest, report, reference, build)
    ref=read(reference)
    if build.revision in CANDIDATES:
        expected = CANDIDATES[build.revision]
        if (SHA(reference) != build.reference or ref['revision'] != build.revision
                or read(dest/'smoke.json')['sourceKit'] != expected['sources']
                or read(dest/'sources.json')['revision'] != build.revision
                or read(dest/'sources.json')['target'] != 'x86_64-pc-windows-msvc'):
            raise ValueError('Restored Windows inputs differ from the selected candidate')
    comparison=read(dest/'pe.json')
    native_result=read(dest/'result.json')
    if set(comparison)!=set(PROGRAMS) or native_result['programs']!=comparison or native_result['revision']!=build.revision:
        raise ValueError('The native result does not cover the expected three programs')
    for role, name in PROGRAMS.items():
        fresh=SHA(dest/(role+'.exe'))
        expected=ref['entries'][name]
        original_receipt=name[:-4]+'-compiler.json'
        if (fresh!=expected or comparison[role]!={'expected':expected,'actual':fresh,'identical':True}
                or SHA(dest/(role+'.json'))!=ref['entries'][original_receipt]):
            raise ValueError('Native program or compiler receipt differs: '+role)
    guest_zip=SHA(dest/'portable.zip')
    expected_members={f'immich-folder-watch-windows-x64/{name}':value for name,value in ref['entries'].items()}
    sums=''.join(f'{value}  {name}\n' for name,value in sorted(ref['entries'].items())).encode('utf-8')
    expected_members['immich-folder-watch-windows-x64/SHA256SUMS']=hashlib.sha256(sums).hexdigest()
    with zipfile.ZipFile(dest/'portable.zip') as archive:
        members={n:hashlib.sha256(archive.read(n)).hexdigest() for n in archive.namelist()}
        member_count=len(archive.infolist())
    if member_count!=len(expected_members) or members!=expected_members:
        raise ValueError('The contents of the returned native portable ZIP differ')
    native_zip_matches=guest_zip==build.portable
    if (native_result['package']['actual']!=guest_zip or native_result['package']['identical']!=native_zip_matches
            or native_result['package']['sameUncompressedMembers'] is not True
            or native_result['compilerJobs']!=1 or native_result['cpu'].lower() not in ('amd64','x86_64')
            or native_result['sourcesSha256']!=SHA(dest/'sources.json') or read(dest/'smoke.json')['compilerJobs']!=1
            or type(report['exitCode']) is not int or report['exitCode'] != (0 if native_zip_matches else 1)):
        raise ValueError('Guest package or process status differs from the independent readback')
    result = dict(revision=build.revision,sourceCheck=read(dest/'sources.json'),rawNativeImages=comparison,
                nativeZipSha256=guest_zip,expectedZipSha256=build.portable,nativeZipByteIdentical=native_zip_matches,
                allReturnedMembersIdentical=True,standardAccount=report['actor'],files=report['files'])
    if build.observe_cargo_outputs:
        result['cargoOutputs'] = cargo_outputs.verify(dest, build.revision)
    return result

def repack_native_output(directory, build):
    # The qualified ZIP was assembled on Linux from Windows compiler archives.
    # Preserve the guest's verdict separately when the native ZIP compressor
    # encodes identical members differently, then replay that original boundary.
    original = build.base/build.isolated
    repo = original/'replay/project'
    if (subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip() != build.revision
            or SHA(original/'kit/reference/portable-package.json') != build.reference):
        raise ValueError('The restored checkout or package reference differs from the original build')
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'tools/rust-qa', 'rust'], cwd=repo, check=True)
    repack = directory/'host-package'
    repack.mkdir()
    programs = repack/'programs'
    programs.mkdir()
    for role, receipt in [('desktop','compiler.json'),('worker','build.json'),('starter','launcher-compiler.json')]:
        shutil.copyfile(directory/'returned'/(role+'.exe'), programs/PROGRAMS[role])
        shutil.copyfile(directory/'returned'/(role+'.json'), programs/receipt)
    return runpy.run_path(str(HERE/'guest_media.py'))['package_from_build'](
        build.revision, repo, programs, original/'kit', repack, {**os.environ,'CARGO_NET_OFFLINE':'true'})


def arguments(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--revision', choices=BUILDS, default=REV, help='exact product revision to rebuild')
    mode.add_argument('--msi-only', nargs='?', const=MSI_BUILD.revision, choices=MSI_BUILDS,
                      help='relink a pinned x64 MSI from its original payload (default 77569b9f)')
    parser.add_argument('--windows-iso',type=Path,required=True)
    parser.add_argument('--compiler-iso',type=Path,required=True)
    parser.add_argument('--python',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--ram',type=int,choices=(3072,4096),default=3072)
    parser.add_argument('--hosted-checkout',action='store_true',help='use the independent 589014bd D: checkout diagnostic')
    parser.add_argument('--observe-cargo-outputs', action='store_true',
                        help='also read the presser and libc target libraries after a supported compiler build')
    parser.add_argument('--prepare-only',action='store_true',help='check original inputs and prepare disposable media without a guest')
    args=parser.parse_args(argv)
    if args.hosted_checkout and args.revision != CURRENT_REV:
        parser.error('--hosted-checkout is qualified only for the 589014bd comparison')
    if args.observe_cargo_outputs:
        from cargo_outputs import REVISIONS
        if args.msi_only or args.revision not in REVISIONS:
            parser.error('--observe-cargo-outputs requires a supported compiler guest')
    return args


def main():
    args=arguments()
    for key in ('windows_iso','compiler_iso','python','output'):
        setattr(args,key,getattr(args,key).resolve())
    os.umask(0o077)
    args.output.mkdir(parents=True,exist_ok=False)
    build=HOSTED_DIAGNOSTIC if args.hosted_checkout else BUILDS[args.revision]
    if args.msi_only:
        build=MSI_BUILDS[args.msi_only]
    if args.observe_cargo_outputs:
        build = replace(build, observe_cargo_outputs=True)
    reference=build.reference_path
    if SHA(reference)!=build.reference:
        raise ValueError('Unexpected original native package reference')
    extract_inputs(args,args.output,build)
    lifecycle={}
    with tempfile.TemporaryDirectory(prefix='ifw-cold-',dir='/tmp') as tmp:
        work=Path(tmp)
        if not args.prepare_only:
            DESKTOP['encrypted_headroom'](work,guest_ram_mib=args.ram)
        token=seed(work,args.python,build)
        if args.prepare_only:
            SAVE(args.output/'preparation.json',dict(seedCreated=(work/'seed.iso').is_file(),
                 fatBytes=(work/'msi-results.fat').stat().st_size,guestStarted=False))
            return
        try:
            with SHARED['SHARED']['shared_slot'](SHARED['SLOT']) as fd:
                with DISK['encrypted_disk'](work,lifecycle) as backing:
                    try:
                        report=native(args,work,args.output,backing,fd,token,build)
                    finally:
                        if (work/'serial.log').exists():shutil.copyfile(work/'serial.log',args.output/'serial.log')
                result=readback(work,args.output,report,token,reference,build)
        finally:
            SAVE(args.output/'encrypted-disk.json',lifecycle)
    if not lifecycle.get('keyDestroyed') or not lifecycle.get('removed') or work.exists():
        raise ValueError('The private Windows guest did not release its temporary storage')
    if not args.msi_only and not result['nativeZipByteIdentical']:
        result['originalPackagingHost'] = repack_native_output(args.output,build)
    SAVE(args.output/'verified.json',result)
    print(args.output/'verified.json',SHA(args.output/'verified.json'))
    if not args.msi_only and not result['nativeZipByteIdentical'] and not result['originalPackagingHost']['identical']:
        raise SystemExit('The images and members matched but both ZIP containers differed')


if __name__=='__main__':
    def stop(signum,frame):
        raise InterruptedError(f'Stop requested: {signum}')
    signal.signal(signal.SIGTERM,stop)
    main()
