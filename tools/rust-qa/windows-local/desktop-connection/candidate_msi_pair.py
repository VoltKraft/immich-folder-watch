"""Fixed private x64 packages for the disposable Windows desktop trial."""
import hashlib
import json


# The Actions build receipts pin the complete product identities and payloads.
PINS = {
    # cf96c667, 0.2.1870
    'old.msi': 'd6a61876bc4c0d3d05b0328c31655c07f1bb25b5d8c658797b96b3639eaf32b5',
    'old-build.json': '8e33ceca277f0b669a0abde99a789b9c7e389fdd5d2b26cc80b7f0dd6eb0d9cd',
    # 182d21a4, 0.2.1877
    'new.msi': '667e1d660640c410482178618a04f8f83c7745282e398b2e062d9fd05700c170',
    'new-build.json': '1bc667cd29d678bd23b93b71a0fb462167a0bca9acc468cf3abe524e867d3be8',
}

# The standalone 170eb55a build predates the target field in build.json.
STANDALONE = {
    'old.msi': '229326ecac51f4f6ad9d2dad862c733888819040630ac8cee1e45757c9e46374',
    'old-build.json': '98825d05037674437010d7e57cb9e111467c591a55ba8a4d46b88c4112afc54a',
}

# 182d21a4 to a531bdfd, 0.2.1877 to 0.2.1895.
REPLACEMENT = {
    'old.msi': PINS['new.msi'],
    'old-build.json': PINS['new-build.json'],
    'new.msi': '7b37d3febfb41bbbd8a00ac5a4431fa43c1a55b4569975acb0f9e9e7b6c4b591',
    'new-build.json': '1616b1cc19a11053d0ecf05e0fc3bb71498a256071f8be73b7ca31cea59cb23e',
}

# 08551812 to 0bbaf0d7, 0.2.1917 to 0.2.1932.
UPDATE_1932 = {
    'old.msi': '8d979ee491a11f464838afee7688b6302653cd77ba782b4cb561a587d6bb0f74',
    'old-build.json': '4b95d18ac02437f464b8ee5938078e8a61a2f8ab4fb1def7efbcd99e5385165d',
    'new.msi': '71a4e7207b58ae0f4fdc6a362bcfc5adfdd2146cf086ea1bbfffa190f27e0850',
    'new-build.json': 'c4c18a94faf0aaab126b8205027f72fbd0616fe6428b1e3e695f6b273ed73e11',
}

# 0bbaf0d7 to 77569b9f, 0.2.1932 to 0.2.1948, with the Rust process guard.
UPDATE_1948 = {
    'old.msi': UPDATE_1932['new.msi'],
    'old-build.json': UPDATE_1932['new-build.json'],
    'new.msi': 'dddad1ebb502ba5a7a04de39d2ae3803ab03faa85c19eb9f78692c53c6523cf7',
    'new-build.json': '6393ef9dac0f482902bc1364aca449f07ff4fb53fff5a84b0b1605523702886a',
}

# 77569b9f to dab7a4d5, 0.2.1948 to 0.2.1965.
UPDATE_1965 = {
    'old.msi': UPDATE_1948['new.msi'],
    'old-build.json': UPDATE_1948['new-build.json'],
    'new.msi': '3e5a4490672dc6015ab6a664a424b008bf5df647857e415df917db96730d40ce',
    'new-build.json': '0a75f092a6e7fee82c5d37e9a3259c9164e2f555a9df324e026c43bb502db1e3',
}

# dab7a4d5 to 63f54660, 0.2.1965 to 0.2.1978.
UPDATE_1978 = {
    'old.msi': UPDATE_1965['new.msi'],
    'old-build.json': UPDATE_1965['new-build.json'],
    'new.msi': '6786a6978ede78a238076ec4f1b2ef572b7414b3e3c8393e23971d47acf52cb2',
    'new-build.json': '55570328afd8ea52082939ebc3d140da6943c655f84154e66d72b81078bd3f08',
}

# 63f54660 to 9c2f5565, 0.2.1978 to 0.2.1986.
UPDATE_1986 = {
    'old.msi': UPDATE_1978['new.msi'],
    'old-build.json': UPDATE_1978['new-build.json'],
    'new.msi': 'fb3fc08be429a0ef9c63f6f9376fc8164523c01d2fe39ffc920620bdf3ae9c97',
    'new-build.json': 'ca173ae18f9544a4f3572d922b609c43eef2169e61c66848f599b92f4fdd26e2',
}

# 9c2f5565 to b97c7ae0, 0.2.1986 to 0.2.1996.
UPDATE_1996 = {
    'old.msi': UPDATE_1986['new.msi'],
    'old-build.json': UPDATE_1986['new-build.json'],
    'new.msi': 'f98386d285e0a5e0dc10e8b8340836d8447e1cc6e85e7a3f7e9d9f49a73007ad',
    'new-build.json': '4f08d620fb1f2b45558468046773b7e93f34e65936b4e6afef42e4ea96328d58',
}

# b97c7ae0 to 6fb3f711, 0.2.1996 to 0.2.2002.
UPDATE_2002 = {
    'old.msi': UPDATE_1996['new.msi'],
    'old-build.json': UPDATE_1996['new-build.json'],
    'new.msi': '0bb96517cae93e8126844dc36536e1a4cfdad27041d52317f5ef8d7dfd16ccf1',
    'new-build.json': '546880c9eb99bc090c5858c6d0ef4e751ab6dbd3bcb743f694e2a9407cf24a96',
}

# 6fb3f711 to 5f8f3644, 0.2.2002 to 0.2.2010.
UPDATE_2010 = {
    'old.msi': UPDATE_2002['new.msi'],
    'old-build.json': UPDATE_2002['new-build.json'],
    'new.msi': '610f13ae085091ff4dfcbecf5f10e5faca16641d04a0dd4acff0049221367c02',
    'new-build.json': 'e97c986d523e06197ffd2c744ba1432f2db547130f723cd867219e6ad04dd3ed',
}

# 5f8f3644 to df8cb56f, 0.2.2010 to 0.2.2017.
UPDATE_2017 = {
    'old.msi': UPDATE_2010['new.msi'],
    'old-build.json': UPDATE_2010['new-build.json'],
    'new.msi': '662ea1575de104dc36f50cab1b1800ca92920d0bca8b9dea806b8a94ae560ec0',
    'new-build.json': '88a3a68454059f11b851ffd6f14aa46b6f682e64acf273075f16eacc4cc7ebfa',
}

# df8cb56f to db0ade09, 0.2.2017 to 0.2.2020.
UPDATE_2020 = {
    'old.msi': UPDATE_2017['new.msi'],
    'old-build.json': UPDATE_2017['new-build.json'],
    'new.msi': 'ded150b017587025b22377d5508722cc8325274c4825933d5f4751df4de0b478',
    'new-build.json': '82a4e08541c7c848f75b06dcf3d0829c93e9f42db72963cc7750bca58aeacdc9',
}

# db0ade09 to 25221fec, 0.2.2020 to 0.2.2028.
UPDATE_2028 = {
    'old.msi': UPDATE_2020['new.msi'],
    'old-build.json': UPDATE_2020['new-build.json'],
    'new.msi': '92a0b51e245eb3c1164b2f17d17afda93b31ac6c6159615e0901cd45e7b276ee',
    'new-build.json': '5c26c75ff69a6d431bbb7f3e41216257b464992bcf9cf4d3467846b706959c14',
}

# 25221fec to c4612411, 0.2.2028 to 0.2.2038.
UPDATE_2038 = {
    'old.msi': UPDATE_2028['new.msi'],
    'old-build.json': UPDATE_2028['new-build.json'],
    'new.msi': '34542dcd5042228679fcdee4e6214af3bcf6baddb250232ff1f9291c2ef63025',
    'new-build.json': '2d00d3e21ef2622c44e65486a999eec33c826ca51db7a7d1c233e4629d36b3f9',
}

# c4612411 to 473eca1e, 0.2.2038 to 0.2.2061.
UPDATE_2061 = {
    'old.msi': UPDATE_2038['new.msi'],
    'old-build.json': UPDATE_2038['new-build.json'],
    'new.msi': 'f4a842449db2161cc81f61820bf632ced814568ce71a030519627c32d4ba65fe',
    'new-build.json': 'deefd0c5d1e5738edd46cb9e20ce05ece610cb821e183d0c6f7f5ffa712d8567',
}

# 473eca1e to 659dcc94, 0.2.2061 to 0.2.2071.
UPDATE_2071 = {
    'old.msi': UPDATE_2061['new.msi'],
    'old-build.json': UPDATE_2061['new-build.json'],
    'new.msi': 'db397beb6b479c40d77eb9a27e611b535df881aeae8eb0ef160180c01560c4e3',
    'new-build.json': '804c632152c5ceecdb6d68b108b3f398ab2eb7886c95a2f4b855ab19651e27cb',
}

# 659dcc94 to 6d89e7d4, 0.2.2071 to 0.2.2079.
UPDATE_2079 = {
    'old.msi': UPDATE_2071['new.msi'],
    'old-build.json': UPDATE_2071['new-build.json'],
    'new.msi': '9f0f98d88a82a4e2a241e463c921f431224718429c3c1255a6089bb108dae039',
    'new-build.json': 'f6c4edd01a755510fd94ebbda2750ebe5bff298a3c18df798ad38070dec62874',
}

# 6d89e7d4 to fea47882, 0.2.2079 to 0.2.2091.
UPDATE_2091 = {
    'old.msi': UPDATE_2079['new.msi'],
    'old-build.json': UPDATE_2079['new-build.json'],
    'new.msi': '336ec78f1923bd391c70d41b97f5ca0269cd4b141536ff4868e4df1c9af398bc',
    'new-build.json': 'e34bd4e2a93f5d36c37b2caadb23d2f84dfa96d09ab1003eef45cb6d1a5dcf5f',
}

# fea47882 to 982ec3a9, 0.2.2091 to 0.2.2099.
UPDATE_2099 = {
    'old.msi': UPDATE_2091['new.msi'],
    'old-build.json': UPDATE_2091['new-build.json'],
    'new.msi': 'ddc1096aca3cd64f0d99d27f06f3a73c57f3719f3529ffdfafd544c3e9bb95b9',
    'new-build.json': 'd072da8b84d614cf37cf8b281517d38ed9d74b89e514ca678d908b3cb0c75bd1',
}

# 982ec3a9 to e1b3b728, 0.2.2099 to 0.2.2105.
UPDATE_2105 = {
    'old.msi': UPDATE_2099['new.msi'],
    'old-build.json': UPDATE_2099['new-build.json'],
    'new.msi': '1a263af41c2614bbeb4f03547511878298de8d781f532b220acd8e55349700b3',
    'new-build.json': '1cba27fe127511e1e3dbae145dac8a38c25212122bc004ca4992ddf4ec9d74a3',
}

# e1b3b728 to e9d077f7, 0.2.2105 to 0.2.2113.
UPDATE_2113 = {
    'old.msi': UPDATE_2105['new.msi'],
    'old-build.json': UPDATE_2105['new-build.json'],
    'new.msi': '3e2620d2841a992c546948c064f1fd6485b99cc7c48c135f8e825ffca537b140',
    'new-build.json': '9e99f16e20e01446173fa4d0f64207f297b448003136dac407f672bc24f3f7fd',
}

# e9d077f7 to 47f0cd28, 0.2.2113 to 0.2.2121.
UPDATE_2121 = {
    'old.msi': UPDATE_2113['new.msi'],
    'old-build.json': UPDATE_2113['new-build.json'],
    'new.msi': 'e660748dbb1257400da689d3dfea2fdce8bcba82229f3080162a0fcb7f8a4270',
    'new-build.json': '25af510adc02e78a768351cbbe8019b2fcdc821a30267ca8ecf6366a22e220d1',
}

# 47f0cd28 to 78c47669, 0.2.2121 to 0.2.2126.
UPDATE_2126 = {
    'old.msi': UPDATE_2121['new.msi'],
    'old-build.json': UPDATE_2121['new-build.json'],
    'new.msi': '8940705b9e5768ab763f31792cf963aecba2abbde03c9d86372401116d06cfbc',
    'new-build.json': '657e833b8b7aa1775f9fdd6796698603bb5d89afdab0926a0b816e02bafe8a46',
}

# 78c47669 to 600e58ab, 0.2.2126 to 0.2.2135.
UPDATE_2135 = {
    'old.msi': UPDATE_2126['new.msi'],
    'old-build.json': UPDATE_2126['new-build.json'],
    'new.msi': '49ede02d96ffcfff25fec79dc1e3bb4da9578a1a0bc3c4e0ad0e589485d1a256',
    'new-build.json': 'ea8c97eff375ee9517efb5baa2151d9837ca0e25ee75fbf03bb916cc1509af35',
}

# 600e58ab to 1782c07f, 0.2.2135 to 0.2.2138.
UPDATE_2138 = {
    'old.msi': UPDATE_2135['new.msi'],
    'old-build.json': UPDATE_2135['new-build.json'],
    'new.msi': '0b0e801015e94bb67c4ef488862fba78ac662a3244bc002259a0d2121265aa5a',
    'new-build.json': '8e56f4079ec9b780fa537f24dd777f1dd0b633a4c4b134dad0beee155c461177',
}

# 1782c07f to b38fec32, 0.2.2138 to 0.2.2155.
UPDATE_2155 = {
    'old.msi': UPDATE_2138['new.msi'],
    'old-build.json': UPDATE_2138['new-build.json'],
    'new.msi': '116bdbdfbd2d81967ffa9fd83a7a0f38fdb0c66d7e18cae2469662caaee25199',
    'new-build.json': 'cd7ca2498486a7084c60c6ea93b1fce918855d79cc59ff88cec589e5814940d6',
}

# b38fec32 to 9153d990, 0.2.2155 to 0.2.2162.
UPDATE_2162 = {
    'old.msi': UPDATE_2155['new.msi'],
    'old-build.json': UPDATE_2155['new-build.json'],
    'new.msi': '678141baf7478b1caef8b80355dac2f57f6ab6e4270af1cd9dccd23a426bfe13',
    'new-build.json': 'd2fb2e693622b14941cdea684618eba8353c55d54493b74bc593a548dec50b00',
}

# 9153d990 to 49418a6f, 0.2.2162 to 0.2.2167.
UPDATE_2167 = {
    'old.msi': UPDATE_2162['new.msi'],
    'old-build.json': UPDATE_2162['new-build.json'],
    'new.msi': '07e8d4aaa8f9ed35f0a6e76e587eaf07de5b32be3a7d0db1cc2ddfd9858203d9',
    'new-build.json': '06dfd8b5131a328bb2507de301cf9bfe567752c67d80136012b93223d81cacdb',
}

# 49418a6f to a83ecf87, 0.2.2167 to 0.2.2171.
UPDATE_2171 = {
    'old.msi': UPDATE_2167['new.msi'],
    'old-build.json': UPDATE_2167['new-build.json'],
    'new.msi': 'd57c30065bd5606d9ba42bbbcb37ee61ef6ed08e80a47b1a8906587f223f67f4',
    'new-build.json': '3705912c301d2b26c9d53b89304a5ac58266df1992ac24a1d0117b550c336423',
}

# a83ecf87 to 49860d2b, 0.2.2171 to 0.2.2180.
UPDATE_2180 = {
    'old.msi': UPDATE_2171['new.msi'],
    'old-build.json': UPDATE_2171['new-build.json'],
    'new.msi': '4d685d6ab6b5b2dfd0a3f9bfdc964d8520450a5bfccfafcf8c43376dfc74d0e0',
    'new-build.json': 'b3eec54b33253dad02df51939dc1c7f416b83f218f7db8f758411c7f2f6fe76d',
}

# 49860d2b to 635d0c64, 0.2.2180 to 0.2.2182.
UPDATE_2182 = {
    'old.msi': UPDATE_2180['new.msi'],
    'old-build.json': UPDATE_2180['new-build.json'],
    'new.msi': '2fcec40a1244a5147896d019207a124c7e61a807267922dfd501af16394adab4',
    'new-build.json': 'f0dcefc609f56b10876ddb0e7082add51b04d6286ec1a4542c87805e4ef9b0b5',
}

# 635d0c64 to d1ef8a39, 0.2.2182 to 0.2.2184.
UPDATE_2184 = {
    'old.msi': UPDATE_2182['new.msi'],
    'old-build.json': UPDATE_2182['new-build.json'],
    'new.msi': '2574e1fbbfdb9e5621acbecec777c693a329e02016dd524772c832f85b3f6287',
    'new-build.json': '8d3f64d3278063eaf689aa21895e21e83ffaf98628c47e18d7b87ceb0a9c9986',
}

# d1ef8a39 to 0b717dbc, 0.2.2184 to 0.2.2187.
UPDATE_2187 = {
    'old.msi': UPDATE_2184['new.msi'],
    'old-build.json': UPDATE_2184['new-build.json'],
    'new.msi': '6c63bfd236d2af043454635018578f0e340e6132ede32ea3081c8487d00e6146',
    'new-build.json': 'ac8cfb4a5a5713a81b4d7a0e97eae3ea602cd79dd1cd7b81ae2ce283543698e9',
}

# 0b717dbc to 0c18cca7, 0.2.2187 to 0.2.2189.
UPDATE_2189 = {
    'old.msi': UPDATE_2187['new.msi'],
    'old-build.json': UPDATE_2187['new-build.json'],
    'new.msi': '1e4a34aed91c951778fc864ab7327bb255d412a31d2d6ce95453bfe3deaf58db',
    'new-build.json': 'b9012aa863328bcbfd94abbe83926aaba5b212c0d0eabaecea35c6b5c8281689',
}

# 0c18cca7 to 01d41985, 0.2.2189 to 0.2.2190.
UPDATE_2190 = {
    'old.msi': UPDATE_2189['new.msi'],
    'old-build.json': UPDATE_2189['new-build.json'],
    'new.msi': 'ca0b2e8d84886c86623f3b89a1afea90d052b1500c26a166a339c48654404c37',
    'new-build.json': '067434adee35927156f2b452d966bf744efb74ca188d462e179c67928b3e175f',
}

# 01d41985 to edbe2024, 0.2.2190 to 0.2.2197.
UPDATE_2197 = {
    'old.msi': UPDATE_2190['new.msi'],
    'old-build.json': UPDATE_2190['new-build.json'],
    'new.msi': '9b109526059c8dfd1eb2c5215cbd59a2e491d0886f4eb2c174f52e83f126ed4c',
    'new-build.json': '346854f4e55842092d9453bf3d01008829426ab96a0d7ee4be6ee64be396a655',
}

# edbe2024 to f20c4f99, 0.2.2197 to 0.2.2209.
UPDATE_2209 = {
    'old.msi': UPDATE_2197['new.msi'],
    'old-build.json': UPDATE_2197['new-build.json'],
    'new.msi': 'b2d79a9e682eb2915e45551d81fb2dbf38d4089365841a51be5f52d49afa07e7',
    'new-build.json': '737649bd5d50d7d9580fecc8b074801d5fbc190f5cfbb435aa91adb36016f2c3',
}

# f20c4f99 to 11ed12c4, 0.2.2209 to 0.2.2217.
UPDATE_2217 = {
    'old.msi': UPDATE_2209['new.msi'],
    'old-build.json': UPDATE_2209['new-build.json'],
    'new.msi': '966b056f43d5ae828fc423b0a37228285f284992eb1b96e854357b6fc89563a3',
    'new-build.json': 'afadb5ed92b21b4e0bffbfc5780325d45ae890af6c05f7b581788dc6f141df54',
}

# 11ed12c4 to 7fb475ba, 0.2.2217 to 0.2.2222.
UPDATE_2222 = {
    'old.msi': UPDATE_2217['new.msi'],
    'old-build.json': UPDATE_2217['new-build.json'],
    'new.msi': '8e6e01c6c219c343175dc9adff15225fdbe17981ace44df3ba3039cd9fca8d45',
    'new-build.json': 'cbcf5b40ef4975863789ecfd43f9c847e16fd256efd2810fa7b49317ca8b2093',
}

# 7fb475ba to 567c8472, 0.2.2222 to 0.2.2231.
UPDATE_2231 = {
    'old.msi': UPDATE_2222['new.msi'],
    'old-build.json': UPDATE_2222['new-build.json'],
    'new.msi': 'b9d4dccaa98b19bc4453965fef6d4ad629a807cba50790b0fd12eb1393b79218',
    'new-build.json': 'a0b878fdaf767f6d020fe84cdcf5e70fa1824fa518d306e16d428f593934a5c0',
}

# 567c8472 to 00ef48f4, 0.2.2231 to 0.2.2237.
UPDATE_2237 = {
    'old.msi': UPDATE_2231['new.msi'],
    'old-build.json': UPDATE_2231['new-build.json'],
    'new.msi': '3b4b82c61676891d4f08134b38aa8b1ed4d2916e8d33c0ad485257f6a4b02d67',
    'new-build.json': '5eb24ceca45e0cf9308544f704a3cf429fb3fb505b44f20d9234e96da3358cf4',
}

# 00ef48f4 to bb98cf11, 0.2.2237 to 0.2.2255.
UPDATE_2255 = {
    'old.msi': UPDATE_2237['new.msi'],
    'old-build.json': UPDATE_2237['new-build.json'],
    'new.msi': '7d4d31521d3fd16096375a078cbeaef441d21a8ac9979389f2637ea8bce5f33a',
    'new-build.json': 'ff5914b775f664ece324918cfb250f3bdeeccba3619fb590d916f0e5a2e89c30',
}

# bb98cf11 to 37a79e77, 0.2.2255 to 0.2.2264.
UPDATE_2264 = {
    'old.msi': UPDATE_2255['new.msi'],
    'old-build.json': UPDATE_2255['new-build.json'],
    'new.msi': '879d690ed2c0710078cb351c9482eace40188b7b8902b9236aa5798ddbd67d27',
    'new-build.json': 'e688829608b5c2b351426c7fa2033a9da2ed2132450bca4f77fe765196ad5dbe',
}

# 37a79e77 to 2d37d918, 0.2.2264 to 0.2.2269.
UPDATE_2269 = {
    'old.msi': UPDATE_2264['new.msi'],
    'old-build.json': UPDATE_2264['new-build.json'],
    'new.msi': '87f3a0430a3b2a203011f21a6881c0fb4a68c696c7b21497780a5005502f8135',
    'new-build.json': '1a12f37136f103f04c1155a3bbcb1e98b8fa99a08fbda66bec58e1fa2c98ed98',
}

# 2d37d918 to 58d54666, 0.2.2269 to 0.2.2273.
UPDATE_2273 = {
    'old.msi': UPDATE_2269['new.msi'],
    'old-build.json': UPDATE_2269['new-build.json'],
    'new.msi': 'ba9d23857294016c1ca555169c94cfc87d2253d8dac1fa5858b416f6ea816c59',
    'new-build.json': '21986280165ba8bb1fc3ce7676118a4608cdd23b82f89fa9845c80671bb86e8c',
}

# 58d54666 to f6ca516c, 0.2.2273 to 0.2.2277.
UPDATE_2277 = {
    'old.msi': UPDATE_2273['new.msi'],
    'old-build.json': UPDATE_2273['new-build.json'],
    'new.msi': '6197a600202e71d8c5ee95127df84be1e9dba80edd5fcd2abbb38177c6112ed7',
    'new-build.json': 'b327ce6a305d4f73f71f29c5ed10875d40621fae68bffa1df0ba4b9fdaa7c156',
}

# f6ca516c to 83b43f00, 0.2.2277 to 0.2.2302.
UPDATE_2302 = {
    'old.msi': UPDATE_2277['new.msi'],
    'old-build.json': UPDATE_2277['new-build.json'],
    'new.msi': '0451a7862f71d968b92a34a1b2ec98ec5506c1b904b1b813c59027e1199bf60e',
    'new-build.json': '267ec8325999b83c3e4c070146be13221b7b8fc56686de103004f95ebd01ae3d',
}

# 83b43f00 to ebfbe9f5, 0.2.2302 to 0.2.2307.
UPDATE_2307 = {
    'old.msi': UPDATE_2302['new.msi'],
    'old-build.json': UPDATE_2302['new-build.json'],
    'new.msi': 'cbc0c78e52f67c6243b993cf1622315f4097c959d705d148faa442ec599d59b8',
    'new-build.json': 'a801b0bbb9acbc588a8f52e290f52551cdb9fa1fcc37c9b31d635deb84173264',
}

# ebfbe9f5 to 9bd98eb0, 0.2.2307 to 0.2.2313.
UPDATE_2313 = {
    'old.msi': UPDATE_2307['new.msi'],
    'old-build.json': UPDATE_2307['new-build.json'],
    'new.msi': 'c4805eb99d126e6318c52c2f31ff09a78fc129aafd66e906b628e64904e86f15',
    'new-build.json': '46c69bcbdbc8703e7426bc5e94a0f0c09dfc3a9824c22a9c83b78c3f0266d24c',
}

# 9bd98eb0 to 3c272064, 0.2.2313 to 0.2.2319.
UPDATE_2319 = {
    'old.msi': UPDATE_2313['new.msi'],
    'old-build.json': UPDATE_2313['new-build.json'],
    'new.msi': '9dcdeed5add27dc79b691bfff66a62cebf0564af3f379ecd60a84fd7d168700c',
    'new-build.json': 'f89ed4e8a3f0b8c7c8860b886ed2d184b2cce3840e9e4ba99e56e272167fbc96',
}

# 3c272064 to eb9e9adb, 0.2.2319 to 0.2.2322.
UPDATE_2322 = {
    'old.msi': UPDATE_2319['new.msi'],
    'old-build.json': UPDATE_2319['new-build.json'],
    'new.msi': 'a6aa7aca26c96ce85d5ea6f810c44ffc1050df65794b9abb5dcbf273d322369b',
    'new-build.json': '0821b5fe50842e22334ee8a5295fe54a9177867ac548e3ab603e879ebf9e041b',
}

# eb9e9adb to 89770be3, 0.2.2322 to 0.2.2324.
UPDATE_2324 = {
    'old.msi': UPDATE_2322['new.msi'],
    'old-build.json': UPDATE_2322['new-build.json'],
    'new.msi': 'fba5047a296d0ce5f42cf7e779959a9918d24726c6b9de32d412b7ad855af65f',
    'new-build.json': '23fe0d25523b5fcf49b7670fde497d426a9b7df1d5f758991c2f209a8dd47ec6',
}

# 89770be3 to 586c6c36, 0.2.2324 to 0.2.2326.
UPDATE_2326 = {
    'old.msi': UPDATE_2324['new.msi'],
    'old-build.json': UPDATE_2324['new-build.json'],
    'new.msi': 'faad55f7ec44cb20d291da9a963e7c2e6019e902defc1b4fafebffa44b9affe1',
    'new-build.json': '5f8de1bed8e85b28dc1fd65669a096df7d37e5af70c9978506859380e92b92f9',
}

# 586c6c36 to bc7b7918, 0.2.2326 to 0.2.2335.
UPDATE_2335 = {
    'old.msi': UPDATE_2326['new.msi'],
    'old-build.json': UPDATE_2326['new-build.json'],
    'new.msi': '76be7a46a7119eabb8bea41f5a8a308174244ff09436502c46c4948b7cfca810',
    'new-build.json': '9605498972d6e7487dfc187f45168d7b161b00724dc17b630c2033ecb236c621',
}

# bc7b7918 to d0e8d92e, 0.2.2335 to 0.2.2370.
UPDATE_2370 = {
    'old.msi': UPDATE_2335['new.msi'],
    'old-build.json': UPDATE_2335['new-build.json'],
    'new.msi': '75c979b01b744e2f7109f7b68a0271dbb6e13f3208e9d754d773af9688ba4bb6',
    'new-build.json': 'e8514d88cab71d65ae72ef2be2c480467b2ab5a9f3abcfcb81531cacd36770fb',
}

# d0e8d92e to bcb582c1, 0.2.2370 to 0.2.2395.
UPDATE_2395 = {
    'old.msi': UPDATE_2370['new.msi'],
    'old-build.json': UPDATE_2370['new-build.json'],
    'new.msi': '48fd844128e2589035d08d5692bb5e15adefb66f8f90e29035192a3adc15fd8f',
    'new-build.json': 'f37a64624f8c9cd7bc03a71e5db9b0508f52370087a4b462e754ac841cd03956',
}

# bcb582c1 to 6db1b8ec, 0.2.2395 to 0.2.2407.
UPDATE_2407 = {
    'old.msi': UPDATE_2395['new.msi'],
    'old-build.json': UPDATE_2395['new-build.json'],
    'new.msi': 'de9733b1ffb26c8f73268e80dc25796e5d4352450accbe7ba671cfc64900ce6c',
    'new-build.json': 'f9e6842d73cc936a996d919fbc052e68a69eb11dc56152903e23a07a21049b7e',
}

# 6db1b8ec to 56a25007, 0.2.2407 to 0.2.2420.
UPDATE_2420 = {
    'old.msi': UPDATE_2407['new.msi'],
    'old-build.json': UPDATE_2407['new-build.json'],
    'new.msi': '103ff95f0f83706ca792c918c45ff35d583de570f19fb256d6639ca904f5b461',
    'new-build.json': 'e0b4492bcf6bebcaff996ac71282c0d13f001f33f8085ea4df2303f214d03e7a',
}

# 56a25007 to 07e3a7ef, 0.2.2420 to 0.2.2436.
UPDATE_2436 = {
    'old.msi': UPDATE_2420['new.msi'],
    'old-build.json': UPDATE_2420['new-build.json'],
    'new.msi': '16b64729c92ac86c15ef4fce7a1b3100db0d58649d9053c2152b75ff0566661a',
    'new-build.json': 'f9987590242847dafd3419227e8911b7b86f7685d88f2ad899ec874589ee0f09',
}

# 07e3a7ef to 0caf8165, 0.2.2436 to 0.2.2495. First source-built binder.
UPDATE_2495 = {
    'old.msi': UPDATE_2436['new.msi'],
    'old-build.json': UPDATE_2436['new-build.json'],
    'new.msi': '86d598c6eb8b7e3d1c230bbf35a33809cca6f6a4070913ecd5bc48807f10de6f',
    'new-build.json': '8fe042018ec9f00b36cbbb9365b5afae438b14ce736d2694a4d13a6a2000b5ff',
}

# 0caf8165 to af03720d, 0.2.2495 to 0.2.2505. First LLVM-MinGW pair.
UPDATE_2505 = {
    'old.msi': UPDATE_2495['new.msi'],
    'old-build.json': UPDATE_2495['new-build.json'],
    'new.msi': 'ef9211349d7a60ec9c63740866b349fac7258c4d2faaa79972878652f927a387',
    'new-build.json': '3ad8533d180e36f4b357044c3bbf9ec1de4a867187f76aaa7871db46fcdb1c9a',
}

# af03720d to c77a5a00, 0.2.2505 to 0.2.2508. Rust runtime and ABNF credits.
UPDATE_2508 = {
    'old.msi': UPDATE_2505['new.msi'],
    'old-build.json': UPDATE_2505['new-build.json'],
    'new.msi': 'bad054fc59730f9e410d3f281cab709a465ce030db3e255c5554e09ba4e1e501',
    'new-build.json': '7cdbaded413246be74f39b3f81b176c57a65fa5f825e6dddbc8d49e2f60bdffb',
}

# c77a5a00 to 35097ab0, 0.2.2508 to 0.2.2511. Embedded division notice.
UPDATE_2511 = {
    'old.msi': UPDATE_2508['new.msi'],
    'old-build.json': UPDATE_2508['new-build.json'],
    'new.msi': '9c96c963b8ea9fcaf31354d848e9b2277a0715c5bfce44eb13d6c298bf739c0f',
    'new-build.json': '0e9191a26ce608861ee8339869cb461e8331f5ed5f55bc6d0c90a6964c79083f',
}

# 35097ab0 to 6860e960, 0.2.2511 to 0.2.2518. WiX validation text change.
UPDATE_2518 = {
    'old.msi': UPDATE_2511['new.msi'],
    'old-build.json': UPDATE_2511['new-build.json'],
    'new.msi': '778b1c9617d5a663a544d5c9214650fc7c9a3b0ba20e9ad80c122160abebf701',
    'new-build.json': 'd84576fdc9de993a4f66670d413bf8ab9852ad2ce7e5160b757a6710330104db',
}

# 6860e960 to e2845a6c, 0.2.2518 to 0.2.2526. Generated imports for the starter and guard.
UPDATE_2526 = {
    'old.msi': UPDATE_2518['new.msi'],
    'old-build.json': UPDATE_2518['new-build.json'],
    'new.msi': 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff',
    'new-build.json': '052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c',
}

# Rust writer on Linux. Bind each successor to its own exact predecessor.
RUST_2858 = {
    'old.msi': '243baf1b88b19f62c4bc3a64bc6bf971f6f6e2fb2e003173ccbbabfde351e645',
    'old-build.json': '2a3cbfb2c0aea6718d96a5df578e37f2d743f4a497be86453b6b4559f1479d17',
    'new.msi': '6a341ead5074c11cbaaa32a33a6f62753d67e46087c57567813ea312188e28d2',
    'new-build.json': '0bb4510968dc1d000f93ccdfa297469503dd6b60a9bb947106d92daa918f009c',
}

RUST_2862 = {
    'old.msi': RUST_2858['new.msi'],
    'old-build.json': RUST_2858['new-build.json'],
    'new.msi': '34c296b611f10e4cd5551d2b04776bc1ab99b871397ab57d5f800da540f0e41a',
    'new-build.json': '8703c7011f303ea87e539825cd8141225061d9046fd9efb5c875c847874e4460',
}

RUST_2930 = {
    'old.msi': RUST_2862['new.msi'],
    'old-build.json': RUST_2862['new-build.json'],
    'new.msi': '822b32190f066393737042d21202a3510afa72ab3b15262a9cccc8fbbef755c2',
    'new-build.json': 'd65c9a53a0efcdf01aa96809ecd4a59df6443539d97921b20d4cd6138a18fd3e',
}

# Each normal WiX predecessor has exactly one successor. The standalone
# installer is also exercised separately against each WiX candidate.
UPGRADES = (PINS, REPLACEMENT, UPDATE_1932, UPDATE_1948, UPDATE_1965, UPDATE_1978, UPDATE_1986, UPDATE_1996, UPDATE_2002, UPDATE_2010, UPDATE_2017, UPDATE_2020, UPDATE_2028, UPDATE_2038, UPDATE_2061, UPDATE_2071, UPDATE_2079, UPDATE_2091, UPDATE_2099, UPDATE_2105, UPDATE_2113, UPDATE_2121, UPDATE_2126, UPDATE_2135, UPDATE_2138, UPDATE_2155, UPDATE_2162, UPDATE_2167, UPDATE_2171, UPDATE_2180, UPDATE_2182, UPDATE_2184, UPDATE_2187, UPDATE_2189, UPDATE_2190, UPDATE_2197, UPDATE_2209, UPDATE_2217, UPDATE_2222, UPDATE_2231, UPDATE_2237, UPDATE_2255, UPDATE_2264, UPDATE_2269, UPDATE_2273, UPDATE_2277, UPDATE_2302, UPDATE_2307, UPDATE_2313, UPDATE_2319, UPDATE_2322, UPDATE_2324, UPDATE_2326, UPDATE_2335, UPDATE_2370, UPDATE_2395, UPDATE_2407, UPDATE_2420, UPDATE_2436, UPDATE_2495, UPDATE_2505, UPDATE_2508, UPDATE_2511, UPDATE_2518, UPDATE_2526)


def verify_pair(directory, *, exported=False, inputs=None):
    """Check original media or the two generation directories before trusting their receipts."""
    builds = {}
    # The last WiX candidate and the original standalone installer can
    # each cross to the corrected Rust database. Never admit 2858 for either.
    wix_to_rust = {**RUST_2862, 'old.msi': UPDATE_2526['new.msi'],
                   'old-build.json': UPDATE_2526['new-build.json']}
    eligible = (STANDALONE, *UPGRADES, RUST_2858, RUST_2862, RUST_2930, wix_to_rust)
    for generation in ('old', 'new'):
        msi, receipt = generation+'.msi', generation+'-build.json'
        paths = {msi: directory/msi, receipt: directory/receipt}
        if exported:
            paths = {msi: directory/generation/'prototype.msi', receipt: directory/generation/'build.json'}
        pins = None
        for name, path in paths.items():
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if name == msi:
                pins = next((pair for pair in eligible if pair[name] == digest), None)
            if pins is None or digest != pins[name] or (inputs is not None and digest != inputs['msiBuildInputs'][name]):
                raise ValueError(f'Unexpected candidate MSI input {name}.')
        build = builds[generation] = json.loads(paths[receipt].read_bytes())
        if pins is STANDALONE:
            if build['version'] != '0.1.4' or build['revision'] != '170eb55a178f121aa570d42730b572cfc4bf9093':
                raise ValueError('Expected the original standalone Windows x64 MSI.')
        elif build.get('target') != 'x86_64-pc-windows-msvc':
            raise ValueError('Expected the Windows x64 MSI target.')
        if not pins[msi] == build['sha256'] == build['repeatedSha256']:
            raise ValueError('Expected the repeated Windows x64 MSI build.')
        eligible = (*UPGRADES, RUST_2862, RUST_2930) if pins is STANDALONE else (pins,)
    if inputs is not None:
        verify_payload(builds['new'], inputs)
    return builds


def verify_payload(build, receipt):
    if build['revision'] != receipt['revision'] or build['archiveSha256'] != receipt['packageSha256']:
        raise ValueError('The selected Windows payload does not match the candidate MSI.')
