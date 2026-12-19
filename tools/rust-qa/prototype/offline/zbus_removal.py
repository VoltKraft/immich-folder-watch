"""Reviewed boundary between the historical and test-only AT-SPI validators."""
import re

DESKTOP_LOCK = 'a64064e5eab61ad723b6e8c3cbca368b66778bf16bd898b1179a0e039030398f'
GUI_LOCK = 'd90aa5e24fd74d56f69a05bac0137f66741d3fabea4c19035e4fd1f971a1f7dc'
GUI_RECEIPT = '6180fb196854c578a398941baffb13c57983db14814a7fc34d4a87c7d0fab2ac'
VENDOR_TAR = '2c43dac15f18eb4c4746f9f7187720336efa0317f05d23911e2e38f8952be419'
PROJECTED_RECEIPT = 'c9b17556796236566b043b54b511ff0137e7101a63eaf64d2a8465cee1205372'
PROJECTED_TAR = 'b124419c0288501c5b668fd8b98767c2697bacfd70ec3cb3762aef1357cbc531'
ATSPI = 'atspi-common-0.13.0'
ATSPI_CRATE = '20c5617155740c98003016429ad13fe43ce7a77b007479350a9f8bf95a29f63d'
ATSPI_TREE = '85f12248805563357ddc009719749a8581cd629e4016ddd2d6fa7241da5df419'
ATSPI_MIT = 'a94bf521d21b7db984c8b141b6f9341bbedbe24e617c1a55d952f8ef613ef1cd'
REMOVED = {'zbus-lockstep', 'zbus-lockstep-macros', 'zbus_xml'}


def reduced(locks):
    desktop = locks['rust/desktop/Cargo.lock'] == DESKTOP_LOCK
    gui = locks['tools/rust-qa/gui/Cargo.lock'] == GUI_LOCK
    if desktop != gui:
        raise ValueError('Mixed desktop and GUI source reviews')
    return desktop


def check_path(path):
    if re.search(r'(?:^|/)(?:zbus-lockstep(?:-macros)?|zbus_xml)(?:-[0-9]|/|$)', path):
        raise ValueError('Retired validation source in input kit: ' + path)


def vendor_tar(locks, receipt, previous):
    if not reduced(locks):
        return previous
    if receipt == PROJECTED_RECEIPT:
        return PROJECTED_TAR
    if receipt != GUI_RECEIPT:
        raise ValueError('Expected the reviewed AT-SPI vendor receipt')
    return VENDOR_TAR
