"""Farm Robot library: the bad-signature OTA variant.

P1's ota_lib serves the image as built and a bad-CRC begin line.
This adds the v0.7 discriminator: one byte flipped inside the
body's Ed25519 signature (body[0..63]) with the begin line
declaring the CORRECT CRC32 of the corrupted body, so the CRC
check passes and only the signature check can reject the image.
Mirrors ota_lib's wire format exactly (CHUNK = 64)."""
import binascii
import struct

CHUNK = 64


class farm_ota_lib:
    def __init__(self):
        self.body = b""
        self.version = 0
        self.crc = 0

    def load_ota_image_bad_sig(self, path):
        data = open(path, "rb").read()
        magic, version, length, crc, _build = struct.unpack(
            "<IIIIQ", data[:24])
        assert magic == 0x31465244, "bad image magic"
        body = bytearray(data[32:32 + length])
        assert len(body) == length
        body[10] ^= 0x01  # inside the 64-byte signature region
        self.body = bytes(body)
        self.version = version
        self.crc = binascii.crc32(self.body) & 0xFFFFFFFF

    def get_begin_line_bad_sig(self):
        return (f"OTA_BEGIN {len(self.body)} {self.crc:08x} "
                f"{self.version}")

    def get_line_count_sig(self):
        return (len(self.body) + CHUNK - 1) // CHUNK

    def get_data_line_sig(self, index):
        chunk = self.body[index * CHUNK:(index + 1) * CHUNK]
        return "D" + chunk.hex()

    def get_ack_after_line_sig(self, index):
        done = min((index + 1) * CHUNK, len(self.body))
        prev = index * CHUNK
        if done == len(self.body) or done // 1024 != prev // 1024:
            return f"OTA_ACK {done}"
        return ""
