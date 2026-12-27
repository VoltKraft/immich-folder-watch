"""Windows x64 desktop pairs for standard-console observations."""

STOP_FIX = '07e3a7efc245916cccf2236985b6cb91d56fd93c'
STOP_FIX_PACKAGE = 'b18bc0836512834a78d5a35eb29cf0c9218e8fcb8c8ff4de5e815f67096d609f'
STOP_FIX_PAIR = {'immich-folder-watch.exe': 'b07cea3074b0fab14cc95c02c14f0fb63d4d0756b1a2a166655fda0856e78fb7',
                 'immich-folder-watch-worker.exe': 'bde4a2757a3d10119f9241c9fe38fca0ac475712a20dc05be27e95b72d42c5c3'}

# First source-built WiX package.
PREVIOUS_MSVC = '0caf81653c615fa148419f7e68d19b46aa8a39ba'
PREVIOUS_MSVC_PACKAGE = '018fc3ae3b3668e01b55553a065157d7dc416f565f2c3716f7a932fe328a1348'
PREVIOUS_MSVC_PAIR = {'immich-folder-watch.exe': 'b967de412aea1b4e87f00f6360903e79b88ce797dc7e7a5614092b9d8a9e7859',
                      'immich-folder-watch-worker.exe': 'ca9d1eacad337726b5243a07c24b0c4e1f1d0346df868b20873471e11505573d'}

# First LLVM-MinGW product.
FIRST_MINGW = 'af03720db80a6bea63d3183c8def3a8851b4f468'
FIRST_MINGW_PACKAGE = '1bf61ddd60de03bd68c4dc9e51917e889dd453d37d91bb616116378474a8105d'
FIRST_MINGW_PAIR = {'immich-folder-watch.exe': '1e53f114ddd5cd4484321454d99328c1fd091a8b1fd952489b240efdb804d893',
                    'immich-folder-watch-worker.exe': '13cae3f99c26895c2604b1b0de7ccef5a9191471c255095b18190e348189922b'}

# Last candidate with an external division notice.
RUNTIME_CREDITS = 'c77a5a00379ad3899d7860458a85ad81f07f77d2'
RUNTIME_CREDITS_PACKAGE = '93571566818f82bcd888545c485675085a607e3450ea3aebc7053ad8a8641fb6'
RUNTIME_CREDITS_PAIR = {'immich-folder-watch.exe': 'a317e5e7d9ece0b9a8ccc5148da70ddefd5b6ab0ecf74caa6ac999a8ebb239cd',
                        'immich-folder-watch-worker.exe': '527050a12ec65331b7b684056372801b890bd2238adb36f6e01ff26a176262ac'}

# First x64 candidate with the division notice in the portable and installed archives.
DIVISION = '35097ab0763ca096a4f72f31693caed26507bf6c'
DIVISION_PACKAGE = 'bec73d5dcb9fbfe94b649ccc6e013b4f160e2572910a2240a35ef7db25eda13b'
DIVISION_PAIR = {'immich-folder-watch.exe': '8d6b9d96a3addc3fa0ff36d74abf59380ff5ce0ad5d959e4f3ef126fcdaf6841',
                 'immich-folder-watch-worker.exe': '1f2fa46cab94fcae8b50fd3fde350c22e3d3a67e634da98cd40ab05dc4af9d25'}

# Last x64 candidate with SDK import libraries for the starter and guard.
TEXT = '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0'
TEXT_PACKAGE = '1dd45f9c0bf0c1ad7c5a22a214e2836c90468ee552191c8a3ee3709f00bff0fd'
TEXT_PAIR = {'immich-folder-watch.exe': 'fded6ef363e14c0e6b0e6753aa02349fb0292f699793e5ba3ab451984a9e0f31',
             'immich-folder-watch-worker.exe': 'e67377687095b17546ce73123990dc456b3962ec714cc904c491713c3429a772'}

REVISION = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
PACKAGE = '5e8649671de9553024eddd94b863b32f36c6787746be18af805ac26f9544cd72'
PAIR = {'immich-folder-watch.exe': '5ff9d19cdd3b6fd421b46a47b9e4fb279ecc42e04dd8a9461514fa2894566cee',
        'immich-folder-watch-worker.exe': '9444853429e7428a52d0312e5ec0cdff3b7176eb0f0edbea686812d401008f33'}

# The excluded worker is retained only for historical comparisons.
STOP_CONTROL = '56a250079d0ebbe4f2751c9714648ad801ea706e'
STOP_CONTROL_PACKAGE = '0bd25c8d00eb58db765de5901c22c75f07f0e577ca781bdd97d5d9b2dd1ff0ee'
STOP_CONTROL_PAIR = {'immich-folder-watch.exe': '8a02933b2546016046c84fba47f67fd2fc70b62309cf430f055b0ac0fc7a8187',
                     'immich-folder-watch-worker.exe': '9968a6bf89d1e1f1a1b638b643bfac52c52ab389c3c60d5d4e1413851bd524b5'}

DIRECTORY_RECHECK = '6db1b8ece884a478711654c55f791936b1730699'
DIRECTORY_RECHECK_PACKAGE = '08a3b72167a356a07083cd7f862f8a119dfdd76bd64f27dab86ec1a6b209076d'
DIRECTORY_RECHECK_PAIR = {'immich-folder-watch.exe': '062f36e94e5b705c6afd0fb4da079d0ea857d9494562cc090256be74e813c372',
                          'immich-folder-watch-worker.exe': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342'}

SESSION_MONITOR = 'bcb582c189ec9a4f81e98ce75241614e716cdd5d'
SESSION_MONITOR_PACKAGE = 'f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f'
SESSION_MONITOR_PAIR = {'immich-folder-watch.exe': '84d86a7336612bc10271ea706df5b6d8132988cb2d9893e7d87c6fac24cefdca',
                        'immich-folder-watch-worker.exe': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342'}

DISCONNECT = 'd0e8d92e854256ad7416fcade700aa41049c9293'
DISCONNECT_PACKAGE = '46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b'
DISCONNECT_PAIR = {'immich-folder-watch.exe': '9ca34d410d71216da2b5d1726f4ce621577dfbef13825fc96757af8f5befaf83',
                   'immich-folder-watch-worker.exe': '0fe65de4ab8369c105112d2722c47b6386e1bc6b355e018cf8ea9e4f60e4b342'}

PREVIOUS = 'bc7b7918849bf5d16f182fd3b583315599b774b5'
PREVIOUS_PACKAGE = 'c2897b09587def96c2a58cb818705985370f635e9aae9ac08824398676e3a57e'
PREVIOUS_PAIR = {'immich-folder-watch.exe': '29b1bd67475950f7b6495b785ac2126187269da95836a7ae458a79c31d869ef4',
                 'immich-folder-watch-worker.exe': 'd0de8ff8b87da88940e57c08a8abc33734a01985e44b2032f3c18446724d4b19'}

# Local portable build only. MSI, device diagnostics and Job Notebook have separate pins.
LOCAL_RECOVERY = '20c5c34db724969e0a8f744ecb28a091fcebbca8'
LOCAL_PACKAGE = 'f0da50eacb5c5160edad12a36410178f303939238a9e3863afc083394d2041be'
LOCAL_PAIR = {'immich-folder-watch.exe': '4e715d3ea0f3f5d5c7043f53abb9ba0bac8892956eb231dc1296c0ec1bd21b66',
              'immich-folder-watch-worker.exe': 'b51578825d118f47aedc276d58077f33f4834f6bc3458c97a5ed5d46f6303840'}

QUEUED_EDIT = '107e3955b6c62560ca9f5c94031367e427d46303'
EDIT_PACKAGE = '0544d147eb00f8ad18a3740f72e341c71762dd4209c56388e45f7aefd39a529d'
EDIT_PAIR = {'immich-folder-watch.exe': '17b6058c19a6e6d37aba69d8aa90f3d1ef9b4a96cbab7f289cae5c2d245dc306',
             'immich-folder-watch-worker.exe': '962edc93e8254b5c92b924c71e4b4d46d84f43b5aafe402e8ab15a0151565e6d'}

COMMIT_EDIT = '38ed921dfec50b5d487bc96c90ce2124aba99f7a'
COMMIT_PACKAGE = 'da561a299bccb96f289cc64ae6ee4fe6ff031c5014205d43a8aa90d8eb2fa72a'
COMMIT_PAIR = {'immich-folder-watch.exe': '2da853b7b82bebd28338f8c2863883d5d438831caf326de758862094a54a3759',
               'immich-folder-watch-worker.exe': 'f6e49c6616d1ce88c6daf191e0c0449808de367915c4bc7029453d1222b53002'}

MAPPING_EDIT = '0e2739813656741a71b6a1222638ae322f29e89a'
MAPPING_PACKAGE = 'ecb4677287bcece579c0d60b342b2c70bc7b39be45571f5e5b98b6aa6566d83c'
MAPPING_PAIR = {'immich-folder-watch.exe': '75dc98784df7388795273f2749fb667ffa85c19ce7e576f4421d06efccf9c6df',
                'immich-folder-watch-worker.exe': 'b2c68b92e1a528d66820d0e1519e62e1b97096b288ad32b89e137a9086a02d06'}

INCOMPLETE_EDIT = '98cc6afe2fbe5bb306585a733a246aff424912af'
INCOMPLETE_PACKAGE = '39edbfe58b40bff2b64b00c55302cb65ac7ee8798848a81dec6010f038dde3ac'
INCOMPLETE_PAIR = {'immich-folder-watch.exe': '54d447e132721de37c434fb918c65041ded4b6fcde55c160ba1e127ad9f86c98',
                   'immich-folder-watch-worker.exe': '4a802c1cb640bbcf7d1f8c26959e55aaaeceed6711442d56d66b8e246ea1e40a'}

BATCH_EDIT = '44fb4fa42b348de1486359c37bc80fbe2d0d8920'
BATCH_PACKAGE = 'c2061d4441b5baee22e7dd9db5de740e6cee529e69ed0a124e9f672bb660b6cd'
BATCH_PAIR = {'immich-folder-watch.exe': '05822dcd76876e40da349905bf2f8740a2c0c127eff67c2f6b04db20782ddf7c',
                'immich-folder-watch-worker.exe': '42b9b92c069fd9573fdedacc04ca9d26df3b9a362c26cd1def947f5180068c27'}

PARENT_EDIT = 'd20952e97b6760df008c3c2ed99d5b7e6c6dc17d'
PARENT_PACKAGE = '333ffb91e623265422d34946534995d482ff01358bcd032bce3f90df7fe72a07'
PARENT_PAIR = {'immich-folder-watch.exe': '7872288922366d438c449da1a1e1e3194f5a684dc84acdc617aada6646faaf9b',
               'immich-folder-watch-worker.exe': '77e5987a6d7544d5f363c91feef3e4ad87f532c25b385213e12435e0ce1021ab'}

CLOSE_EDIT = '43976a0479b5139ecf1fe094486fcd25fff20d47'
CLOSE_PACKAGE = 'c0f1c241786b24a1ed1df83612cae6e5c2ff707b228aee1516398aa20e286c37'
CLOSE_PAIR = {'immich-folder-watch.exe': 'cc480f9cdbbe3a682022dbac13488ef8b24d778a6764704b8e1eadf552a9b8c1',
              'immich-folder-watch-worker.exe': '25ac461f3785cad6ed66296470b7fd4d4627168163a7b7421e2bad843ef4a6a0'}

FLUSH_EDIT = '2953deb7d2595ba06259705adc97449c282543d2'
FLUSH_PACKAGE = '26d4e545666243752a334232c74ab7f32b93cdcb640d508c2f9a0fbe7f86c175'
FLUSH_PAIR = {'immich-folder-watch.exe': 'a89f130aa1d2aed9141141d57d1a74025cb0a99beb273a9d42858efba00f8753',
              'immich-folder-watch-worker.exe': 'd34c076809c2c4d9df0f38220be53d0b6bf8b097e827ec12e4110b5bc4b69010'}

NTFS_EDIT = 'f685f996f37dac4c818e0c3bd62e5eeeccef16cd'
NTFS_PACKAGE = '3d39f97cbb36924881d11b6aae93a9a288579bc8c287d45d73504be7d80beebd'
NTFS_PAIR = {'immich-folder-watch.exe': '2c9c1609f8cc5c7d83c1beb09e0468f3c2e82d9686335a4c7d9029328529bd71',
              'immich-folder-watch-worker.exe': 'ad9f4c1d6807c5d951dd616863e36e73a1555c8f624344e218af5f72ea44ab84'}

WAL_EDIT = '45924d7e08441ee5e244d18eb462d8bd6001cc9c'
WAL_PACKAGE = '36989bc5821f16969833eec5142557ede8c142214491a9e6dca62186a4faa52a'
WAL_PAIR = {'immich-folder-watch.exe': '9353b220a457ca1d9457e560035a82d9e23ab080864a8a62e25423f097b2b228',
            'immich-folder-watch-worker.exe': 'bbb0dbdf74b44cc3fe3978b15e9ede227aa53038659ec21815d3bf1cf68ebe32'}

SEPARATION_EDIT = '04b07ae3bc045409d0c16af98aebc5d40e0700a6'
SEPARATION_PACKAGE = '27d1ad636c4ad317de9d7bee60698b6125213a23f68e63ce139f63141e210eec'
SEPARATION_PAIR = {'immich-folder-watch.exe': 'd33e8ef16dd62f5d1e5b23b90717891ea3236c0a88e1aa54c0ee3eb6189f4dec',
                   'immich-folder-watch-worker.exe': '7c67443412fa7537765d097d989646163b5a6c6d95cf61650599df4d618e1a8f'}

HANDOFF_EDIT = '089b679d0bf7d2ad8dd049741880dc111fb9be71'
HANDOFF_PACKAGE = 'de20fa04193cb511d7c4e30c294a08efd31c1f88b09fa030a7d5637337f76940'
HANDOFF_PAIR = {'immich-folder-watch.exe': '035176996568fae3a7d022d54ce63a8eb06aeb0c53ce1edd529798cbaea1fcd3',
                'immich-folder-watch-worker.exe': '4cff40e448e6fbfe285c3d2fb073ba4d66aafceb56f900e4b2e9962a0e96dc9a'}

PUBLICATION_EDIT = '1e7ddbf0afe509286597cd4ccfcfa2b820c5948f'
PUBLICATION_PACKAGE = '57bf71a3733bf67fef5973afab5f59e0e266af61a06b50687ae631a684d06f0d'
PUBLICATION_PAIR = {'immich-folder-watch.exe': '995ad0a1d0c52ee1dfd0616e1dc18fd497ca543ec138628b9e91c325abf99a1c',
                'immich-folder-watch-worker.exe': 'f560da9032e74febe2c3593f6a8f9f296f37f25a76e9c81a2f3dc41872438b43'}

# First complete LLVM-MinGW and Linux Rust MSI toolchain.
RUST_MSI = 'ac0667543ffecd3ceb5971f502a05d8485c44f62'
RUST_MSI_PACKAGE = 'ae2c75828759421bbcbe401d485daf74690581d3fe7ac0c979b0eee0aaa5e946'
RUST_MSI_PAIR = {'immich-folder-watch.exe': '098738c615b6e635baaec1924126fc88bf34df3f278518a282ba57304d638193',
                 'immich-folder-watch-worker.exe': 'd114febee068aebe71172404dfb85a2fc7b98671a81be60e56066b2191662adb'}

RUST_2862 = '239ac522b75e520faef213caf4c8eb60f67006d4'
RUST_2862_PACKAGE = '94f63bcc3bc5864d9ec65c0ff467477224023ec5e85a78f5057a50311abfd92d'
RUST_2862_PAIR = {'immich-folder-watch.exe': '4f00c8c4b456a8bc6c3340c6a1299689ad2e14d3d0db73ce85a0b4fd9970fd76', 'immich-folder-watch-worker.exe': '386142b29966f40da79ead825a757a2bc61d2c302dca7c49556ebcc9f4e6f230'}

RUST_2930 = '55eead6822509b025979cf925052a50540d51928'
RUST_2930_PACKAGE = '1a9085e61a6e612aa52be6d1f48f4cdef9da4b6a8556ad2ea36d47b00f60573f'
RUST_2930_PAIR = {'immich-folder-watch.exe': '54190168df73f93850fa99316e91ceeeca04a029eedef042d4766c81d9ae5df8',
                  'immich-folder-watch-worker.exe': '7afa856261cb995b83141252e27178cc489ea3d354a19b257e424bb541e6a2ca'}

PACKAGES = {RUST_2930: (RUST_2930_PACKAGE, RUST_2930_PAIR),
            RUST_2862: (RUST_2862_PACKAGE, RUST_2862_PAIR),
            RUST_MSI: (RUST_MSI_PACKAGE, RUST_MSI_PAIR),
            PUBLICATION_EDIT: (PUBLICATION_PACKAGE, PUBLICATION_PAIR),
            HANDOFF_EDIT: (HANDOFF_PACKAGE, HANDOFF_PAIR),
            SEPARATION_EDIT: (SEPARATION_PACKAGE, SEPARATION_PAIR),
            WAL_EDIT: (WAL_PACKAGE, WAL_PAIR),
            NTFS_EDIT: (NTFS_PACKAGE, NTFS_PAIR),
            FLUSH_EDIT: (FLUSH_PACKAGE, FLUSH_PAIR),
            CLOSE_EDIT: (CLOSE_PACKAGE, CLOSE_PAIR),
            PARENT_EDIT: (PARENT_PACKAGE, PARENT_PAIR),
            BATCH_EDIT: (BATCH_PACKAGE, BATCH_PAIR),
            INCOMPLETE_EDIT: (INCOMPLETE_PACKAGE, INCOMPLETE_PAIR),
            MAPPING_EDIT: (MAPPING_PACKAGE, MAPPING_PAIR),
            COMMIT_EDIT: (COMMIT_PACKAGE, COMMIT_PAIR),
            QUEUED_EDIT: (EDIT_PACKAGE, EDIT_PAIR),
            LOCAL_RECOVERY: (LOCAL_PACKAGE, LOCAL_PAIR),
            REVISION: (PACKAGE, PAIR),
            TEXT: (TEXT_PACKAGE, TEXT_PAIR),
            DIVISION: (DIVISION_PACKAGE, DIVISION_PAIR),
            RUNTIME_CREDITS: (RUNTIME_CREDITS_PACKAGE, RUNTIME_CREDITS_PAIR),
            FIRST_MINGW: (FIRST_MINGW_PACKAGE, FIRST_MINGW_PAIR),
            PREVIOUS_MSVC: (PREVIOUS_MSVC_PACKAGE, PREVIOUS_MSVC_PAIR),
            STOP_FIX: (STOP_FIX_PACKAGE, STOP_FIX_PAIR),
            STOP_CONTROL: (STOP_CONTROL_PACKAGE, STOP_CONTROL_PAIR),
            DIRECTORY_RECHECK: (DIRECTORY_RECHECK_PACKAGE, DIRECTORY_RECHECK_PAIR),
            SESSION_MONITOR: (SESSION_MONITOR_PACKAGE, SESSION_MONITOR_PAIR),
            DISCONNECT: (DISCONNECT_PACKAGE, DISCONNECT_PAIR),
            PREVIOUS: (PREVIOUS_PACKAGE, PREVIOUS_PAIR)}


def check_package(revision, package, entries):
    if revision in PACKAGES:
        expected, pair = PACKAGES[revision]
        if package == expected and all(entries.get(name) == value for name, value in pair.items()):
            return
    revisions = ', '.join(key[:8] for key in PACKAGES)
    raise ValueError(f'Expected the matching x64 desktop and worker for one of {revisions}.')
