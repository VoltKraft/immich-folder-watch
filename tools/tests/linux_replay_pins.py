"""Independent Linux x64 build receipts for the two private replay workflows."""
from typing import NamedTuple


CONTROL = 'cf96c667483b4b6d4bffa360eac7872e8fbd4976'
CANDIDATE = '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d'
ARCHIVED = '6fb3f71156456944769cf20107ff49a8e343a022'
ARCHIVE = 'portable/immich-folder-watch-linux-x64.tar.gz'
RECEIPT = 'flatpak/build.json'
BUNDLE = 'flatpak/immich-folder-watch.flatpak'


class ArchiveInput(NamedTuple):
    run: int
    artifact: int
    manifest: str
    sha256: str


# Add the source archive and its three measured outputs before moving a workflow selector.
INPUTS = {
    '6fb3f71156456944769cf20107ff49a8e343a022': ArchiveInput(
        49075586581, 16660377383, 'candidate-6fb3f711.sha256',
        '3af03ac5ed2579c0ac590215b9c89d70e1fe8dd55f881b2d689e6abab8648ca1'),
    'b97c7ae074d6597b6717e45e9852e2de5000a122': ArchiveInput(
        49072751012, 16659186451, 'candidate-b97c7ae0.sha256',
        'ab3caee9e9a4aa4c85d86f9de350240ef9e69bc00d0535b6d6db857e7a2c78a2'),
    '9c2f55657fc4bab7fcbfaaf87162adfb2e9d042b': ArchiveInput(
        49067672107, 16656868007, 'candidate-9c2f5565.sha256',
        '186e61d4bf4d7b2bf80faf2d6753e2eccd25eb6e439a0743dd4acc14994907a9'),
    '63f546602b673800b9d31085280aeb6a538350cf': ArchiveInput(
        49065229293, 16656355567, 'candidate-63f54660.sha256',
        '491a4e864875ecd940641fc1faf621ebcd1d1e84d1a979d4cf1f4367c1bb4d61'),
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06': ArchiveInput(
        49061683254, 16654820179, 'candidate-dab7a4d5.sha256',
        '5af61cc5d301b6ba46724a0af2f3962dfe817b88121ec9cda914ec6e781bd872'),
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e': ArchiveInput(
        49057693996, 16652119149, 'candidate-77569b9f.sha256',
        '54339548c5102389d81e2e0ef81d505af185fec3b614338e0c9fcc0c1f80de70'),
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b': ArchiveInput(
        49053375320, 16650174811, 'candidate-0bbaf0d7.sha256',
        'f0a584c5cc96cacf7c90fa87c2e3a729f6a1750fb3050461bbf6f4530849bccf'),
    '08551812640401294e09668d7d0e70f6f52bc3ea': ArchiveInput(
        49049565816, 16649356631, 'candidate-08551812.sha256',
        '9e9f69feefd8853659d88e6dd9bae3301331b24630f8ae8c18c6fc0e6405eec8'),
    '448d53b9d669cf6046438e48acc4ed4a20e4ef50': ArchiveInput(
        49047051265, 16648495572, 'candidate-448d53b9.sha256',
        'bb58b9db2744706ff839ee7607f67bf3f6c91f27981fdb77f11476379b7b04ad'),
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d': ArchiveInput(
        49001733318, 16629250490, 'candidate-archives.sha256',
        '9f8e14848a10a0f43e159c39556e572d3974bc9fb683b95ce8840b4af8146676'),
    'a531bdfd6b57fc6ccd0288ec58f2847142db4e78': ArchiveInput(
        49039754185, 16644803273, 'candidate-a531bdfd.sha256',
        '4c4bcc42e1cac06639774f7d4d5658c14d701a17114627a57399ec14c3ed90bd'),
}

OUTPUTS = {
    '6fb3f71156456944769cf20107ff49a8e343a022': (
        '41344b3e0ebb562e2367d86fb952a18e0047bb40408ec860e0e9b40840d7173e',
        'dfb4400b62a11754a5c9c6e3e39a1d8bb5915649852ae1e57f32b1a15e8077af',
        'e8baf0e9e88ddd11c1b7e656ccaee03702b935afd75fe267266f657a1776330b'),
    'b97c7ae074d6597b6717e45e9852e2de5000a122': (
        '6588f9bd919268bdcaf88882808543f6fa2527097bdae2272c3be126e3697ca7',
        'ea352212a1549315f5c7033750eff0d519b39063a67b4b406cb6ba5b0705174a',
        '10bdcfad312977013243d4f4b535d91c833a1243c6167137022d6e451eb2ecfb'),
    '9c2f55657fc4bab7fcbfaaf87162adfb2e9d042b': (
        '4440d50bfc639023c5ad606b8fc6b70d52bff255c405ca32f51830f1f65b6157',
        '8ac79e7dbb93483bef09ea0b87875d5488fe99aa076b9d5965c8327dbf77095c',
        '895ddf26d11f0baaecf8240cb247f3283d8be101f203482710a36b49c6bc0b31'),
    '63f546602b673800b9d31085280aeb6a538350cf': (
        '2bce5d85ac086ea78aeff6e435ee6403e68fa4ff113c13ad6fb3d7f6c65bf7fd',
        'd2f18926b044455c9acf4e2e7c424088049e03d751aef8238960ca8754205e71',
        'e2ee201b604042f383d39c4ca35d8c3b9caf909dca30ecadc106847144193f6e'),
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06': (
        '2cf8fc5a516ec9d64b54b4584f8196dff2b8d5b1b48b9522a97813e5c0d0732b',
        '8645e7cace462bb655f700d45022ea2ec262c02acd1659876fdaf7abd9c27cc2',
        '0e3709d3657b3a9a2f35110b27c88c185aeecd703848f7022347664665e6f745'),
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e': (
        'b640c77c2116a2edcc1563f6a409c058f161e1afcf986840008a0e68734be204',
        'e41b39013ded9f0bfe6201379a24bd14bfee7326978830905d57753ee885bf6a',
        '305da79db3d01f5a3f32e10697efe38b173a5035c6201d21d9f145d40d08e2f3'),
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b': (
        'ea0da6ffbdc185d1e3da61194fe05c450b011d6f32e32cb6c2f300b464ea1833',
        '7c735bdde356dd035598a9b7dce13b993b3229b131dfb9bbc46d40f8c2819c9d',
        'e8ba3f8693f253481081ac69cb8b14b9124623a58e903d221b73c7322cb9a3ca'),
    '08551812640401294e09668d7d0e70f6f52bc3ea': (
        '28ba831822c189ba623b7efcd2bb7bd9c7a44dc31061336f35537eb4789c336d',
        '0ba0ee5b9ff3c6eb9aa379eabe1ecf0349c7eac292cb8578609f41c69863125d',
        'a38ab60588e35587c0dfe4d51827aee614fbe18bcfcf9a94f8831d326e441b53'),
    '448d53b9d669cf6046438e48acc4ed4a20e4ef50': (
        '045fe54acf1f0859759036b91a8a668544af3c593538b0461706b779e6ebae94',
        'a4e172464b204ec718d89b76f1ef4b62ba120e8c33ad540f20214f9920a55ca1',
        '8e0147575a894bff273c1b1e212ef348f7c20f765167db92816b92c540ad363a'),
    'cf96c667483b4b6d4bffa360eac7872e8fbd4976': (
        'e4d92b4fdf8974b2ce0562eed0b7b0ebc73c48e99f943a0b8499de7ff42b3281',
        'b05be41f76be4dc108395f34f79568672d119fec159f11a16053b99aeb9d1141',
        'e3e457cb315c0c7872d7394c094b6867547fcb37e49c4aaaad37cc10a98070a4'),
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d': (
        'b32341b8b740d0f217963ba171a928713ecd777223423aae62d189cb527f3ae5',
        'c3c471b7184c65161e502e3c3422372828eedbeaa4fb6bdb88c01b5a6828a8e3',
        'e929ab3d70ebd9ebf2d841dd279d3c1e7f9b4d6d8ff89c3b66ed9e8d5e89f840'),
    'a531bdfd6b57fc6ccd0288ec58f2847142db4e78': (
        'ee93096b622cee9efe10d7158ad994c817a742c24f4a447d2ce44f4f604bff31',
        'd76bc34d6012256eeca432f06c6468d45f5dfab83ba5e534d6a6c7142a244db3',
        'ef401e5ffdefda580fad7abf8ba3373fdf342b31ba4f2eca940c43ef45661216'),
}


def checksum_block(revision):
    files = zip(OUTPUTS[revision], (ARCHIVE, RECEIPT, BUNDLE), strict=True)
    lines = [f'{digest}  {name}' for digest, name in files]
    return '\n'.join(["sha256sum --strict --check - <<'SUMS'", *lines, "SUMS"])
