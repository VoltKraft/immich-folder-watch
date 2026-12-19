"""Prepare and check a disconnected x64 MSI build from the authenticated Windows payload."""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
PORTABLE = 'immich-folder-watch-windows-x64.zip'
MESSAGE = 'message-resource/ImmichFolderWatchMessages.dll'
COMPILER = 'message-resource/compiler.json'
TARGET = 'x86_64-pc-windows-msvc'
SDK = '10.0.26100.0'
MESSAGE_TOOLS = {'mc.exe': f'sdk/bin/{SDK}/x64/mc.exe', 'rc.exe': f'sdk/bin/{SDK}/x64/rc.exe',
                 'rust-lld.exe': f'rust/lib/rustlib/{TARGET}/bin/rust-lld.exe'}
BOOTSTRAP = '43971a97d9c27e26250ef691c3a03a81dcc29812dabcc9f645d909154b99e71b'


@dataclass(frozen=True)
class Control:
    revision: str
    first_parent_count: int
    vc_tools_version: str
    payload: str
    portable: str
    installer: str
    receipt: str
    archived_driver: tuple[str, str] | None = None
    rebuild_resource: bool = True

    @property
    def outputs(self):
        return {'prototype.msi': self.installer, 'build.json': self.receipt}


ORIGINAL = Control(
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e', 1948, '14.52.37025',
    payload='10a13a4794d2808f1283666db3a417b0af14e90e99a97aabcf1c84a0c920134f',
    portable='35cdd2a727718efb90d921b86c085a0c020af2f4d057722f9625eaf711a93922',
    installer='dddad1ebb502ba5a7a04de39d2ae3803ab03faa85c19eb9f78692c53c6523cf7',
    receipt='6393ef9dac0f482902bc1364aca449f07ff4fb53fff5a84b0b1605523702886a',
    rebuild_resource=False,
    archived_driver=('54b2613e8c7904be387aa05d6745b5645d8bbc42',
                     'c9c959d53b4916f613fff8c5a39b8ecb4ab9baca2f22c7368c46cd443656a708'))
UPDATE_1965 = Control(
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06', 1965, '14.52.37025',
    payload='a35fd4118396f9645c02f7307819c105eac89700d4f4e938b94d17d303a88465',
    portable='3f5ac0af6bcea75c10fb265c882e1a905ce873cca226298662495fb2d8fc1393',
    installer='3e5a4490672dc6015ab6a664a424b008bf5df647857e415df917db96730d40ce',
    receipt='0a75f092a6e7fee82c5d37e9a3259c9164e2f555a9df324e026c43bb502db1e3',
    rebuild_resource=False,
    archived_driver=('53c8d1c9c71321d2ab8a6fc4c8e5674bb9559fdd',
                     '6de68aa9839624c9b2dccefcf66569a2891b8d7838a1f0266af301a723dc18dc'))
UPDATE_2020 = Control(
    'db0ade092c6d1b91a3b24a41c5075acbea7eb93c', 2020, '14.52.37025',
    payload='255a930f2bb81cf39e855544100fde14d48625d5827414252570e48d5a08e78c',
    portable='b8464276919e9f13e8c49892e7e1a9a9ad19c6ed7c90bf27a44136dcca9bd78d',
    installer='ded150b017587025b22377d5508722cc8325274c4825933d5f4751df4de0b478',
    receipt='82a4e08541c7c848f75b06dcf3d0829c93e9f42db72963cc7750bca58aeacdc9',
    archived_driver=('03eafac939d8b83bbb40a11d2222d757bd4d3f46',
                     'b006df90a773cb728cbc4be488133360f57d3d2d864bc51a082945934c8a938c'))
UPDATE_2028 = Control(
    '25221fec504d627563d0a3a29d1b8dc0cbdf080f', 2028, '14.52.37025',
    payload='195dbc5bcd063212e68894a0143815224c8e28647a0b5cba18a90c04cda3694c',
    portable='0b986afa3541cfa8a268de3c2178f51dda161999f8b1f9767ae8ee65ce5b3306',
    installer='92a0b51e245eb3c1164b2f17d17afda93b31ac6c6159615e0901cd45e7b276ee',
    receipt='5c26c75ff69a6d431bbb7f3e41216257b464992bcf9cf4d3467846b706959c14',
    archived_driver=('38239d22a85fc8545898a0f0ec8a5ebdf09ad841',
                     '2795efe3caed77264f9f77ce4cea05ac9e688a8749441eb931de735e8563526a'))
UPDATE_2038 = Control(
    'c4612411aa52b1e4f570326342305e8452f4096e', 2038, '14.52.37025',
    payload='a81220e8d57d87f8bef9a75faee1a3d352b5cac3b86d46883ab39f09d35705e3',
    portable='18e46b35c4ade68ccd3350ff08dea9eda4592217c43313464fddb432c0322611',
    installer='34542dcd5042228679fcdee4e6214af3bcf6baddb250232ff1f9291c2ef63025',
    receipt='2d00d3e21ef2622c44e65486a999eec33c826ca51db7a7d1c233e4629d36b3f9',
    archived_driver=('a3326b356d98a70796e03bc98aa1f1704d370907',
                     'fc9eb35a42ca38eb2637d400ef8e9161bac731dfb432f2671283a351eed8c08a'))
UPDATE_2061 = Control(
    '473eca1e0359b33561aef7531243c9dc78895991', 2061, '14.52.37025',
    payload='b4612e6b3082d013a974b2b15ad384fd3b9738f98a6ee426c952a093384fc8ca',
    portable='a2b4dfc0b5e6872dbed03c60f7bcdac1d4820c6a3b3acef6b7b59cfa3fd9ff4d',
    installer='f4a842449db2161cc81f61820bf632ced814568ce71a030519627c32d4ba65fe',
    receipt='deefd0c5d1e5738edd46cb9e20ce05ece610cb821e183d0c6f7f5ffa712d8567',
    archived_driver=('145f643642dc60c14a53cdc1bfdbf05d1762ec57',
                     '89ea14f51b42952958d0fe9e39ea3dedddf8507d4671bb3b8782106cf0e62922'))
UPDATE_2071 = Control(
    '659dcc94dbef2d72ad33e375680aad1db17186ba', 2071, '14.52.37025',
    payload='4f3e7147d8d4cbea6f7b4770cea03bcf3d1cda65332d804571b357c542e15e9a',
    portable='fd94aa4933bec1badd4acfb75778dcf64e0718f1e663ebd311dfedf05aa9052e',
    installer='db397beb6b479c40d77eb9a27e611b535df881aeae8eb0ef160180c01560c4e3',
    receipt='804c632152c5ceecdb6d68b108b3f398ab2eb7886c95a2f4b855ab19651e27cb',
    archived_driver=('592a03e5d0a74d82f7ad8ae1a8186ca053830f6e',
                     '2c9bbb0a59f3a343cfa06f69153cfeedaebd5dcfc4853b0faad1872769ab3626'))
UPDATE_2079 = Control(
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1', 2079, '14.52.37025',
    payload='bfd4f7f6c64914638b3f2f32f4a7d6cca572645f402fb6c41cfc8cc6ffd03630',
    portable='c5ce2ce16b8d78cc97efbec1728bca09daea8bf61b0a53b04272b2c7ce7fd052',
    installer='9f0f98d88a82a4e2a241e463c921f431224718429c3c1255a6089bb108dae039',
    receipt='f6c4edd01a755510fd94ebbda2750ebe5bff298a3c18df798ad38070dec62874',
    archived_driver=('17b251eab136501eacedf151d18e187e07489eff',
                     '15d87ad28b8b0ab74c0a5d93d3fbfde175e447d4df2be89a754bf84a38147a6d'))
UPDATE_2091 = Control(
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf', 2091, '14.52.37025',
    payload='cd579c697031ca830c1eb3e514e76b0cd5e8b28565b809dbcd5848af5f2ba055',
    portable='902d328d6592a60e0b93a512780bd546a996b17f8f59a634f9cd5c0131f18aee',
    installer='336ec78f1923bd391c70d41b97f5ca0269cd4b141536ff4868e4df1c9af398bc',
    receipt='e34bd4e2a93f5d36c37b2caadb23d2f84dfa96d09ab1003eef45cb6d1a5dcf5f',
    archived_driver=('4d0b75d2ffb04858560171ba2a85be2dca12ea7d',
                     '91246ec972afd1b1c6b7b544c06a5c84576747ca12914c2d8603345c3eb4b283'))
UPDATE_2105 = Control(
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d', 2105, '14.52.37025',
    payload='800e3904c1a56ec1d86e9017614362a2b33d1ff7f676ea693e6e613b9cdc18db',
    portable='f776e219270945ebe61577579a2376941cb7cf4e67caf8af57b8b147f72cb27d',
    installer='1a263af41c2614bbeb4f03547511878298de8d781f532b220acd8e55349700b3',
    receipt='1cba27fe127511e1e3dbae145dac8a38c25212122bc004ca4992ddf4ec9d74a3',
    archived_driver=('a3c6add583c10bc926d4e60938a8256936d7fc0d',
                     '69d248cbf90468b1d3209030539afbc347cf5b6670c0cca921b252187549fb5c'))
UPDATE_2113 = Control(
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66', 2113, '14.52.37025',
    payload='06389ce50e297527add1b52f7acc94b2812021e88ebcd5a839d4a353e3d48b7a',
    portable='58f089b7141a0afa0f6d3688f3076fe55493fa40e461bb7503ed4085fdd35d40',
    installer='3e2620d2841a992c546948c064f1fd6485b99cc7c48c135f8e825ffca537b140',
    receipt='9e99f16e20e01446173fa4d0f64207f297b448003136dac407f672bc24f3f7fd',
    archived_driver=('2ed77f70a904851df3a682519f8eb94c0c71a04a',
                     'a7b7345d1643583b36de71069a116b77b28477d6ad46394bec93f2dfef68783a'))
UPDATE_2126 = Control(
    '78c476695b51adba2a429bcdaad1e8462fb63ecc', 2126, '14.52.37025',
    payload='fd17c5acd389b7de23fc2461f7007a9a3f3d0089759d24820e12feec88dd5355',
    portable='bf963a666ecae11bacfaed53b9cde747be853985edfb593b57904c674de00de9',
    installer='8940705b9e5768ab763f31792cf963aecba2abbde03c9d86372401116d06cfbc',
    receipt='657e833b8b7aa1775f9fdd6796698603bb5d89afdab0926a0b816e02bafe8a46',
    archived_driver=('a31f91a4c7c9d37c870257c46f709f38a981afa6',
                     '5fbadd5e0df2858a2e08d721d052dfc139d15368b78e2ff01809dd804b31b9fd'))
UPDATE_2135 = Control(
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976', 2135, '14.52.37025',
    payload='84fa295c8db30255c28607a830ab02db44401c93032e4fa992c42573ec9cc01c',
    portable='ac443404937acebc355ff074eba3937ac9a73ce5c985613c05970e11eee8202a',
    installer='49ede02d96ffcfff25fec79dc1e3bb4da9578a1a0bc3c4e0ad0e589485d1a256',
    receipt='ea8c97eff375ee9517efb5baa2151d9837ca0e25ee75fbf03bb916cc1509af35',
    archived_driver=('c9b51532ff70c25e945582806385e81443b721d4',
                     '896a54a4d0c38be6a8b8704e690e346939940ff21ffd9929cdc271f406b18f4d'))
UPDATE_2138 = Control(
    '1782c07f84f89d880aa7639234373b7d5db6f225', 2138, '14.52.37025',
    payload='13ec0fe0d632d3f08be5514224a6528b4e9e13c378b5196ca256ba76d534b1b1',
    portable='b407a672fdeee94ac62349b7d6440827ccfe2d912727ab628380d993f49931cb',
    installer='0b0e801015e94bb67c4ef488862fba78ac662a3244bc002259a0d2121265aa5a',
    receipt='8e56f4079ec9b780fa537f24dd777f1dd0b633a4c4b134dad0beee155c461177',
    archived_driver=('bc173415fa0bdf1f1b162e1a933c000bd2a394ea',
                     '6437ef49e4b3881fa5ca1eb5b18766277652a664dacacbf762eb1f9959593216'))
UPDATE_2155 = Control(
    'b38fec328663985b84575b55d61cb08c5c904332', 2155, '14.52.37025',
    payload='d67066f281c51b2c6b9bd437f14b94b77f6f351891e439422c07b4649195782c',
    portable='e30be87ef190e3d2d872ee373419784f45848aae773f1d563d02a1c401495819',
    installer='116bdbdfbd2d81967ffa9fd83a7a0f38fdb0c66d7e18cae2469662caaee25199',
    receipt='cd7ca2498486a7084c60c6ea93b1fce918855d79cc59ff88cec589e5814940d6',
    archived_driver=('b8d4956e55583203c72c51ec90b082c74dd7028d',
                     'c7f8111caff2168cd70c01683af21bf94ed5818d58e217ed6e05cff14729ea1d'))
UPDATE_2162 = Control(
    '9153d990cc4868b043839c9288f9c14f4ef56579', 2162, '14.52.37025',
    payload='b8c0956e9d8342fc9803f43dbe658148f1d92da81341e0e259c5fd7e924d1170',
    portable='492fd7b9d23eea8bd2c2c4907a516038f63c73ce2dcfa276499b1c1e8508ea21',
    installer='678141baf7478b1caef8b80355dac2f57f6ab6e4270af1cd9dccd23a426bfe13',
    receipt='d2fb2e693622b14941cdea684618eba8353c55d54493b74bc593a548dec50b00',
    archived_driver=('cc122510dc8fc10f10b2993c68b4d0ff8f5b7e35',
                     'a8e520619d9c4ebe6fbd9de28b3aaeb3d85d21d51f5fc1ef2d5d3912c96601d9'))
UPDATE_2167 = Control(
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe', 2167, '14.52.37025',
    payload='cfce67ee181a6fab53d9832815e96308843d06b11f5f712a04f633db594e049a',
    portable='a8d7da6051b47d84eb95ded279e82722c877c2fa22a517d771fb77581671d5c6',
    installer='07e8d4aaa8f9ed35f0a6e76e587eaf07de5b32be3a7d0db1cc2ddfd9858203d9',
    receipt='06dfd8b5131a328bb2507de301cf9bfe567752c67d80136012b93223d81cacdb',
    archived_driver=('96b38f81db1ea9fc0e327b94cc12f1f09d4c98bf',
                     '58971e256b02ca8616173918f6f2f1ad8b8c694a68e5b56ad9d7c4f15ba20553'))
UPDATE_2171 = Control(
    'a83ecf87cebfabf171644a777eec9df0002b400d', 2171, '14.52.37025',
    payload='dc1671c675c05b614bebcaff21b550bb390250e6b318a14554e9c091f4ff0aff',
    portable='ca073e993ce3637c49e5e940bffe67e3a0013e928a47e51b70e215424cf9ed7c',
    installer='d57c30065bd5606d9ba42bbbcb37ee61ef6ed08e80a47b1a8906587f223f67f4',
    receipt='3705912c301d2b26c9d53b89304a5ac58266df1992ac24a1d0117b550c336423',
    archived_driver=('d1fdd7b912c943790cec8c4eb946d296a60ebd23',
                     'eeac4039cdab7109e6992c076020de7cfeb6fffe403bc01e0c7862ccc5c8cde4'))
UPDATE_2180 = Control(
    '49860d2b5153e6279359a7bc939666a216916aef', 2180, '14.52.37025',
    payload='2e9272d78c7a9481dc1c6cfeb0a9c341d454ec5c69d4db96ebc1492cbba7334b',
    portable='072445924a5af4b466e2637effef9c566df056f3ceb35f93ad7e77d8f735f987',
    installer='4d685d6ab6b5b2dfd0a3f9bfdc964d8520450a5bfccfafcf8c43376dfc74d0e0',
    receipt='b3eec54b33253dad02df51939dc1c7f416b83f218f7db8f758411c7f2f6fe76d',
    archived_driver=('63751858da4ee98c9e9cbd17ab919c3e20251b9d',
                     '2574a35abf469a4ef5a727a3710f05f9e4c0d8cdeba0e6a008572a69bb84b66e'))
UPDATE_2182 = Control(
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e', 2182, '14.52.37025',
    payload='3e4fe66ddba58756a35c50f20710798f6e916d6c4c5e0df65feb43124148d399',
    portable='2c0f9e5b581ac3ca3db7b8ff9624f02b51889628af9d31ec8e973b6e7a9640c5',
    installer='2fcec40a1244a5147896d019207a124c7e61a807267922dfd501af16394adab4',
    receipt='f0dcefc609f56b10876ddb0e7082add51b04d6286ec1a4542c87805e4ef9b0b5',
    archived_driver=('7f442ca0eed3e2c562f0e5c862b8ef5e2fdd2760',
                     'bfd3e8f800613a9d53f69bc6451fd93323fcfd77ba69692f7f448e07c21324c6'))
UPDATE_2184 = Control(
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722', 2184, '14.52.37025',
    payload='fb41c8a96eecae3bfc7328e78541d2bd333b5174bb4da26e2adce845dd93b9c4',
    portable='011db50926959a0bb2939695e207b0a8b3409d3cb526b6153ba28687ba97dfef',
    installer='2574e1fbbfdb9e5621acbecec777c693a329e02016dd524772c832f85b3f6287',
    receipt='8d3f64d3278063eaf689aa21895e21e83ffaf98628c47e18d7b87ceb0a9c9986',
    archived_driver=('1b0b2dc11d2ca303ccf6bc1e4b9d1dd0d06e8199',
                     'd03b02c6f0dfd638499d307922b39ccdcf929199555df5935906ba7f6751f423'))
UPDATE_2187 = Control(
    '0b717dbc23217861094403bd0d29c20d08ca4e2e', 2187, '14.52.37025',
    payload='9c259c0228e095620f626274b19bf4e49dd15698738b4b167961d1ed34371d37',
    portable='70aedce80743a34b0170d9e58a606787301bb6ba37152e11aa923a559bd0ee8e',
    installer='6c63bfd236d2af043454635018578f0e340e6132ede32ea3081c8487d00e6146',
    receipt='ac8cfb4a5a5713a81b4d7a0e97eae3ea602cd79dd1cd7b81ae2ce283543698e9',
    archived_driver=('3c6afdafa854824e372f247a8eb794ba31840cc6',
                     '792423e5c59eb55be9b3cb074a2eb3751c287425771f7d4b8818be20e9e2db4d'))
UPDATE_2189 = Control(
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62', 2189, '14.52.37025',
    payload='aadde15ea24d2cec5c0c1f67abcc888480a8e26b0f6b1395683360bdef6dcb81',
    portable='980d58d860301a144d568c69fa89cdd2f5d54249384da626e61bb39301ab34c3',
    installer='1e4a34aed91c951778fc864ab7327bb255d412a31d2d6ce95453bfe3deaf58db',
    receipt='b9012aa863328bcbfd94abbe83926aaba5b212c0d0eabaecea35c6b5c8281689',
    archived_driver=('64ac21d83e8d158c06788c2ce57784d9f43bddd2',
                     '95b06171d63d0f4e16d93a473ca9f7102b5fc76d1d11d7b4c8585263f9509a59'))
UPDATE_2190 = Control(
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f', 2190, '14.52.37025',
    payload='ed366e8b9147a518c38c0c23c6137e725dd5b148f98dbf083c1f3a8145af0479',
    portable='e72f1b1c381f801f2dc28179a777a12d2847ba70e0f5f17bfd4a36fff8aaae55',
    installer='ca0b2e8d84886c86623f3b89a1afea90d052b1500c26a166a339c48654404c37',
    receipt='067434adee35927156f2b452d966bf744efb74ca188d462e179c67928b3e175f',
    archived_driver=('5399dd976f3bbec2f32f6475a236ed017cdfb115',
                     'c3961b2ff09a9761d1de0f4a5143ea6db3625a982cf58379a4a857e2e4094dd2'))
UPDATE_2197 = Control(
    'edbe202430b4232cd4c49c5e3728d214f0820b07', 2197, '14.52.37025',
    payload='844862fd876da9c787b796d3071487927ebcbcfea620bc9d148ae8e059011ad4',
    portable='d918586514e710590d6d83719b2814f551db923eb70b815c1dd0a0b8eb2a2075',
    installer='9b109526059c8dfd1eb2c5215cbd59a2e491d0886f4eb2c174f52e83f126ed4c',
    receipt='346854f4e55842092d9453bf3d01008829426ab96a0d7ee4be6ee64be396a655',
    archived_driver=('c14ddb12960f364d702d7093676bc12a00d1317f',
                     'fd7001e659f5cd5b14c6b8a62ddd760390ebde1014a15e1076bf377654dddb69'))
UPDATE_2209 = Control(
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac', 2209, '14.52.37025',
    payload='88741cf36f07d7097135ee1fb82188e5cd3d8c4d8917aaf02a097573db60a389',
    portable='37a2c7f60e429590c521406aaa6245c6ae6ad42871e11fa67760e8f2eb66de85',
    installer='b2d79a9e682eb2915e45551d81fb2dbf38d4089365841a51be5f52d49afa07e7',
    receipt='737649bd5d50d7d9580fecc8b074801d5fbc190f5cfbb435aa91adb36016f2c3',
    archived_driver=('ef471fa638162b77a94de89de43100a3d640474e',
                     '8aaf939b76773c604f8d59498b6d27a2ea90edc5761e2551d38c674493476da3'))
UPDATE_2217 = Control(
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5', 2217, '14.52.37025',
    payload='0e78b4fc8fe555ab724be4b1fa6d86a906c26e78b5c2f440671a065c04edff40',
    portable='167908236cbbc63e5aa7e275061e9bbbf9eb40c5ef9c4ff37d34d87558f9990d',
    installer='966b056f43d5ae828fc423b0a37228285f284992eb1b96e854357b6fc89563a3',
    receipt='afadb5ed92b21b4e0bffbfc5780325d45ae890af6c05f7b581788dc6f141df54',
    archived_driver=('15daace94c1172082e466553dd5e4e5416fa5483',
                     '39a93ac9a6ec68206a1a6553a4c9cc7a0161ad8f9f437b944e253d47eee62e80'))
UPDATE_2222 = Control(
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0', 2222, '14.52.37025',
    payload='f0eb72b898aeb83a00c1f3768208bc344732745501987f4b2ab822df11debeb3',
    portable='7c8b262ad576e854984080e6ae5db5fc8c194a1c8ef07b972e38ae5ce900c721',
    installer='8e6e01c6c219c343175dc9adff15225fdbe17981ace44df3ba3039cd9fca8d45',
    receipt='cbcf5b40ef4975863789ecfd43f9c847e16fd256efd2810fa7b49317ca8b2093',
    archived_driver=('69a99569a9212d153fc9f753bc6ae01b1088fcf4',
                     'a7f0685e25661f6bc611a8b21f52bf7c7f1624879122d0c1b101fba1d3364b01'))
UPDATE_2231 = Control(
    '567c847299727fc1e7bd24791f043bf2f77c0102', 2231, '14.52.37025',
    payload='48790f939a08227cb59e61483057d76054aaa0b846903ab6365d9a5c3a75502f',
    portable='0c8cf3ddb96c8cefb6b3123eb52910dea1931131d1a5a8f65ca408c1888d269f',
    installer='b9d4dccaa98b19bc4453965fef6d4ad629a807cba50790b0fd12eb1393b79218',
    receipt='a0b878fdaf767f6d020fe84cdcf5e70fa1824fa518d306e16d428f593934a5c0',
    archived_driver=('e59baeec5fa14299749406346f6c4ef690cdd198',
                     'b348155fabac7ea1fe5c7230b644120076703d7c3a53c3fa7357a3642da62713'))
UPDATE_2237 = Control(
    '00ef48f4fca976135323ff8f360a69aab3244cb1', 2237, '14.52.37025',
    payload='47d660cf2ee058705ead19b2667611c6b34d9ca53b5a5e9628231462040a472a',
    portable='887aa3965b51d39ba037f4ef0d24c23e38bfba9b879b4ee443a2c51f5827a018',
    installer='3b4b82c61676891d4f08134b38aa8b1ed4d2916e8d33c0ad485257f6a4b02d67',
    receipt='5eb24ceca45e0cf9308544f704a3cf429fb3fb505b44f20d9234e96da3358cf4',
    archived_driver=('b14fc68901a758201fe4cef75bd62917fa691cc6',
                     'cf49b6f69f128e943f6121091b9140c0796f74d6aa1d177eda72deb468184ace'))
UPDATE_2255 = Control(
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170', 2255, '14.52.37025',
    payload='0f2f8c440b3a9852598cf19eeb4fd152877bbd0dc75892b771440c691bf1b89e',
    portable='c258cb35462ca28c0438a9de4ff6b783cbc410f40ffaebe6a7d97b2a426d6ea0',
    installer='7d4d31521d3fd16096375a078cbeaef441d21a8ac9979389f2637ea8bce5f33a',
    receipt='ff5914b775f664ece324918cfb250f3bdeeccba3619fb590d916f0e5a2e89c30',
    archived_driver=('99d7f5d1874d226ceda19f3c7924e50e3c585b19',
                     '30d0ca849986a0326e12cdf3656fc0ecdb36e18662bc9cc5d924decf9130f743'))
UPDATE_2264 = Control(
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917', 2264, '14.52.37025',
    payload='79e3e2b2274c6758e14737c88e183c9d4f37dce80b18a1aeb5f4698715fda113',
    portable='ae2d019e6af12c9877bac2574d2e27087d8e3868f8daeae1531d2f7e522ec06c',
    installer='879d690ed2c0710078cb351c9482eace40188b7b8902b9236aa5798ddbd67d27',
    receipt='e688829608b5c2b351426c7fa2033a9da2ed2132450bca4f77fe765196ad5dbe',
    archived_driver=('075c0dfa468abd9f1726034aab1c512522c9b3c2',
                     '04701576aad4ce160bcbdbb1bdb9b2d97fc7977b06a26006a820fc95522f4354'))
UPDATE_2269 = Control(
    '2d37d9187c717f32d2100b5fd269165bedfc8515', 2269, '14.52.37025',
    payload='26fbb5bda4053343de624233949f65bdf99e32aaca71279bf23247d7cdcd5ca6',
    portable='5bfeb40760cece0b20525effe3e867d336ec296eeb41624cab036bd49444df53',
    installer='87f3a0430a3b2a203011f21a6881c0fb4a68c696c7b21497780a5005502f8135',
    receipt='1a12f37136f103f04c1155a3bbcb1e98b8fa99a08fbda66bec58e1fa2c98ed98',
    archived_driver=('0db7043104b90c504eef8b5cfa922abe85f6af05',
                     '39dd508a62a79507dd6457faeb02794e6f94c41dec8e9f0db59f8525285bd3d0'))
UPDATE_2273 = Control(
    '58d546665ad7dd1b74c445563b025ea3dc1974db', 2273, '14.52.37025',
    payload='f78faad115f9262a949c7605b8b529cb93927294f8bdb74fd7df5e568762bfd3',
    portable='5c435c93755ec04e463139aa3cdd3384d4c37a92dcf583a8f45065861b5b04e0',
    installer='ba9d23857294016c1ca555169c94cfc87d2253d8dac1fa5858b416f6ea816c59',
    receipt='21986280165ba8bb1fc3ce7676118a4608cdd23b82f89fa9845c80671bb86e8c',
    archived_driver=('1b5656b6b40aa74e290441bb393c01bb971852c2',
                     '6712300bf4151fa1f823747b198b9ba3f2a0a980d470ef37230c8ea67dbeac4e'))
UPDATE_2277 = Control(
    'f6ca516cc64acf0c6591f03946548c9c3cc12851', 2277, '14.52.37025',
    payload='435eab7c2541df715fc475e8feebd7464d26dd492e57c871db1acdc7a55dcc3e',
    portable='6d4d84bdcea7d970cc07540dacb60b7d6e6ce8526661e7eb7dce659d806243e3',
    installer='6197a600202e71d8c5ee95127df84be1e9dba80edd5fcd2abbb38177c6112ed7',
    receipt='b327ce6a305d4f73f71f29c5ed10875d40621fae68bffa1df0ba4b9fdaa7c156',
    archived_driver=('07ae5ed2ad5a49cd226e85c371ed71452cecd5b9',
                     '16bb0ec2e4bf91667982c1330e9ea015d57ec68791f3f95cc31ff189ac069813'))
UPDATE_2302 = Control(
    '83b43f00850439d494ff33454609e686cacbaa27', 2302, '14.52.37025',
    payload='b1fe118e57b061234f25c8706e1040438bd7c32565c3adc4994f5938eed43ebc',
    portable='09862cbb1a964233a6342fa2777f4cbdc312fbab7eb78255e4e6a6da30726720',
    installer='0451a7862f71d968b92a34a1b2ec98ec5506c1b904b1b813c59027e1199bf60e',
    receipt='267ec8325999b83c3e4c070146be13221b7b8fc56686de103004f95ebd01ae3d',
    archived_driver=('470e7612a9bc960cd42cb1fd6f30fa52be455d90',
                     '5d157b3f801a65079ac3889403a0b7c5c0b1aa6f574f9b596ba51f49924ce430'))
UPDATE_2307 = Control(
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc', 2307, '14.52.37025',
    payload='e813cfb20badcaa613a648345aeb04ec06522108f440238712ac90e0ace821c1',
    portable='1a51057c7a980f1cf42399bfec626534b69bf8a2de9e1373a6b657677a92af88',
    installer='cbc0c78e52f67c6243b993cf1622315f4097c959d705d148faa442ec599d59b8',
    receipt='a801b0bbb9acbc588a8f52e290f52551cdb9fa1fcc37c9b31d635deb84173264',
    archived_driver=('4ed46e54a2b1115bb9ef015946e883c504a08698',
                     'e9da8aa5af719eebe0141d9e26656f0be20942bf33c579bae05507f8e498cb0a'))
UPDATE_2313 = Control(
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395', 2313, '14.52.37025',
    payload='8622ba9ec38e2d736c70fe694b389a52319d203da511fc3597f4e679b2ab5a93',
    portable='246bad1612e1b31163df4c112e917048000005b81b2ca262ee2ac822b6955cbc',
    installer='c4805eb99d126e6318c52c2f31ff09a78fc129aafd66e906b628e64904e86f15',
    receipt='46c69bcbdbc8703e7426bc5e94a0f0c09dfc3a9824c22a9c83b78c3f0266d24c',
    archived_driver=('5305ebd6718542fc59151f61d8a1032f558f1801',
                     '439db0ff58c7ee4efe6eb31ceb818a1069df125981758eba7fad74f885d6bbab'))
UPDATE_2335 = Control(
    'bc7b7918849bf5d16f182fd3b583315599b774b5', 2335, '14.52.37025',
    payload='f5c98ac04ac70b5f3466b2c97f2450370cdc939f0b59eec235aec652426f2cb2',
    portable='c2897b09587def96c2a58cb818705985370f635e9aae9ac08824398676e3a57e',
    installer='76be7a46a7119eabb8bea41f5a8a308174244ff09436502c46c4948b7cfca810',
    receipt='9605498972d6e7487dfc187f45168d7b161b00724dc17b630c2033ecb236c621',
    archived_driver=('da57eacc96b0303f374487f5c5b42f0816700ac9',
                     'b6b4064c20ec4c3ed014df3b9f4e4e5fde1d25f275a2f76b346d538af1d25977'))
UPDATE_2370 = Control(
    'd0e8d92e854256ad7416fcade700aa41049c9293', 2370, '14.52.37025',
    payload='b3094ee36bc4b0d3293f0b456b534ae0c95e70392bff45a29cbcbe0fe49a3c25',
    portable='46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b',
    installer='75c979b01b744e2f7109f7b68a0271dbb6e13f3208e9d754d773af9688ba4bb6',
    receipt='e8514d88cab71d65ae72ef2be2c480467b2ab5a9f3abcfcb81531cacd36770fb',
    archived_driver=('bcb582c189ec9a4f81e98ce75241614e716cdd5d',
                     'fe96658a1570ae3ad642f716b98977db4a7d4df28a41acd7a851f2132ad4b58f'))
UPDATE_2395 = Control(
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d', 2395, '14.52.37025',
    payload='0fe0eaf9e469312123798a37215f7d19dd704a39b5ee93c15c629f6da9a522f9',
    portable='f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f',
    installer='48fd844128e2589035d08d5692bb5e15adefb66f8f90e29035192a3adc15fd8f',
    receipt='f37a64624f8c9cd7bc03a71e5db9b0508f52370087a4b462e754ac841cd03956',
    archived_driver=('6db1b8ece884a478711654c55f791936b1730699',
                     '18e3197af3322f710404a40675c0cff3eed15272452caf7ada84c9b5845a7074'))
UPDATE_2407 = Control(
    '6db1b8ece884a478711654c55f791936b1730699', 2407, '14.52.37025',
    payload='33a922a7c9175df11c4265d138cd4b760a26fe3dd899aea911689d0703b0195a',
    portable='08a3b72167a356a07083cd7f862f8a119dfdd76bd64f27dab86ec1a6b209076d',
    installer='de9733b1ffb26c8f73268e80dc25796e5d4352450accbe7ba671cfc64900ce6c',
    receipt='f9e6842d73cc936a996d919fbc052e68a69eb11dc56152903e23a07a21049b7e',
    archived_driver=('56a250079d0ebbe4f2751c9714648ad801ea706e',
                     '80737d085a0f3b3d86730ecac1308a6883f8f524468a24fe3a6afdf29b4e85ba'))
UPDATE_2420 = Control(
    '56a250079d0ebbe4f2751c9714648ad801ea706e', 2420, '14.52.37025',
    payload='b8989d898b1a75e0a8167c0921d9acd428cc012ce35cf13d6e78770e0715cd23',
    portable='0bd25c8d00eb58db765de5901c22c75f07f0e577ca781bdd97d5d9b2dd1ff0ee',
    installer='103ff95f0f83706ca792c918c45ff35d583de570f19fb256d6639ca904f5b461',
    receipt='e0b4492bcf6bebcaff996ac71282c0d13f001f33f8085ea4df2303f214d03e7a',
    archived_driver=('07e3a7efc245916cccf2236985b6cb91d56fd93c',
                     'db9a34c7f16b33cb9328d85e0940e8bdd9f9efc05daf32b005393e3e5ff30067'))
UPDATE_2436 = Control(
    '07e3a7efc245916cccf2236985b6cb91d56fd93c', 2436, '14.52.37025',
    payload='6ea24aaa9b09eebe05bbb82a6e593a7f6fe8cf8332a5540d3b1657faaa2381e4',
    portable='b18bc0836512834a78d5a35eb29cf0c9218e8fcb8c8ff4de5e815f67096d609f',
    installer='16b64729c92ac86c15ef4fce7a1b3100db0d58649d9053c2152b75ff0566661a',
    receipt='f9987590242847dafd3419227e8911b7b86f7685d88f2ad899ec874589ee0f09')
CONTROLS = {control.revision: control for control in (
    ORIGINAL, UPDATE_1965, UPDATE_2020, UPDATE_2028, UPDATE_2038, UPDATE_2061, UPDATE_2071, UPDATE_2079,
    UPDATE_2091, UPDATE_2105, UPDATE_2113, UPDATE_2126, UPDATE_2135, UPDATE_2138, UPDATE_2155, UPDATE_2162,
    UPDATE_2167, UPDATE_2171, UPDATE_2180, UPDATE_2182, UPDATE_2184, UPDATE_2187, UPDATE_2189, UPDATE_2190,
    UPDATE_2197, UPDATE_2209, UPDATE_2217, UPDATE_2222, UPDATE_2231, UPDATE_2237, UPDATE_2255,
    UPDATE_2264, UPDATE_2269, UPDATE_2273, UPDATE_2277, UPDATE_2302, UPDATE_2307, UPDATE_2313, UPDATE_2335,
    UPDATE_2370, UPDATE_2395, UPDATE_2407, UPDATE_2420, UPDATE_2436)}

# This subprocess imports from the detached candidate tree rather than the
# checkout containing this later verification driver.
REPLAY = """
import inventory, json, sys
from pathlib import Path
facts = json.loads(Path(sys.argv[1]).read_bytes())
recipe = inventory.windows_recipe(Path(sys.argv[2]), 'x64', facts['revision'], facts['processGuard'])
if recipe != {k: v for k, v in facts.items() if k not in ('sha256', 'repeatedSha256')}:
    raise ValueError('The restored Windows packaging recipe differs')
"""


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check(path, expected):
    if digest(path) != expected:
        raise ValueError(f'Unexpected SHA-256 for {path.name}')


def git(where, *args, **kwargs):
    return subprocess.run(['git', '--no-replace-objects', '-c', 'pack.threads=1', '-c', 'index.threads=1',
                           *args], cwd=where, check=True, **kwargs)


def restore(pack, project, control):
    """Preserve the complete first-parent history required by candidate.identity()."""
    git(project.parent, 'init', '--quiet', '--template=', str(project))
    with pack.open('rb') as stream:
        git(project, 'index-pack', '--stdin', stdin=stream, stdout=subprocess.DEVNULL)
    git(project, '-c', 'core.autocrlf=false', '-c', 'core.longpaths=true', 'checkout',
        '--quiet', '--detach', control.revision)
    count = git(project, 'rev-list', '--first-parent', '--count', 'HEAD', capture_output=True).stdout.strip()
    if count != str(control.first_parent_count).encode():
        raise ValueError('Wrong first-parent MSI version')


def validate_payload(directory, facts, control):
    metadata = json.loads((directory / 'windows-package.json').read_bytes())
    if (facts['revision'] != control.revision or facts['architecture'] != 'x64'
            or facts['version'] != f'0.2.{control.first_parent_count}'
            or facts['processGuard']['codegen']['vcToolsVersion'] != control.vc_tools_version
            or facts['sha256'] != facts['repeatedSha256'] or facts['sha256'] != control.installer
            or metadata['revision'] != control.revision or facts['archiveSha256'] != control.portable
            or facts['archiveSha256'] != metadata['packageSha256']
            or metadata['repeatSha256'] != metadata['packageSha256']):
        raise ValueError('The portable package and native receipt do not identify the same build')
    check(directory / PORTABLE, facts['archiveSha256'])
    check(directory / COMPILER, facts['eventMessages']['compilerSha256'])
    check(directory / MESSAGE, facts['eventMessages']['sha256'])


def message_receipt(original, control):
    receipt = json.loads((original / COMPILER).read_bytes())
    if (receipt['revision'] != control.revision or receipt['target'] != TARGET
            or receipt['windowsSdkVersion'] != SDK or receipt['vcToolsVersion'] != control.vc_tools_version
            or set(receipt['tools']) != set(MESSAGE_TOOLS) or receipt['dll']['name'] != Path(MESSAGE).name):
        raise ValueError('Wrong Windows message compiler receipt')
    check(original / MESSAGE, receipt['dll']['sha256'])
    return receipt


def verify_message_tools(original, tools, control):
    """Reject an incompatible SDK or linker before packing the disconnected guest DVD."""
    receipt = message_receipt(original, control)
    with zipfile.ZipFile(tools) as archive:
        for name, path in MESSAGE_TOOLS.items():
            if [entry for entry in archive.namelist() if entry.lower() == path.lower()] != [path]:
                raise ValueError('Missing or ambiguous Windows message tool: ' + name)
            with archive.open(path) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != receipt['tools'][name]['sha256']:
                    raise ValueError('Unexpected Windows message tool: ' + name)


def stage_drivers(output, control):
    shutil.copyfile(HERE / 'offline_msi.ps1', output / 'offline_msi.ps1')
    check(output / 'offline_msi.ps1', BOOTSTRAP)
    target = output / 'offline_msi.py'
    if control.archived_driver:
        commit, expected = control.archived_driver
        blob = git(HERE, 'show', commit + ':tools/rust-qa/prototype/msi/offline_msi.py', capture_output=True)
        if hashlib.sha256(blob.stdout).hexdigest() != expected:
            raise ValueError('Different archived MSI driver')
        target.write_bytes(blob.stdout)
    else:
        shutil.copyfile(HERE / 'offline_msi.py', target)


def prepare(payload, receipt, tools, wix, output, revision=ORIGINAL.revision):
    import build
    import process_guard
    sys.path.insert(0, str(HERE.parent / 'offline/windows'))
    import guest_media
    control = CONTROLS[revision]
    check(payload, control.payload)
    check(receipt, control.receipt)
    facts = json.loads(receipt.read_bytes())
    check(tools / 'inputs.json', guest_media.UPDATE_INPUTS)
    files = json.loads((tools / 'inputs.json').read_bytes())['files']
    check(wix, build.WIX)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in ('python.zip', 'tools.zip'):
        check(tools / name, files[name])
        shutil.copyfile(tools / name, output / name)
        check(output / name, files[name])
    with zipfile.ZipFile(output / 'tools.zip') as archive:
        members = {n.lower(): n for n in archive.namelist()}
        for name, expected in process_guard.LIBRARIES['x64'].items():
            data = archive.read(members[f'sdk/lib/{process_guard.SDK}/um/x64/{name}'])
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError('Unexpected SDK library: ' + name)
    shutil.copyfile(wix, output / 'wix.nupkg')
    check(output / 'wix.nupkg', build.WIX)
    with zipfile.ZipFile(payload) as archive:
        names = [PORTABLE, MESSAGE, COMPILER, 'windows-package.json']
        if sorted(archive.namelist()) != sorted(names):
            raise ValueError('Unexpected candidate payload members')
        for name in names:
            archive.extract(name, output / 'payload')
    validate_payload(output / 'payload', facts, control)
    if control.rebuild_resource:
        verify_message_tools(output / 'payload', output / 'tools.zip', control)
    pack = output / 'project.pack'
    with pack.open('xb') as stream:
        git(HERE, '-c', 'pack.windowMemory=96m', 'pack-objects', '--stdout', '--revs',
            input=(control.revision + '\n').encode(), stdout=stream)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        project = Path(temp) / 'project'
        restore(pack, project, control)
        # Rerun the exact packaging recipe from the restored checkout on Linux.
        # Only the native Windows build below can reproduce the MSI.
        subprocess.run([sys.executable, '-B', '-c', REPLAY, receipt, output / 'payload'],
                       cwd=project / 'tools/rust-qa/prototype/msi', check=True)
    stage_drivers(output, control)
    hashes = {p.relative_to(output).as_posix(): digest(p) for p in sorted(output.rglob('*')) if p.is_file()}
    manifest = dict(revision=control.revision, expectedOutputs=control.outputs, files=hashes,
                    originalPayloadSha256=control.payload,
                    compilerInputsSha256=guest_media.UPDATE_INPUTS, packagingRecipeMatched=True)
    path = output / 'inputs.json'
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(path, digest(path))


def selected_control(manifest):
    control = CONTROLS.get(manifest.get('revision'))
    if (control is None or manifest.get('expectedOutputs') != control.outputs
            or manifest.get('originalPayloadSha256') != control.payload
            or manifest.get('packagingRecipeMatched') is not True):
        raise ValueError('Unexpected offline MSI control')
    return control


def rebuild_messages(work, project, tools, control):
    """Rebuild the event resource separately, leaving the authenticated MSI inputs untouched."""
    original = HERE / 'payload'
    receipt = message_receipt(original, control)
    sdk = tools / 'sdk/bin' / SDK / 'x64'
    toolchain = project / 'artifacts/rust/toolchain'
    paths = {'mc.exe': sdk / 'mc.exe', 'rc.exe': sdk / 'rc.exe',
             'rust-lld.exe': toolchain / 'lib/rustlib' / TARGET / 'bin/rust-lld.exe'}
    # The original builder looks up Rust in its checkout and the SDK tools on PATH.
    # Relocate the private extracted compiler once, on the same disposable NTFS volume.
    toolchain.parent.mkdir(parents=True, exist_ok=True)
    (tools / 'rust').rename(toolchain)
    os.environ['PATH'] = str(toolchain / 'bin') + os.pathsep + os.environ['PATH']
    for name, path in paths.items():
        record = receipt['tools'][name]
        hosted = PureWindowsPath(record['path'])
        if not hosted.is_absolute() or hosted.name != name:
            raise ValueError('Unexpected original message tool path: ' + name)
        check(path, record['sha256'])
        record['path'] = str(path.resolve(strict=True))
    output = work / 'message-resource'
    subprocess.run([sys.executable, '-B', 'tools/rust-qa/platform-logs/build_message_dll.py',
                    '--revision', control.revision, '--target', TARGET, '--output', output],
                   cwd=project, check=True)
    # Only the three specific tool locations may differ. The source, transformed
    # input, tool bytes, compiler versions, command lines and parsed PE must agree.
    if json.loads((work / COMPILER).read_bytes()) != receipt:
        raise ValueError('Rebuilt Windows message compiler receipt differs')
    if (work / MESSAGE).read_bytes() != (original / MESSAGE).read_bytes():
        raise ValueError('Rebuilt Windows message DLL differs')
    print('IFW-MSI-MESSAGE', json.dumps(dict(
        revision=control.revision, dllSha256=receipt['dll']['sha256'],
        originalReceiptSha256=digest(original / COMPILER), rebuiltReceiptSha256=digest(work / COMPILER),
        toolSha256={name: row['sha256'] for name, row in receipt['tools'].items()},
        matchedExceptToolPaths=True), sort_keys=True), flush=True)


def rebuild(work):
    """Run only after the guest bootstrap checked the original read-only inputs."""
    if sys.platform != 'win32' or {p.name for p in work.iterdir()} != {'python'}:
        raise ValueError('Use the native Windows x64 bootstrap and a new work directory')
    control = selected_control(json.loads((HERE / 'inputs.json').read_bytes()))
    tools = work / 'tools'
    with zipfile.ZipFile(HERE / 'tools.zip') as archive:
        archive.extractall(tools)
    system = Path(os.environ['SystemRoot'])
    programs = (tools / 'rust/bin', tools / 'vc/bin/Hostx64/x64', tools / 'sdk/bin' / SDK / 'x64',
                tools / 'git/cmd', work / 'python', system / 'System32', system)
    os.environ.update(PATH=os.pathsep.join(map(str, programs)),
                      GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='NUL', CARGO_NET_OFFLINE='true',
                      WINDOWSSDKDIR=str(tools / 'sdk'), WINDOWSSDKVERSION=SDK,
                      VCTOOLSVERSION=control.vc_tools_version, TMP=str(work), TEMP=str(work))
    project = work / 'project'
    restore(HERE / 'project.pack', project, control)
    if control.rebuild_resource:
        rebuild_messages(work, project, tools, control)
    result = work / 'rebuilt'
    subprocess.run([sys.executable, '-B', 'tools/rust-qa/prototype/msi/candidate.py', 'x64',
                    control.revision, HERE / 'payload', HERE / 'wix.nupkg', result], cwd=project, check=True)
    for name, expected in control.outputs.items():
        check(result / name, expected)
    print('Independent offline MSI and build receipt match', control.revision)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--rebuild'] and len(sys.argv) == 3:
        rebuild(Path(sys.argv[2]).resolve(strict=True))
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=CONTROLS, default=ORIGINAL.revision)
    for name in ('payload', 'receipt', 'tools', 'wix', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    prepare(args.payload.resolve(), args.receipt.resolve(), args.tools.resolve(), args.wix.resolve(),
            args.output.resolve(), args.revision)
