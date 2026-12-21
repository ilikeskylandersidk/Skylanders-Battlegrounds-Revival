"""Make a new, blank Skylanders figure image (1 KB, MIFARE Classic 1K layout), like a toy fresh
from the box. Written from the published description of the format and checked against real dumps:

  block 0    UID (4 random bytes), BCC (XOR of the UID), then the chip's SAK/ATQA and maker bytes
  block 1    toy ID (u16), 0, trading card ID (8 bytes), variant (u16), CRC16 of bytes 0x00-0x1D
             (CRC-16/CCITT-FALSE: poly 0x1021, start 0xFFFF), little-endian
  trailers   key A (sector 0: fixed; others: CRC48 of UID + sector number), access bits, key B = 0
  the rest   zero: the game sees a figure that has never been played and sets it up itself
"""
import os
import secrets
import struct

SECTOR0_KEY = bytes.fromhex('4b0b20107ccb')
ACCESS_SECTOR0 = bytes.fromhex('ff078069')
ACCESS_OTHERS = bytes.fromhex('7f0f0869')
CHIP = bytes.fromhex('81010fc433000000000012')      # SAK, ATQA and maker bytes as on most figures
CRC48_POLY = 0x42F0E1EBA9EA3693
CRC48_INIT = 2 * 2 * 3 * 1103 * 12868356821
MASK48 = (1 << 48) - 1


def crc16(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def crc48(data):
    crc = CRC48_INIT
    for b in data:
        crc ^= b << 40
        for _ in range(8):
            crc = ((crc << 1) ^ CRC48_POLY) if crc & (1 << 47) else crc << 1
            crc &= MASK48
    return crc


def sector_key(uid, sector):
    return SECTOR0_KEY if sector == 0 else crc48(uid + bytes([sector])).to_bytes(6, 'little')


def make(toy, variant, uid=None, card_id=None):
    uid = uid or secrets.token_bytes(4)
    card_id = card_id or secrets.token_bytes(8)
    d = bytearray(1024)
    d[0:4] = uid
    d[4] = uid[0] ^ uid[1] ^ uid[2] ^ uid[3]
    d[5:16] = CHIP
    struct.pack_into('<HH8sH', d, 0x10, toy, 0, card_id, variant)
    struct.pack_into('<H', d, 0x1E, crc16(d[:0x1E]))
    for s in range(16):
        t = s * 64 + 48
        d[t:t + 6] = sector_key(uid, s)
        d[t + 6:t + 10] = ACCESS_SECTOR0 if s == 0 else ACCESS_OTHERS
    return bytes(d)


def check(data):
    """True if block 1's checksum and all sector keys are right (a figure the game can read)."""
    if len(data) < 1024:
        return False
    uid = data[:4]
    return (struct.unpack_from('<H', data, 0x1E)[0] == crc16(data[:0x1E]) and
            all(data[s * 64 + 48:s * 64 + 54] == sector_key(uid, s) for s in range(16)))


def create(path, toy, variant):
    """Write a new figure to path (never over an existing file) and return the path."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(path):
        path = '%s (%d)%s' % (base, n, ext)
        n += 1
    with open(path, 'xb') as f:
        f.write(make(toy, variant))
    return path
