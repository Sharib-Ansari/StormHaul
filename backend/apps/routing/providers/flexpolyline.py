"""
Pure-Python decoder for HERE Flexible Polyline strings.

Follows HERE's Flexible Polyline specification:
- URL-safe 64-character alphabet (A-Z, a-z, 0-9, -, _)
- 2-varint header (format version + precision / optional 3rd dimension)
- ZigZag-encoded variable-length integer deltas
"""

FORMAT_VERSION = 1

DECODING_TABLE = [
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, -1, 62, -1, -1,
    52, 53, 54, 55, 56, 57, 58, 59, 60, 61, -1, -1, -1, -1, -1, -1,
    -1,  0,  1,  2,  3,  4,  5,  6,  7,  8,  9, 10, 11, 12, 13, 14,
    15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, -1, -1, -1, -1, 63,
    -1, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40,
    41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, -1, -1, -1, -1, -1,
]


def _decode_char(char: str) -> int:
    code = ord(char)
    if code >= len(DECODING_TABLE) or DECODING_TABLE[code] == -1:
        raise ValueError(f"Invalid character '{char}' in flexible polyline.")
    return DECODING_TABLE[code]


def _decode_unsigned_varint(encoded: str, index: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while index < len(encoded):
        value = _decode_char(encoded[index])
        index += 1
        result |= (value & 0x1F) << shift
        if (value & 0x20) == 0:
            return result, index
        shift += 5
    raise ValueError("Truncated varint in flexible polyline.")


def _decode_signed_varint(encoded: str, index: int) -> tuple[int, int]:
    unsigned, next_index = _decode_unsigned_varint(encoded, index)
    if unsigned & 1:
        return ~(unsigned >> 1), next_index
    return (unsigned >> 1), next_index


def decode_flexpolyline(encoded: str) -> list[tuple[float, float]]:
    """
    Decode a HERE Flexible Polyline string into a list of (lat, lng) tuples.

    If a 3rd dimension (altitude/elevation) is encoded, it is decoded to keep
    delta alignment accurate and omitted from the returned (lat, lng) pairs.
    """
    if not encoded:
        return []

    version, index = _decode_unsigned_varint(encoded, 0)
    if version != FORMAT_VERSION:
        raise ValueError(f"Unsupported flexible polyline format version: {version}")

    header, index = _decode_unsigned_varint(encoded, index)
    precision = header & 0x0F
    third_dim = (header >> 4) & 0x07
    factor_degree = 10.0 ** precision

    last_lat = 0
    last_lng = 0
    last_z = 0
    coordinates: list[tuple[float, float]] = []

    while index < len(encoded):
        delta_lat, index = _decode_signed_varint(encoded, index)
        delta_lng, index = _decode_signed_varint(encoded, index)
        last_lat += delta_lat
        last_lng += delta_lng

        if third_dim != 0:
            delta_z, index = _decode_signed_varint(encoded, index)
            last_z += delta_z

        coordinates.append((last_lat / factor_degree, last_lng / factor_degree))

    return coordinates
