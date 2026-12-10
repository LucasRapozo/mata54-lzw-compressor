"""Decodificador LZW de 12 bits com lista indexada por codigo e suporte a KwKwK."""

from . import INITIAL_DICT_SIZE, MAX_DICT_SIZE, LZWCorruptedDataError


def _fmt_bytes(seq: bytes, limit: int = 32) -> str:
    """Formata uma sequencia de bytes de forma compacta para o rastro de depuracao."""
    if len(seq) <= limit:
        return repr(seq)
    return f"{seq[:limit]!r}...({len(seq)}B)"


def decode(codes: list[int], debug: bool = False) -> bytes:
    """Descomprime uma sequencia de codigos LZW de 12 bits para bytes originais."""
    if debug:
        return _decode_debug(codes)
    return _decode_fast(codes)


def _decode_fast(codes: list[int]) -> bytes:
    """Caminho rapido sem depuracao usando list[bytes] de indexacao direta O(1)."""
    if not codes:
        return b""

    table: list[bytes] = [bytes([i]) for i in range(INITIAL_DICT_SIZE)]
    table_append = table.append
    it = iter(codes)

    first = next(it)
    if first < 0 or first >= INITIAL_DICT_SIZE:
        raise LZWCorruptedDataError(
            f"Primeiro codigo invalido no fluxo comprimido: {first} (esperado 0..255)."
        )

    p = table[first]
    chunks: list[bytes] = [p]
    chunks_append = chunks.append
    k = INITIAL_DICT_SIZE
    max_dict = MAX_DICT_SIZE

    for c in it:
        if 0 <= c < k:
            x = table[c]
        elif c == k:
            # Caso especial KwKwK: o codigo recem-emitido acabou de ser adicionado no codificador
            x = p + p[:1]
        else:
            raise LZWCorruptedDataError(
                f"Codigo fora do intervalo valido na descompressao: "
                f"codigo {c} recebido com limite atual k={k}."
            )

        chunks_append(x)
        if k < max_dict:
            table_append(p + x[:1])
            k += 1
        p = x

    return b"".join(chunks)


def _decode_debug(codes: list[int]) -> bytes:
    """Caminho com depuracao passo a passo em stdout."""
    if not codes:
        print("[DESC] Arquivo vazio (0 codigos): 0 bytes restaurados.")
        return b""

    table: list[bytes] = [bytes([i]) for i in range(INITIAL_DICT_SIZE)]
    it = iter(codes)

    first = next(it)
    if first < 0 or first >= INITIAL_DICT_SIZE:
        raise LZWCorruptedDataError(
            f"Primeiro codigo invalido no fluxo comprimido: {first} (esperado 0..255)."
        )

    p = table[first]
    prev_code = first
    chunks: list[bytes] = [p]
    k = INITIAL_DICT_SIZE
    step = 1

    print(
        f"[DESC] Passo {step}: codigo lido={first} | restaurado={_fmt_bytes(p)} | "
        "sem nova entrada (1o codigo)"
    )

    for c in it:
        step += 1
        is_kwkwk = c == k

        if 0 <= c < k:
            x = table[c]
        elif is_kwkwk:
            x = p + p[:1]
        else:
            raise LZWCorruptedDataError(
                f"Codigo fora do intervalo valido na descompressao: "
                f"codigo {c} recebido com limite atual k={k}."
            )

        chunks.append(x)
        kw_tag = " [CASO ESPECIAL KwKwK: codigo == k]" if is_kwkwk else ""

        if k < MAX_DICT_SIZE:
            first_byte = x[0]
            new_entry = p + x[:1]
            table.append(new_entry)
            print(
                f"[DESC] Passo {step}: codigo lido={c} | restaurado={_fmt_bytes(x)}{kw_tag} | "
                f"novo dict[{k}] = ({prev_code}, {first_byte}) -> {_fmt_bytes(new_entry)}"
            )
            k += 1
            if k == MAX_DICT_SIZE:
                print(
                    "[DESC] AVISO: Dicionario cheio (4096 entradas) - "
                    "congelamento (Freeze) ativado."
                )
        else:
            print(
                f"[DESC] Passo {step}: codigo lido={c} | restaurado={_fmt_bytes(x)}{kw_tag} | "
                "dicionario congelado (4096)"
            )

        p = x
        prev_code = c

    return b"".join(chunks)
