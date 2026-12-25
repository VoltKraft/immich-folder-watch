"""Stage the private Windows x64 compiler DVD from the project's original local inputs."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import runpy
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[4] / 'artifacts/rust'
TARGET = 'x86_64-pc-windows-msvc'
REVISION = '6dc70469977e364a35faf196b97430897ff9f048'
SOURCES_SHA = 'b72dccad9a1e6e9287b6172b60bd0bfd1c2b4091521c0cdbf3a86fe101a00088'
CURRENT = '589014bd62d2fed1c67958b826e7429aeced0bf1'
UPDATE = '170eb55a178f121aa570d42730b572cfc4bf9093'
UPDATE_DRIVER = 'b95fb13b6157ba0d0b7d4c0d98b9eb1d81fe1ff9'
UPDATE_INPUTS = '8ce4af4a8700f168766d2fa8aa7cfb21bce8d9db971a7ad0078d5119c649714a'
# Each measured DVD binds four driver files. Keep the Git revision and
# digests together when extending the checkout allowlist for a later disc.
FROZEN_DRIVER = 'ae5efbbf233f70ed539ae781629fb275ebc37941'
FROZEN_DRIVER_HASHES = {
    'cold_build.ps1': '8f6e4b3d6f3a3c96e1a63e70ea5ad77178b0ed7f5e2c1b51c431e07a62421d96',
    'cold_build.py': '337a517dfbcb908abd93b04b0bec80c937aa9c8b6589396c79758ecac5555c18',
    'coff_inputs.py': '3976b137a1b03a8b3aeaf7adee09513e189fb56f3092b2cd62da30ce643ff318',
    'guest_checkout.py': '6c4a622b534f44d0b9cf6b786e6228d76f94c3e733e3fb1edda25aeda63cf2a6',
}
FROZEN_CANDIDATES = {
    '56a250079d0ebbe4f2751c9714648ad801ea706e': (
        '07e3a7efc245916cccf2236985b6cb91d56fd93c',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '07a62e1af93198fd6f07a1145f6957c11f9f4fdc31a5e9e2742255d1b1768562'}),
    '6db1b8ece884a478711654c55f791936b1730699': (
        '56a250079d0ebbe4f2751c9714648ad801ea706e',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'd9404909a4731e2cd8fd06e07bc74a313223519abe02b80b878cfd1de9c3083d'}),
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': (
        '6db1b8ece884a478711654c55f791936b1730699',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '4a0090ce247339266b5715e84058d127bf9df934434e2ed2b60cf50eeca54fb4'}),
    'd0e8d92e854256ad7416fcade700aa41049c9293': (
        'bcb582c189ec9a4f81e98ce75241614e716cdd5d',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '1ca24f2a3e4227884c67ab0de46ec199b93f47056fb717af90446984e994e0bd'}),
    'bc7b7918849bf5d16f182fd3b583315599b774b5': (
        'd0e8d92e854256ad7416fcade700aa41049c9293',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'a4268bd7196b0e3dd2bcc87003d8798e6215167005b01104af001150137fd2ce'}),
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395': (
        '5305ebd6718542fc59151f61d8a1032f558f1801',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '32f852a787d70e6c406eefe6f278a6071f132a92e9ef325e319096511363741b'}),
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc': (
        '4ed46e54a2b1115bb9ef015946e883c504a08698',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'ab8c528822a6818df8c59599cf5c6c1b2a20438460ecc0d74001c81aba51816c'}),
    '83b43f00850439d494ff33454609e686cacbaa27': (
        '470e7612a9bc960cd42cb1fd6f30fa52be455d90',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'afd918c6ad245ad0090d16cedfe1ba683519b2e1c4a1aefecdac5d31ced35e90'}),
    'f6ca516cc64acf0c6591f03946548c9c3cc12851': (
        '07ae5ed2ad5a49cd226e85c371ed71452cecd5b9',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '51cca176c83f7940d011286be7fe04b5bb9cbf703ddadfac969f721e91297bad'}),
    '58d546665ad7dd1b74c445563b025ea3dc1974db': (
        '1b5656b6b40aa74e290441bb393c01bb971852c2',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'a5014f2b2b9caf8586823910e4c8ea7bcc7fda812891d8cf60417913e269555e'}),
    '2d37d9187c717f32d2100b5fd269165bedfc8515': (
        '0db7043104b90c504eef8b5cfa922abe85f6af05',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '584e4e42a7bee64938b9c349f9a2e532ea3553dc721820223bb8166dc0a16044'}),
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917': (
        '075c0dfa468abd9f1726034aab1c512522c9b3c2',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '38b14f7c9fe95afba6b1e918cdc9a51a3fc14b275cc2b658681cef4d6292415e'}),
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170': (
        '99d7f5d1874d226ceda19f3c7924e50e3c585b19',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '4424062e2be117c616bb842494097d00b2718a5e648735b1a541e42036bde4f7'}),
    '00ef48f4fca976135323ff8f360a69aab3244cb1': (
        'b14fc68901a758201fe4cef75bd62917fa691cc6',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'c1b9d13790a2467e77e8c5eca6aaad5ad4ae2ba371c4f82773a8dc9bcb93ab6e'}),
    '567c847299727fc1e7bd24791f043bf2f77c0102': (
        'e59baeec5fa14299749406346f6c4ef690cdd198',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'c2d1c5e4a1e04bab43b07011f931bc3ba058c2dcf36ad1ef07ae25cc083f6aba'}),
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0': (
        '69a99569a9212d153fc9f753bc6ae01b1088fcf4',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '86a9858343910679970244355ebb0183a45fedad90749a0e11a9bddbddb3fa22'}),
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5': (
        '15daace94c1172082e466553dd5e4e5416fa5483',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'fec621bb134943f0c42ed06c69dee4bbd49361341bf2269b19894c19691fed3f'}),
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac': (
        'ef471fa638162b77a94de89de43100a3d640474e',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'b0b0bb414bfe6a9e0bf844868b596a922bdcc527bc8b62eb18f2ff0c83df39a0'}),
    'edbe202430b4232cd4c49c5e3728d214f0820b07': (
        'c14ddb12960f364d702d7093676bc12a00d1317f',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '6ea2186d87aa7ace5a5dc70982fe645bf8b63d1c11a36169ff032769341ea396'}),
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f': (
        '5399dd976f3bbec2f32f6475a236ed017cdfb115',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '4e46dfc2e00aea1073f80afccb583775b17ac224747205d1693de570d52227c4'}),
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62': (
        '64ac21d83e8d158c06788c2ce57784d9f43bddd2',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '05b6e88a2b182cece57321a14c300438f3f672422dabe951ae32d18f576c45f3'}),
    '0b717dbc23217861094403bd0d29c20d08ca4e2e': (
        '3c6afdafa854824e372f247a8eb794ba31840cc6',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '92fb5f5915e4ee9ecd7aff83c3a911b849fb2fdbe8956389ef41eca2586e2ab2'}),
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722': (
        '1b0b2dc11d2ca303ccf6bc1e4b9d1dd0d06e8199',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '561809c941f78af060a9d6e3c7d427b5c0c7f43cbe33bcbe5b0bf9083bc565fd'}),
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e': (
        '7f442ca0eed3e2c562f0e5c862b8ef5e2fdd2760',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'b5b6906c9dfad157343e285b602ee443032e2ce9ae531db5565fc8e0d4a07c56'}),
    '49860d2b5153e6279359a7bc939666a216916aef': (
        '63751858da4ee98c9e9cbd17ab919c3e20251b9d',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '4e178af64b6a7970d9560e35b6e8e23cf4d79958f339e802b0c073c7d5149d44'}),
    'a83ecf87cebfabf171644a777eec9df0002b400d': (
        'd1fdd7b912c943790cec8c4eb946d296a60ebd23',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'a0f2348ccd9cf3c91c3760be37499e475ea58839dbb1f63fa1297e91d8d7aeff'}),
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe': (
        '96b38f81db1ea9fc0e327b94cc12f1f09d4c98bf',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'dea22f273b32a17dfb397737b37504884984a780b2eea7b34e123c985ca70a55'}),
    '9153d990cc4868b043839c9288f9c14f4ef56579': (
        'cc122510dc8fc10f10b2993c68b4d0ff8f5b7e35',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '2ceda09c0376a0a5309dd5c73ce615aa9dc55612e0ad3b2f36c2781bf323ad18'}),
    'b38fec328663985b84575b55d61cb08c5c904332': (
        'b8d4956e55583203c72c51ec90b082c74dd7028d',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '188d324064ef32f265d6b9b8115b9474189bd9ddd2348ba53a4d1d928cdb3979'}),
    '1782c07f84f89d880aa7639234373b7d5db6f225': (
        'bc173415fa0bdf1f1b162e1a933c000bd2a394ea',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '0fc9f5299ccb582761ca6b25ab8eab6bc9529dc1db885c42a4b569d152b801a2'}),
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976': (
        'c9b51532ff70c25e945582806385e81443b721d4',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '6a0edd346a6cdeb37dcf89f0e73aec98a5da0f3f5b40def64001cc62ed872888'}),
    '78c476695b51adba2a429bcdaad1e8462fb63ecc': (
        'a31f91a4c7c9d37c870257c46f709f38a981afa6',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '1ec05de3c6dd3c8c06c2a2d9c1eeaf5e78311852755bb5e243c2fa2d2b2ca7b1'}),
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66': (
        '2ed77f70a904851df3a682519f8eb94c0c71a04a',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '6d2e8bb82d7a76693661fe86ccdf5d3d79f7504d4dc76d02db63715c4fe38928'}),
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d': (
        '75be7af447bedb4d7c1eb6a11a3112cc5dca6b7f',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '20ea41987c963c7b85f0ef65aa2bb7ed7b6cbfd013f534745e8a5adfdf20c731'}),
    '982ec3a9725a353a7140da1e1c8948528c978d6e': (
        '4fb3313fd16dbf19677c2ea6485d215c819ab2ef',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'a31dbde4744770985eda6334e05de793dc7af4403b38fb27708c20391fe7ec74'}),
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf': (
        '25e879ef7adc868ce6feb22aa4c4b978427662b3',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'd361ce1a985ba174f489f7ef416159c56b84d78ea4567def8fdc2400d38a2a6f'}),
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1': (
        '84e8b3fbd1441eab2d74a25a8f4a9751e1eb0ecc',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'd99763dd8cddd2bb9cfc766074eb91d39c65753cdd56d0d874629cf243f50876'}),
    '659dcc94dbef2d72ad33e375680aad1db17186ba': (
        '79b81cc357eaf7b8f952a1cf05a1045775029d1c',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '164f4725790ae51b9e973879269c7d36286e962ad70b4a196f3d99304e759a71'}),
    '473eca1e0359b33561aef7531243c9dc78895991': (
        '145f643642dc60c14a53cdc1bfdbf05d1762ec57',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '64ad832c76a34232f9643278d5613f890ce29a37301dd3f94d8dc03c21e8b1c9'}),
    'c4612411aa52b1e4f570326342305e8452f4096e': (
        'a3326b356d98a70796e03bc98aa1f1704d370907',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': '169291ffab9605df0325f43fccc3ca44e8dd83dc4220a649ff2a6f0441927d9c'}),
    '25221fec504d627563d0a3a29d1b8dc0cbdf080f': (
        '38239d22a85fc8545898a0f0ec8a5ebdf09ad841',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'fca38b2f7b941499807736e7cf5d5f747dbe9bd4f77eb628e2c7c8e321b556a4'}),
    'db0ade092c6d1b91a3b24a41c5075acbea7eb93c': (
        '03eafac939d8b83bbb40a11d2222d757bd4d3f46',
        {**FROZEN_DRIVER_HASHES,
         'coff_inputs.py': 'f44b78b9897206ad1897aab46b351d09b8b3744b9bff1c5206d1658a2650f539',
         'guest_checkout.py': 'beb7121a69ae2c6c5095becd21f18a08c3cc14c25b6a94509843bb536d770426'}),
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06': (
        '54b2613e8c7904be387aa05d6745b5645d8bbc42',
        {**FROZEN_DRIVER_HASHES,
         'guest_checkout.py': 'b115e38b5f3ab7da1ffcfc8e1b24f37d59244f3d5a0c7a988ef6711df75b0235'}),
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e': (
        '54b2613e8c7904be387aa05d6745b5645d8bbc42',
        {**FROZEN_DRIVER_HASHES,
         'guest_checkout.py': 'b115e38b5f3ab7da1ffcfc8e1b24f37d59244f3d5a0c7a988ef6711df75b0235'}),
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b': (
        'a27ed56cdd5daec3ffef18de9f3347d4b23573fd',
        {**FROZEN_DRIVER_HASHES,
         'guest_checkout.py': '78255eb4be1d6f09c0df19740de4e6fa7c7c50ee9fb0d4e6264fbbd419261e21'}),
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d': (FROZEN_DRIVER, FROZEN_DRIVER_HASHES),
    'a531bdfd6b57fc6ccd0288ec58f2847142db4e78': (FROZEN_DRIVER, FROZEN_DRIVER_HASHES),
    '08551812640401294e09668d7d0e70f6f52bc3ea': (
        '918c0ecd5d35ea0f994f9953f4b104f8320ae4e1',
        {**FROZEN_DRIVER_HASHES,
         'guest_checkout.py': '7a60372f94b59a4f6d9225a52aad60cd32bc6efca004036c7e86373bad6478e4'}),
}
CANDIDATES = {
    '07e3a7efc245916cccf2236985b6cb91d56fd93c': dict(
        sources='5d022bb3495c8a0cf8abc4467bc34c1bebdeb731a4e7076d8d7403c212cdd623',
        reference='8a9645d2c46b1f0e905c9b497ae5250ccc8ff75e31eff65a1b79083747c3436d',
        portable='b18bc0836512834a78d5a35eb29cf0c9218e8fcb8c8ff4de5e815f67096d609f'),
    '56a250079d0ebbe4f2751c9714648ad801ea706e': dict(
        sources='72d58df9786d505ff73ce21954322dbf5197ea76a71f261448286ff6eef38b10',
        reference='890b732d0b66bc58430c9229ec6c6d79a5c3c35fc57c44e76c1e049672ac5d3a',
        portable='0bd25c8d00eb58db765de5901c22c75f07f0e577ca781bdd97d5d9b2dd1ff0ee'),
    '6db1b8ece884a478711654c55f791936b1730699': dict(
        sources='0bb71113d89d53db677a0ea118dfb8df6c0b6bd61ac39b255ba94ec7abea9b09',
        reference='22f445527ffda39a5e55332eab9113744d716f70cbe73fd5b7f4c7238426f379',
        portable='08a3b72167a356a07083cd7f862f8a119dfdd76bd64f27dab86ec1a6b209076d'),
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': dict(
        sources='d3fe4fbd52978ffbb00acc940e38295325072eb94adec6f5d65e2bbec3af2bdc',
        reference='e3fd8d473f871f7944d41ed0476afe2ad443c6cbbf9499b307ceb49fe42e8b84',
        portable='f59827ff29f951bce0e74f66c2f27be5fd320954bd9a6b9d9e77127c84b2260f'),
    'd0e8d92e854256ad7416fcade700aa41049c9293': dict(
        sources='7e2e0c67d7e75e4246e55c09ef53a5838121463a5c3c325825f7f979089c642c',
        reference='7fd680441c1d8ff62939822fe911c42c2c56818b342da18376af908d2a14daf0',
        portable='46cf2230a718d278574aa541a8336fa477cf81d9b77522676f19ccd8e99fcd8b'),
    'bc7b7918849bf5d16f182fd3b583315599b774b5': dict(
        sources='ffefae5e007d1599700f3e7d0428cf0458598059fc690164f15fcec451700932',
        reference='95a89343695a5017dbf0f4d593d89e6e06c9c698c02db904c973819281a12d11',
        portable='c2897b09587def96c2a58cb818705985370f635e9aae9ac08824398676e3a57e'),
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395': dict(
        sources='0d16b436944ec54009f995f46772077c1751e06d2252fea43a6bffb84cd929b9',
        reference='07d3b7a7a4d3c139b2069d0804d268ae3e2e7b787070f735a48b4a2c6456257a',
        portable='246bad1612e1b31163df4c112e917048000005b81b2ca262ee2ac822b6955cbc'),
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc': dict(
        sources='0a3fdc2f37eef2a17a29be52fc0e24d1065edb434980231f81ca1569da38c9f5',
        reference='fb4ddbeef961b6bdd85cb6ca2c25ffe6800642739c75194f43328f4f58ebdf7b',
        portable='1a51057c7a980f1cf42399bfec626534b69bf8a2de9e1373a6b657677a92af88'),
    '83b43f00850439d494ff33454609e686cacbaa27': dict(
        sources='35e5345a18ba5573143c73465eb741f9ee6e836a1699d39279b8dd2f3be94bf6',
        reference='5cb83c3b9e0513be4b8753c58e7b01524378e5275b3cf1c8a92eb529f45f923a',
        portable='09862cbb1a964233a6342fa2777f4cbdc312fbab7eb78255e4e6a6da30726720'),
    'f6ca516cc64acf0c6591f03946548c9c3cc12851': dict(
        sources='977fb0e980365fc3f28240a78b0742c85c965321a6711ec020688e1657266353',
        reference='6174b4b7fc2827dc81d1366127927d2d1c210f96756dca80d044d56bec7649d2',
        portable='6d4d84bdcea7d970cc07540dacb60b7d6e6ce8526661e7eb7dce659d806243e3'),
    '58d546665ad7dd1b74c445563b025ea3dc1974db': dict(
        sources='716a8810b7b9b828e9a68b325f73df53b81a012dcc4531f36ba26fa77d5ee85f',
        reference='31ad54770f6242c1e0c3488a7fd41059ae9d91d2e5bd9c8beb12d47613bf94be',
        portable='5c435c93755ec04e463139aa3cdd3384d4c37a92dcf583a8f45065861b5b04e0'),
    '2d37d9187c717f32d2100b5fd269165bedfc8515': dict(
        sources='ae93289ba23abcbfda8d9b15cc859ad2a41c849cbbbf68c300c43ebec071bc9f',
        reference='854e857e621e2ef99e406738e4e19fcaabd435497117b864fcd78eda6b0d5511',
        portable='5bfeb40760cece0b20525effe3e867d336ec296eeb41624cab036bd49444df53'),
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917': dict(
        sources='3a8a2a280b06e84acefe1a5eb29ed2fab5b3feb5187e5b08aef465d60538dbef',
        reference='dd4a45809fe546c156d88d17a68dbfa0ca4c3f049edd2cc30324ea4b69f18b89',
        portable='ae2d019e6af12c9877bac2574d2e27087d8e3868f8daeae1531d2f7e522ec06c'),
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170': dict(
        sources='135056940775ccb28f014dd5ce86796634d6b53840b8b1e611644dc0cd1aea27',
        reference='c30caaf3fbb47e2bd1d7d61109af262a1589c8ed4649cba57b898be5512e6088',
        portable='c258cb35462ca28c0438a9de4ff6b783cbc410f40ffaebe6a7d97b2a426d6ea0'),
    '00ef48f4fca976135323ff8f360a69aab3244cb1': dict(
        sources='34d1ed4c82e76478f0bcec18228ebfe9bea624d72ae1eb2d585dd3416413472b',
        reference='4e0067948638793320b6cbb0a32e5d0c7cf4c89107e6f9aa2ca9467a9625777d',
        portable='887aa3965b51d39ba037f4ef0d24c23e38bfba9b879b4ee443a2c51f5827a018'),
    '567c847299727fc1e7bd24791f043bf2f77c0102': dict(
        sources='283914371e27fabe2464a976f247b34f40fa3c9dfb1269515c09faa8e1556de8',
        reference='7b33f6a00e0561e329f7f8befa6320e5f71ca70fada40acb49428f56feb7e06c',
        portable='0c8cf3ddb96c8cefb6b3123eb52910dea1931131d1a5a8f65ca408c1888d269f'),
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0': dict(
        sources='ed59cb51d1e4bb2818899c122f24c98a5bc0aecf7a8e138b1757986a225129c3',
        reference='85c87dee578fbe3914f7fcb33d78daf91bc07893800928fcc67c71afc46146bc',
        portable='7c8b262ad576e854984080e6ae5db5fc8c194a1c8ef07b972e38ae5ce900c721'),
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5': dict(
        sources='7381c9d60cb80b122af25aaae80cf0437564360604b0dc9a2e97b5d0ccec1d90',
        reference='0d531624411f8e31a2aeab410ce7ce777ece508399f0f964d5022e6d42414be4',
        portable='167908236cbbc63e5aa7e275061e9bbbf9eb40c5ef9c4ff37d34d87558f9990d'),
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac': dict(
        sources='d7c14b8b782a1fd3cd12aeb33f4687f5f4a951c00b65d058a39a667076d6ad45',
        reference='1dabc50106ccfcd24505b8025ed8195548994d3a80b232cc987d73371703f6ee',
        portable='37a2c7f60e429590c521406aaa6245c6ae6ad42871e11fa67760e8f2eb66de85'),
    'edbe202430b4232cd4c49c5e3728d214f0820b07': dict(
        sources='d436ce58dcda1732683c557b460319078dae98b0658de6fc4b76adf9da5b4003',
        reference='16786ca1d965e8fad597884672b72e6125b3d6bc7af2ff0ba7537530d0e55db2',
        portable='d918586514e710590d6d83719b2814f551db923eb70b815c1dd0a0b8eb2a2075'),
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f': dict(
        sources='0e4682882d8dee2697510b7146fd0d44146f89eb19e7566e32f38199dd81ba01',
        reference='70d47609d1b38f6bce939e8f4789add2a01c7abf941954aa7561ab9506c9101b',
        portable='e72f1b1c381f801f2dc28179a777a12d2847ba70e0f5f17bfd4a36fff8aaae55'),
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62': dict(
        sources='6cb85c9eb15d1e5dee517fe86056ca04374616fc2f5f030314c347d8f78baa06',
        reference='929fad2fc25d8344fe941ececb6a4562b3ad11fc79bfd70d11fcfdde2e07c642',
        portable='980d58d860301a144d568c69fa89cdd2f5d54249384da626e61bb39301ab34c3'),
    '0b717dbc23217861094403bd0d29c20d08ca4e2e': dict(
        sources='5c0f98f263625ebdbed434ee37aaea02b2adcc1f7fc1e05377cd6324129b0a9e',
        reference='89f228e6f0bf16a7de9a44a6a45bcc809571330ae1efae3131cc04869f7e52e8',
        portable='70aedce80743a34b0170d9e58a606787301bb6ba37152e11aa923a559bd0ee8e'),
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722': dict(
        sources='dc40018095f4f1b8260a4e266f9e719e76f95882f4054b392aaf38f6f13376c7',
        reference='8f0dc1cdd1327fff2c7308d6541a60e6fdf2e8879459b36247d2b2ebe2ee19cf',
        portable='011db50926959a0bb2939695e207b0a8b3409d3cb526b6153ba28687ba97dfef'),
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e': dict(
        sources='5e6f8d9b675c08567de3e27cdc70df57794fd08d795457e23b4c187258e2c15a',
        reference='9a257bbd2b5845aec2a276232830b09f326cb87f9a41b6d1ab086b8e80e4aafb',
        portable='2c0f9e5b581ac3ca3db7b8ff9624f02b51889628af9d31ec8e973b6e7a9640c5'),
    '49860d2b5153e6279359a7bc939666a216916aef': dict(
        sources='35ecd9ff3c4f9fd3cacc61667bc57032fcc233367bc8e36daa9da397bd7e270c',
        reference='0fa2ad0089bcd4e2523f97e45da1cbbfd045a7ef91bb00aeaa1c8bb139ed3e58',
        portable='072445924a5af4b466e2637effef9c566df056f3ceb35f93ad7e77d8f735f987'),
    'a83ecf87cebfabf171644a777eec9df0002b400d': dict(
        sources='96c0b59e6fe3b60bcac2b0714c129615c419e08a4702095d03db1b02eaacd97e',
        reference='6f6f3d75e342c6665d94aa5a0bbf362c73c5ec37f8ae34f4809eef9b289cb853',
        portable='ca073e993ce3637c49e5e940bffe67e3a0013e928a47e51b70e215424cf9ed7c'),
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe': dict(
        sources='3eccbdd47d8e06ac8b7e168d24d924e704e5f70acc5b39ccebe61071ac28482a',
        reference='a2f2caa2965ee5f2787a4724e1deedfb5e4f31a355bd31558850051218859eea',
        portable='a8d7da6051b47d84eb95ded279e82722c877c2fa22a517d771fb77581671d5c6'),
    '9153d990cc4868b043839c9288f9c14f4ef56579': dict(
        sources='ee14b4587553631dc3a994ca9cbd3e0adbddb8bfbd8a2dc794e1905dabd52baf',
        reference='e46c9f88248108416ea072757e186cbc63df24bee27972285a73e37ff09d92fc',
        portable='492fd7b9d23eea8bd2c2c4907a516038f63c73ce2dcfa276499b1c1e8508ea21'),
    'b38fec328663985b84575b55d61cb08c5c904332': dict(
        sources='060ea2542705cf4acae6a00cbbbac897788d6f9462cecfea6842a174af3ae440',
        reference='9d5554ac65410580f51f642952b6970c23d9af7bf692f463c2327f763f43e064',
        portable='e30be87ef190e3d2d872ee373419784f45848aae773f1d563d02a1c401495819'),
    '1782c07f84f89d880aa7639234373b7d5db6f225': dict(
        sources='e72b90a118a0053583a91cb4b70fa97f5c8dffd98111e773cc6e23904270ad7f',
        reference='2578c91fa24b2e0c5e9ac4237f9d2fcb59a037883464c9c33a06e2809e27fbd9',
        portable='b407a672fdeee94ac62349b7d6440827ccfe2d912727ab628380d993f49931cb'),
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976': dict(
        sources='55d462e7c11b5a4b9fe6722f265481294629dcdbd3b9a9d8145a6acd2a749c7c',
        reference='7fc4ab9a3750d5786b135d54767fef25166f3c43e28489e834142c3956363a67',
        portable='ac443404937acebc355ff074eba3937ac9a73ce5c985613c05970e11eee8202a'),
    '78c476695b51adba2a429bcdaad1e8462fb63ecc': dict(
        sources='3d144b1447c51788b5a1be8fabe2cee53037a71f04f9fb7a438e5d1b31086e89',
        reference='c88b531be59de6301b4fb398c4fa9fe4564b9d9da87701bf34d3db2e6f0cece7',
        portable='bf963a666ecae11bacfaed53b9cde747be853985edfb593b57904c674de00de9'),
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66': dict(
        sources='43a86fbd3f3e988673e4ecab8191737a9647a8b3aa9e186c514cdf07ed7eadef',
        reference='f0867d390b422076247def3b5b3d578d201b3dd6dca34372e7248e5ab5c64038',
        portable='58f089b7141a0afa0f6d3688f3076fe55493fa40e461bb7503ed4085fdd35d40'),
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d': dict(
        sources='8a8bfd6a4c5202cc0820caca86f3c2a8e487aec2db90d6c4c06740a876f8799b',
        reference='eaa9c83c3a868b1e1dc355fee4a66d4159a90bc78356bc8b356eb3428bacc877',
        portable='f776e219270945ebe61577579a2376941cb7cf4e67caf8af57b8b147f72cb27d'),
    '982ec3a9725a353a7140da1e1c8948528c978d6e': dict(
        sources='ec1c4deed6d37c691c28f06b5750f8a902e053afee640d5b7cfcab78c1806fc8',
        reference='b430047d2f6c551e7601f73e89fc63bd1a576aac034df20cc163cfa1442e9681',
        portable='1c2471605e71cb52f75f2f6e9d5f1208cd681dda24a30d2eea37013aecea6371'),
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf': dict(
        sources='69a29a1b0ff6776eaeb6b14a1c9a7d77fc17f5bf21e9a859a21692a87a37ee47',
        reference='44f1dabb34494d8d52cb1ad969f1c58511548784292a269dd8a5aba38e453ad1',
        portable='902d328d6592a60e0b93a512780bd546a996b17f8f59a634f9cd5c0131f18aee'),
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1': dict(
        sources='f3473f0fd1dcbda04b1574fdfc3e4f8039d357bca69764dd7940edf17265b7cf',
        reference='2d10ea6ce16eddfaae6d2e0d06a4f8d7c61216eadba809907b05844ceea786fa',
        portable='c5ce2ce16b8d78cc97efbec1728bca09daea8bf61b0a53b04272b2c7ce7fd052'),
    '659dcc94dbef2d72ad33e375680aad1db17186ba': dict(
        sources='63b7eac3e3b829c35ccc8152215cb787ecff4ccf49ad6603ddfefd891403b117',
        reference='9bd331bf365f517d15e6cace1ba65c17089a228e33305113e35fd0db67ff85da',
        portable='fd94aa4933bec1badd4acfb75778dcf64e0718f1e663ebd311dfedf05aa9052e'),
    '473eca1e0359b33561aef7531243c9dc78895991': dict(
        sources='fffe5a988e397e65b8d6f9123df2c77543ede996b2d07779a60067bdb30d6432',
        reference='6681047dadd7314c12fc5f4985c3909757b224796c6969aa6cb0091b9c534511',
        portable='a2b4dfc0b5e6872dbed03c60f7bcdac1d4820c6a3b3acef6b7b59cfa3fd9ff4d'),
    'c4612411aa52b1e4f570326342305e8452f4096e': dict(
        sources='0f19bb9793882267c366fbb43f651b7f9bf370c3b5df1501f0a0325952de1ead',
        reference='b6270be9701cb5e55c752d7e582cc0f2fc8433100a195e3590ac8a19b6e1e417',
        portable='18e46b35c4ade68ccd3350ff08dea9eda4592217c43313464fddb432c0322611'),
    '25221fec504d627563d0a3a29d1b8dc0cbdf080f': dict(
        sources='fb1807def86d2f7f9e58d228489587b45242734ebe090a56b05e0160e8e3f49d',
        reference='ead05562fe8efbb82ba56028b6db31f9942c638b99809b1ae1f178b36dcf6652',
        portable='0b986afa3541cfa8a268de3c2178f51dda161999f8b1f9767ae8ee65ce5b3306'),
    'db0ade092c6d1b91a3b24a41c5075acbea7eb93c': dict(
        sources='32c9c129dfaa1e3deda5ae86d437c2ec665d21464327f137dcc6c78cae6a2195',
        reference='66b07277bd513d6b5fe4e9f1a97833bda292f53c1b6f4e15b2b8837672016a0f',
        portable='b8464276919e9f13e8c49892e7e1a9a9ad19c6ed7c90bf27a44136dcca9bd78d'),
    'dab7a4d5637924fb013f96e0e300b31bbb11ae06': dict(
        sources='c6a4debe92a0b8b29dd13683e5afcb11748f3e49f2690d2c629cd93fe52a7a4c',
        reference='97eb457e4b42119c7fd9167cfbc584f0b3706f3d9e67537fc7a9f492c568520a',
        portable='3f5ac0af6bcea75c10fb265c882e1a905ce873cca226298662495fb2d8fc1393'),
    '77569b9fdd139e4f13fece40d4d0cf8a87a6ce1e': dict(
        sources='df9797459d6d5676fb90755150a83e42ab5ceb687aff44aef61cb2faa34f09d7',
        reference='523ac30e9f3dbbdaba9b5f4006a0d4b38f39d5690e7d06f4a26225c76053ed7a',
        portable='35cdd2a727718efb90d921b86c085a0c020af2f4d057722f9625eaf711a93922'),
    '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d': dict(
        sources='1ddb78d1084c4bfde3ab81808dd7ad5efae6515629ba7680d58abee487993aae',
        reference='7f18630fdeaab263bc59a03e1af7b20c285060b4ba983076338e58703c63cb62',
        portable='158e70b79fc452e2dc072210a6c215c0a1823d7424f80696461d66bd8316841d'),
    'a531bdfd6b57fc6ccd0288ec58f2847142db4e78': dict(
        sources='1373d8844ff4c8c861e67af9f8812d4362a3c204c50e175dc772fa5aaec4bedd',
        reference='5d75de74f4a64ac89adab5ea823bd77fd31f56201707d530f9db306d930bf5be',
        portable='8380f59636ba01a64e1fa62cff71f031bf5f60226097b0a235158a442854d2ff'),
    '08551812640401294e09668d7d0e70f6f52bc3ea': dict(
        sources='333a566409aa77d1c4ec4fb68f8650de5505aeffee97fa28bcb6a9a9fe86d436',
        reference='d34a0eaee1fc25a96aa4e9593d99d8a4acc917fa5f9a711a5dc17c245c25d24b',
        portable='e5be00b4d0da88a2b51ef99ba4456fa9aca962db87c4a157e986626ab91f8078'),
    '0bbaf0d7ec7cb127a6aab2251c7729a70b2f4d4b': dict(
        sources='6baf9f01b09a765b58c6add7b119fb4dc7403c282e131523b61bd27c95bee0e8',
        reference='d51cfc1e5cae08929a016eba0ec86c89f927adb749dd71ccb111e1e299ba3cb3',
        portable='f5630df13bd79f35d68e70aca6289d7bef6695c6a0b941538d096d37c859083c'),
}
REVIEW = {
    'inventory.json': 'd1d2398653c898048638c27a07c62658037d59b2cdacf1c477daa371a2b8e32a',
    TARGET+'.json': '2ed9682bc7cb13ca10c757dedc5c3e24211616747fce8090db8a5bd7888e34a2',
}
FIAT_REVIEW = {
    'inventory.json': '8ff91fb0fdc418d2e199df32581a8d975d9cbd656781311975bfac44718e8425',
}
UPSTREAM_REVIEW = {
    'inventory.json': '0abd81ffa93b6b480fad2fa83397782ca521d7aee07dbab316706ce9fe6a6e8a',
}
PLATFORM_REVIEW = {
    'inventory.json': 'ca336cc45348d70b6dec8298716b4ef0850add0ae40159e69b7076b48a4a0e7e',
}
CREDITS_REVIEW = {
    'inventory.json': 'c9b435031ff35cb063debb1248df7cce1eaa59f83cbc3d709a4ae755f25b8548',
}
REUSE_REVIEW = {
    'inventory.json': '99258b9295352327f4343c1c3f54a011238d2f4e7d8655c8049220fb5b55dd81',
}
ZBUS_REVIEW = {
    'inventory.json': 'c6221a5bde3bd8dd3794a5fa9ab57f8ff1e6b3651339efb49c5276490feec04f',
}
SOURCE_COMMENTS_REVIEW = {
    'inventory.json': 'cc1381eab8b9b057288d42aed4b1a1abbd4d4ec01b45043359b0939a9f472a7c',
}
REVIEW_OVERRIDES = {
    '07e3a7efc245916cccf2236985b6cb91d56fd93c': SOURCE_COMMENTS_REVIEW,
    '56a250079d0ebbe4f2751c9714648ad801ea706e': SOURCE_COMMENTS_REVIEW,
    '6db1b8ece884a478711654c55f791936b1730699': SOURCE_COMMENTS_REVIEW,
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': SOURCE_COMMENTS_REVIEW,
    'd0e8d92e854256ad7416fcade700aa41049c9293': SOURCE_COMMENTS_REVIEW,
    'bc7b7918849bf5d16f182fd3b583315599b774b5': SOURCE_COMMENTS_REVIEW,
    '9bd98eb0b94a4d401a4d246d66b240247d0b6395': SOURCE_COMMENTS_REVIEW,
    'ebfbe9f5d7c3e378711365d47216f0a448ed8cdc': SOURCE_COMMENTS_REVIEW,
    '83b43f00850439d494ff33454609e686cacbaa27': SOURCE_COMMENTS_REVIEW,
    'f6ca516cc64acf0c6591f03946548c9c3cc12851': SOURCE_COMMENTS_REVIEW,
    '58d546665ad7dd1b74c445563b025ea3dc1974db': SOURCE_COMMENTS_REVIEW,
    '2d37d9187c717f32d2100b5fd269165bedfc8515': SOURCE_COMMENTS_REVIEW,
    '37a79e7706d19b9ec4c5e167e1f9dca2fa01c917': ZBUS_REVIEW,
    'bb98cf11ca2b64e9f710f77fe8d7f1dbee013170': ZBUS_REVIEW,
    '00ef48f4fca976135323ff8f360a69aab3244cb1': ZBUS_REVIEW,
    '567c847299727fc1e7bd24791f043bf2f77c0102': ZBUS_REVIEW,
    '7fb475ba29d8080d4d36cf66206a2e1b81611cf0': ZBUS_REVIEW,
    '11ed12c49f9b434a25fca8cc064bcd7b6e5c44b5': ZBUS_REVIEW,
    'f20c4f99ec6b2361dfea179085f974b7c0ea2eac': ZBUS_REVIEW,
    'edbe202430b4232cd4c49c5e3728d214f0820b07': ZBUS_REVIEW,
    '01d419856ec34dfb4d6ad291c8882dbc5d7aa67f': REUSE_REVIEW,
    '0c18cca72fdcdac1ca9908f3b77394f2d7177c62': REUSE_REVIEW,
    '0b717dbc23217861094403bd0d29c20d08ca4e2e': REUSE_REVIEW,
    'd1ef8a39f8e51c0bc53666b2eacb09e37447d722': REUSE_REVIEW,
    '635d0c64ed1022f2ad0df6ce4316b3325ba34e7e': REUSE_REVIEW,
    '49860d2b5153e6279359a7bc939666a216916aef': REUSE_REVIEW,
    'a83ecf87cebfabf171644a777eec9df0002b400d': REUSE_REVIEW,
    '49418a6fdc5cf8088b27f03eabd72e73af66c2fe': REUSE_REVIEW,
    '9153d990cc4868b043839c9288f9c14f4ef56579': REUSE_REVIEW,
    'b38fec328663985b84575b55d61cb08c5c904332': REUSE_REVIEW,
    '1782c07f84f89d880aa7639234373b7d5db6f225': CREDITS_REVIEW,
    '600e58ab6a2d083fbb72faaf840f9a3d32cbd976': CREDITS_REVIEW,
    '78c476695b51adba2a429bcdaad1e8462fb63ecc': CREDITS_REVIEW,
    'e9d077f76a81cac14e33350b6c82d2c8d582cb66': PLATFORM_REVIEW,
    'e1b3b728279c123a30ac6ce01f2177bb688e5f4d': UPSTREAM_REVIEW,
    '982ec3a9725a353a7140da1e1c8948528c978d6e': FIAT_REVIEW,
    'fea47882d9e42d8743e26b331e1b099eb1ec18bf': FIAT_REVIEW,
    '6d89e7d45497f7c485250cc57811d31cc8cd56e1': FIAT_REVIEW,
    '659dcc94dbef2d72ad33e375680aad1db17186ba': FIAT_REVIEW,
    '473eca1e0359b33561aef7531243c9dc78895991': FIAT_REVIEW,
}
SOURCE_KITS = {
    REVISION: ('6dc7046/offline', SOURCES_SHA),
    CURRENT: ('589014b/offline/windows-current', '11213caebcc34c8c84e7f8b73965694fd8a4504064b7b81d4906529ec2997fd8'),
    UPDATE: ('170eb55/offline/windows-current', '54a47a7feecd2f4531ccd33ad1cd7b1d0aabbc2e924b190e8bf203b1fdfc45ff'),
}
HISTORICAL_DRIVER = '2d465443003fbe0577222dbb9c297677db6c2874'
CHECKOUT_DRIVER = '6d431f5ac1320869c0d67300290cf3d89758b476'
NATIVE_RECORD = 'c7a34fc74a79d9b0f2053c6d07951c8b7b4cc7f0c773fa04f47bf9d8ada2c530'
RUST_RECORD = '25877a171aa87857999e71788a9683a8e9e51381b5d6401fa82c681726009494'
MINGIT = 'e9a9cad9be796c049d2bf709aadb728d85615011675b8e0c67548bda66f30d28'
PYTHON = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
SDK = '10.0.26100.0'
MSVC = '14.52.37025'
VC_PREFIX = 'Contents/VC/Tools/MSVC/' + MSVC + '/'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def checked(path, expected):
    if sha(path) != expected:
        raise ValueError(f'Original input differs: {path}')
    return path


def add(output, key, stream):
    name = PurePosixPath(key)
    if name.is_absolute() or '..' in name.parts or ':' in key or '\\' in key:
        raise ValueError(f'Unexpected tool location: {key}')
    target = output / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open('xb') as dest:
        shutil.copyfileobj(stream, dest)


def rust_tools(stage, record):
    for name, row in record['componentComparison'].items():
        archive = checked(CACHE.parents[1] / row['originalArchive'], row['archiveSha256'])
        component = 'rust-std-' + TARGET if name == 'rust-std' else name
        prefix = f'{name}-1.100.0-{TARGET}/{component}/'
        with tarfile.open(archive, 'r|xz') as packed:
            for entry in packed:
                if entry.isdir() or not entry.name.startswith(prefix):
                    continue
                rel = entry.name.removeprefix(prefix)
                if rel.split('/')[0] not in ('bin', 'lib'):
                    continue
                if not entry.isfile():
                    raise ValueError(f'Unexpected Rust component member: {entry.name}')
                with packed.extractfile(entry) as stream:
                    add(stage, 'rust/' + rel, stream)
    for name, row in record['originalExecutableFiles'].items():
        checked(stage / 'rust' / name, row['sha256'])


def zip_tree(archive, prefix, destination, stage):
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            if entry.is_dir() or not entry.filename.startswith(prefix):
                continue
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f'Unexpected symbolic link: {entry.filename}')
            with source.open(entry) as stream:
                add(stage, destination + '/' + entry.filename.removeprefix(prefix), stream)


def native_tools(stage, root, record):
    for row in record['archives']:
        original = checked(root / row['archive'], row['sha256'])
        if original.stat().st_size != row['actualBytes']:
            raise ValueError(f'Unexpected archive length: {original}')
        if original.suffix == '.vsix':
            zip_tree(original, VC_PREFIX, 'vc', stage)

    layout = checked(root / 'sdk-x64-file-layout.json', record['sdkFileLayout']['sha256'])
    cabinets = {Path(p['archive']).name: root / p['archive'] for p in record['archives'] if p['archive'].endswith('.cab')}
    selected = defaultdict(list)
    rows = json.loads(layout.read_bytes())
    # rcdll.dll imports ServicingCommon.dll. Two SDK tools MSIs supply different
    # bytes at that filename. Use the cabinet that contains rcdll.dll itself.
    resource = next(r for r in rows if r['path'].lower() == f'bin/{SDK}/x64/rcdll.dll')
    bin_names = {'rc.exe', 'rcdll.dll', 'mc.exe', 'servicingcommon.dll'}
    for row in rows:
        path = row['path']
        if path.lower() == f'bin/{SDK}/x64/servicingcommon.dll':
            other = row['sameDestinationInAnotherPackage']
            if (other['msi'], other['cabinet']) != (resource['sourceMsi'], resource['source']):
                raise ValueError('The resource compiler and its SDK dependency belong to different packages')
            row = {**row, 'source':other['cabinet'], 'bytes':other['otherBytes'],
                   'sha256':other['otherArchiveEntrySha256']}
        if path.startswith(('Include/', 'Lib/')) or path.lower() in {f'bin/{SDK}/x64/{n}' for n in bin_names}:
            selected[row['source']].append(row)
    for name, records in selected.items():
        with tempfile.TemporaryDirectory(dir=stage.parent) as temp:
            subprocess.run(['7z', 'x', '-y', '-tCab', '-o' + temp, str(cabinets[name]),
                            *[r['id'] for r in records]], check=True, stdout=subprocess.DEVNULL)
            for row in records:
                item = Path(temp) / row['id']
                if not item.is_file() or item.stat().st_size != row['bytes']:
                    raise ValueError(f"Unmatched SDK cabinet member: {row['path']}")
                if 'sha256' in row:
                    checked(item, row['sha256'])
                with item.open('rb') as stream:
                    add(stage, 'sdk/' + row['path'], stream)

    for row in record['individualFiles']:
        path = row['path']
        if path.startswith(VC_PREFIX):
            checked(stage / 'vc' / path.removeprefix(VC_PREFIX), row['sha256'])
        else:
            sdk_path = stage / 'sdk' / path.removeprefix('SourceDir/Windows Kits/10/')
            if sdk_path.exists() or sdk_path.name.lower() in record['nativeReferenceSha256']:
                checked(sdk_path, row['sha256'])


def archived_driver(commit, name):
    relative = (HERE / name).relative_to(HERE.parents[4]).as_posix()
    return subprocess.check_output(['git', '--no-replace-objects', 'cat-file', 'blob', commit + ':' + relative],
                                   cwd=HERE)


def write_drivers(media, drivers):
    for name, data in drivers.items():
        with (media/name).open('xb') as stream:
            stream.write(data)
        checked(media/name, hashlib.sha256(data).hexdigest())


def stage_drivers(media, revision):
    if revision not in SOURCE_KITS and revision not in CANDIDATES:
        raise ValueError('Unknown Windows compiler DVD revision')
    if revision in CANDIDATES:
        drivers = {}
        frozen = FROZEN_CANDIDATES.get(revision)
        for name in FROZEN_DRIVER_HASHES:
            if frozen:
                commit, hashes = frozen
                data = archived_driver(commit, name)
                if hashlib.sha256(data).hexdigest() != hashes[name]:
                    raise ValueError('Archived DVD driver differs: '+name)
            else:
                path = HERE / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError('Expected a regular DVD driver: '+name)
                data = path.read_bytes()
            drivers[name] = data
        write_drivers(media, drivers)
        if revision not in runpy.run_path(str(media/'guest_checkout.py'))['CANDIDATES']:
            raise ValueError('Checkout driver does not admit this candidate')
        return drivers
    if revision == UPDATE:
        for name in FROZEN_DRIVER_HASHES:
            (media / name).write_bytes(archived_driver(UPDATE_DRIVER, name))
        return
    # Keep both previously measured comparison DVDs byte reproducible.
    commit = HISTORICAL_DRIVER if revision == REVISION else 'ff558f75c418290821096abe8f9f74555edf3244'
    names = ('cold_build.ps1', 'cold_build.py') if revision == REVISION else ('cold_build.ps1', 'cold_build.py', 'coff_inputs.py')
    for name in names:
        (media / name).write_bytes(archived_driver(commit, name))


def checkout_media(original, output):
    """Build a separate diagnostic DVD stage from the already authenticated 589014bd input set."""
    recorded = checked(original/'inputs.json', '2eb2614db64c460e6d74c945c7598ba4abf28f930646a8f40757e75c4fee2981')
    binding = json.loads(recorded.read_bytes())
    if binding['revision'] != CURRENT or not output.parent.is_dir():
        raise ValueError('Expected the original 589014bd stage and an existing destination parent')
    output.mkdir()
    for name, digest in binding['files'].items():
        checked(original/name, digest)
        if name != 'cold_build.py':
            shutil.copyfile(original/name, output/name)
            checked(output/name, digest)
    for name in ('cold_build.py', 'guest_checkout.py'):
        (output/name).write_bytes(archived_driver(CHECKOUT_DRIVER, name))
        binding['files'][name] = sha(output/name)
    binding['hostedCheckout'] = str(runpy.run_path(str(output/'guest_checkout.py'))['HOSTED'])
    (output/'inputs.json').write_text(json.dumps(binding,indent=2)+'\n', encoding='utf-8', newline='\n')


def review_inputs(revision):
    return REVIEW | REVIEW_OVERRIDES.get(revision, {})


def candidate_review(directory, revision):
    """Pin the exact DVD bytes and the canonical inventory and target projection from Git."""
    review = json.loads(subprocess.check_output(
        ['git', 'show', revision+':tools/rust-qa/combined-profile/review.json'], cwd=HERE))
    for name, digest in review_inputs(revision).items():
        value = json.loads(checked(directory/name, digest).read_bytes())
        expected = review['inventorySha256']
        if name != 'inventory.json':
            value = value['features']
            expected = review['targets'][TARGET]['normalBuildFeatureSetsSha256']
        canonical = json.dumps(value, sort_keys=True, separators=(',', ':')).encode()
        if hashlib.sha256(canonical).hexdigest() != expected:
            raise ValueError('The selected Git review differs from '+name)
    return directory/'inventory.json'


def candidate_media(original, review, output, revision):
    """Use only the verified toolchain and Python from the earlier compiler disc."""
    binding = json.loads(checked(original/'inputs.json', UPDATE_INPUTS).read_bytes())
    candidate = dict(revision=revision, **CANDIDATES[revision])
    isolated = CACHE/'prototype'/revision[:7]/'offline/windows-current/isolated'
    source = checked(isolated/'windows-x64-sources.tar', candidate['sources'])
    kit = isolated/'kit'
    # Validate the receipt with the exact driver that will be written to
    # the disc, even when the working tree has advanced to a later build.
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        drivers = stage_drivers(stage, revision)
        receipt = runpy.run_path(str(stage/'cold_build.py'))['qualified_package'](kit, candidate)
    with tarfile.open(source, 'r:') as archive:
        manifest_bytes = archive.extractfile('kit.json').read()
    if (kit/'kit.json').read_bytes() != manifest_bytes:
        raise ValueError('Restored manifest differs from the original Windows source kit')
    manifest = json.loads(manifest_bytes)
    if (manifest['revision'] != revision or manifest['target'] != TARGET or
            manifest['compilerArchives']['package'] != candidate['portable']):
        raise ValueError('Source kit and Windows portable package differ')
    for role in ('worker', 'desktop'):
        digest = manifest['compilerArchives'][role]
        checked(isolated/(role+'.zip'), digest)
        if receipt['compilerInputs'][role]['digest'] != 'sha256:'+digest:
            raise ValueError('Compiler archive and package receipt differ')
    candidate_review(review, revision)
    output.mkdir(mode=0o700, parents=True)
    for name in ('tools.zip', 'python.zip'):
        expected = binding['files'][name]
        shutil.copyfile(checked(original/name, expected), output/name)
        checked(output/name, expected)
    for name, digest in review_inputs(revision).items():
        shutil.copyfile(review/name, output/name)
        checked(output/name, digest)
    shutil.copyfile(source, output/'sources.tar')
    checked(output/'sources.tar', candidate['sources'])
    write_drivers(output, drivers)
    files = {path.name:sha(path) for path in sorted(output.iterdir())}
    binding.update(revision=revision, files=files, candidate=candidate, toolStageSha256=UPDATE_INPUTS)
    (output/'inputs.json').write_text(json.dumps(binding,indent=2)+'\n', encoding='utf-8', newline='\n')
    print(output/'inputs.json', sha(output/'inputs.json'))


def package_from_build(revision, project, programs, kit, work, env):
    """Repack returned PEs using the same packaging driver as the selected DVD."""
    reference = kit / 'reference/portable-package.json'
    if json.loads(reference.read_bytes())['revision'] != revision:
        raise ValueError('Portable package reference belongs to another revision')
    if revision == REVISION:
        # The former driver predates the explicit reference check in cold_build.py.
        checked(reference, 'd0bc1c972efab8fd395c7c4810564ec3f1748e53cf08d632427a6890773a907a')
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        stage_drivers(directory, revision)
        driver = runpy.run_path(str(directory/'cold_build.py'))
        if revision in CANDIDATES:
            inventory = candidate_review(kit.parent.parent/'candidate-media/files', revision)
            return driver['package'](project, programs, kit, work, env,
                                     candidate=dict(revision=revision, **CANDIDATES[revision]), inventory=inventory)
        return driver['package'](project, programs, kit, work, env)


def create(output, python_zip, mingit_zip, revision=REVISION):
    original = CACHE / 'prototype/cb1668f/offline'
    native = original / 'windows-native-inputs'
    native_record = json.loads(checked(native / 'verified.json', NATIVE_RECORD).read_bytes())
    rust_record = json.loads(checked(original / 'rust-windows-distribution.json', RUST_RECORD).read_bytes())
    location, source_sha = SOURCE_KITS[revision]
    sources = checked(CACHE / 'prototype' / location / 'windows-x64-sources.tar', source_sha)
    checked(mingit_zip, MINGIT)
    checked(python_zip, PYTHON)
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        temp = Path(tmp)
        media, stage = temp / 'media', temp / 'tree'
        media.mkdir(mode=0o700)
        rust_tools(stage, rust_record)
        native_tools(stage, native, native_record)
        zip_tree(mingit_zip, '', 'git', stage)
        files = sorted(p for p in stage.rglob('*') if p.is_file())
        names = [p.relative_to(stage).as_posix().casefold() for p in files]
        if len(set(names)) != len(names):
            raise ValueError('Case collision on NTFS')
        with zipfile.ZipFile(media / 'tools.zip', 'x') as out:
            for path in files:
                name = path.relative_to(stage).as_posix()
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                with path.open('rb') as source, out.open(info, 'w') as stream:
                    shutil.copyfileobj(source, stream)
        # Re-read every transferred file from the actual completed archive.
        with zipfile.ZipFile(media / 'tools.zip') as archive:
            for path in files:
                with archive.open(path.relative_to(stage).as_posix()) as stream:
                    if hashlib.file_digest(stream, 'sha256').hexdigest() != sha(path):
                        raise ValueError(f'Changed while packing: {path}')
        for src, name in [(sources, 'sources.tar'), (python_zip, 'python.zip')]:
            shutil.copyfile(src, media / name)
        stage_drivers(media, revision)
        hashes = {p.name: sha(p) for p in sorted(media.iterdir())}
        if (hashes['sources.tar'], hashes['python.zip']) != (source_sha, PYTHON):
            raise ValueError('Changed original while staging the DVD')
        summary = dict(revision=revision, files=hashes, toolFiles=len(files), toolBytes=sum(p.stat().st_size for p in files),
                       nativePackages=len(native_record['archives']), sdkVersion=SDK, vcVersion=MSVC,
                       nativeInputsReceipt=NATIVE_RECORD, rustInputsReceipt=RUST_RECORD, minGitZip=MINGIT,
                       rustArchives={n:r['archiveSha256'] for n,r in rust_record['componentComparison'].items()},
                       nativeBuilt=False)
        if revision == UPDATE:
            summary['hostedCheckout'] = str(runpy.run_path(str(media/'guest_checkout.py'))['HOSTED'])
        (media / 'inputs.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8', newline='\n')
        media.rename(output)
    print(output / 'inputs.json', sha(output / 'inputs.json'))


def write_iso(media, output):
    """Create the private IFWCOLD DVD with fixed volume, directory and file metadata."""
    if output.exists():
        raise FileExistsError(output)
    env = {**os.environ, 'LC_ALL':'C', 'TZ':'UTC', 'SOURCE_DATE_EPOCH':'946684800'}
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        image = Path(tmp)/'compiler.iso'
        subprocess.run(['xorriso', '-as', 'mkisofs', '-quiet', '-iso-level', '3', '-J', '-r',
                        '-uid','0','-gid','0','-dir-mode','0555','-file-mode','0444',
                        '--modification-date=2000010100000000', '--set_all_file_dates', '2000010100000000',
                        '-V','IFWCOLD','-o',image,media], check=True, env=env)
        restored = Path(tmp)/'dvd'
        subprocess.run(['xorriso','-osirrox','on','-indev',f'stdio:{image.resolve()}','-extract','/',restored],
                       check=True, stdout=subprocess.DEVNULL, env=env)
        if ({p.name:sha(p) for p in restored.iterdir()} != {p.name:sha(p) for p in media.iterdir()}):
            raise ValueError('The completed Windows DVD differs from its stage')
        image.chmod(0o600)
        os.link(image, output)
    return sha(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--python', type=Path)
    parser.add_argument('--mingit', type=Path)
    parser.add_argument('--checkout-from', type=Path, help='build the separate hosted-path diagnostic from the pinned 589014bd stage')
    parser.add_argument('--revision', choices=(*SOURCE_KITS, *CANDIDATES), default=REVISION)
    parser.add_argument('--tools-from', type=Path, help='reuse the pinned tool and Python ZIPs from the 170eb55a stage')
    parser.add_argument('--review', type=Path, help='directory containing the reviewed source inventory and x64 graph')
    parser.add_argument('--iso', type=Path, help='also write and read back a deterministic build DVD')
    args = parser.parse_args()
    if args.revision in CANDIDATES or args.tools_from or args.review:
        if (args.revision not in CANDIDATES or not args.tools_from or not args.review
                or args.python or args.mingit or args.checkout_from):
            parser.error('Use a candidate revision with --tools-from and --review')
        candidate_media(args.tools_from.resolve(), args.review.resolve(), args.output.resolve(), args.revision)
    elif args.checkout_from:
        if args.revision != CURRENT or args.python or args.mingit:
            parser.error('--checkout-from takes the 589014bd revision and its existing authenticated stage')
        checkout_media(args.checkout_from.resolve(), args.output.resolve())
    else:
        if not (args.python and args.mingit):
            parser.error('--python and --mingit are required to prepare the original compiler media')
        create(args.output.resolve(), args.python.resolve(), args.mingit.resolve(), args.revision)
    if args.iso:
        print(args.iso, write_iso(args.output.resolve(), args.iso.resolve()))
