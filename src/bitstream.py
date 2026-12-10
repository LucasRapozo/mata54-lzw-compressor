"""Empacotamento e desempacotamento bitwise MSB-first de codigos de 12 bits."""

from . import (
    BIT_WIDTH,
    HEADER_SIZE,
    MAGIC,
    MAX_CODE,
    STRATEGY_FREEZE,
    LZWFormatError,
)

HEADER_BYTES = MAGIC + bytes([BIT_WIDTH, STRATEGY_FREEZE])


def pack_codes(codes: list[int]) -> bytes:
    """Empacota uma sequencia de codigos de 12 bits em formato binario LZW1 (MSB-first).

    Cada par de codigos (c1, c2) ocupa exatamente 3 bytes:
        b0 = (c1 >> 4) & 0xFF
        b1 = ((c1 & 0x0F) << 4) | ((c2 >> 8) & 0x0F)
        b2 = c2 & 0xFF
    Caso exista numero impar de codigos, o ultimo ocupa 2 bytes com 4 bits LSB zerados.
    """
    if not codes:
        return HEADER_BYTES

    if min(codes) < 0 or max(codes) > MAX_CODE:
        raise ValueError(f"Codigo fora do intervalo de 12 bits (0..{MAX_CODE}).")

    n = len(codes)
    even_n = n & ~1
    pairs = even_n >> 1
    has_odd = n & 1

    out = bytearray(HEADER_SIZE + pairs * 3 + (2 if has_odd else 0))
    out[0:HEADER_SIZE] = HEADER_BYTES

    if pairs:
        c1s = codes[0:even_n:2]
        c2s = codes[1:even_n:2]
        end_even = HEADER_SIZE + pairs * 3
        out[HEADER_SIZE:end_even:3] = bytes((c1 >> 4) & 0xFF for c1 in c1s)
        out[HEADER_SIZE + 1:end_even:3] = bytes(
            ((c1 & 0x0F) << 4) | ((c2 >> 8) & 0x0F) for c1, c2 in zip(c1s, c2s)
        )
        out[HEADER_SIZE + 2:end_even:3] = bytes(c2 & 0xFF for c2 in c2s)

    if has_odd:
        c1 = codes[-1]
        out[-2] = (c1 >> 4) & 0xFF
        out[-1] = (c1 & 0x0F) << 4

    return bytes(out)


def unpack_codes(data: bytes | bytearray | memoryview) -> list[int]:
    """Valida o cabecalho de 6 bytes e desempacota codigos MSB-first de 12 bits."""
    mv = memoryview(data)
    if len(mv) < HEADER_SIZE:
        raise LZWFormatError(
            "Arquivo comprimido invalido ou truncado: cabecalho menor que 6 bytes."
        )

    if mv[0:4].tobytes() != MAGIC:
        raise LZWFormatError("Cabecalho invalido: magic number esperado 'LZW1'.")

    bit_width = mv[4]
    if bit_width != BIT_WIDTH:
        raise LZWFormatError(
            f"Largura de codigo invalida ou nao suportada: {bit_width} bits (esperado {BIT_WIDTH})."
        )

    strategy = mv[5]
    if strategy != STRATEGY_FREEZE:
        raise LZWFormatError(
            f"Estrategia de dicionario invalida ou nao suportada: {strategy} "
            f"(esperado {STRATEGY_FREEZE} = congelamento)."
        )

    payload = mv[HEADER_SIZE:]
    plen = len(payload)
    if plen == 0:
        return []

    rem = plen % 3
    if rem == 1:
        raise LZWFormatError(
            "Arquivo comprimido truncado ou corrompido: tamanho do corpo de dados invalido (resto 1 mod 3)."
        )

    end3 = plen - rem
    pairs = end3 // 3
    codes = [0] * (pairs * 2 + (1 if rem == 2 else 0))

    if pairs:
        b0s = payload[0:end3:3]
        b1s = payload[1:end3:3]
        b2s = payload[2:end3:3]
        codes[0:pairs * 2:2] = [(b0 << 4) | (b1 >> 4) for b0, b1 in zip(b0s, b1s)]
        codes[1:pairs * 2:2] = [((b1 & 0x0F) << 8) | b2 for b1, b2 in zip(b1s, b2s)]

    if rem == 2:
        codes[-1] = (payload[end3] << 4) | (payload[end3 + 1] >> 4)

    return codes
