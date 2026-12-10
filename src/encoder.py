"""Codificador LZW de 12 bits com tabela hash indexada por (w << 8) | s e congelamento."""

from . import INITIAL_DICT_SIZE, MAX_DICT_SIZE


def _fmt_bytes(seq: bytes, limit: int = 32) -> str:
    """Formata uma sequencia de bytes de forma compacta para o rastro de depuracao."""
    if len(seq) <= limit:
        return repr(seq)
    return f"{seq[:limit]!r}...({len(seq)}B)"


def encode(data: bytes, debug: bool = False) -> list[int]:
    """Comprime uma sequencia de bytes em codigos LZW de 12 bits (estrategia Freeze)."""
    if debug:
        return _encode_debug(data)
    return _encode_fast(data)


def _encode_fast(data: bytes) -> list[int]:
    """Caminho rapido sem depuracao: dicionario indexado por inteiro (w << 8) | s."""
    if not data:
        return []

    table: dict[int, int] = {}
    table_get = table.get
    codes: list[int] = []
    append = codes.append
    max_dict = MAX_DICT_SIZE

    it = iter(data)
    w = next(it)
    k = INITIAL_DICT_SIZE

    for s in it:
        key = (w << 8) | s
        nxt = table_get(key)
        if nxt is not None:
            w = nxt
        else:
            append(w)
            if k < max_dict:
                table[key] = k
                k += 1
            w = s

    append(w)
    return codes


def _encode_debug(data: bytes) -> list[int]:
    """Caminho com depuracao passo a passo em stdout."""
    if not data:
        print("[COM] Arquivo vazio (0 bytes): nenhum codigo emitido.")
        return []

    table: dict[int, int] = {}
    seq_of: list[bytes] = [bytes([i]) for i in range(INITIAL_DICT_SIZE)]
    codes: list[int] = []

    it = iter(data)
    w = next(it)
    k = INITIAL_DICT_SIZE
    step = 0

    for s in it:
        key = (w << 8) | s
        nxt = table.get(key)
        if nxt is not None:
            w = nxt
        else:
            step += 1
            codes.append(w)
            prefix_bytes = seq_of[w]
            candidate = prefix_bytes + bytes([s])

            if k < MAX_DICT_SIZE:
                table[key] = k
                seq_of.append(candidate)
                print(
                    f"[COM] Passo {step}: avaliado={_fmt_bytes(candidate)} "
                    f"(prefixo={_fmt_bytes(prefix_bytes)}) | codigo emitido={w} | "
                    f"novo dict[{k}] = ({w}, {s}) -> {_fmt_bytes(candidate)}"
                )
                k += 1
                if k == MAX_DICT_SIZE:
                    print(
                        "[COM] AVISO: Dicionario cheio (4096 entradas) - "
                        "congelamento (Freeze) ativado."
                    )
            else:
                print(
                    f"[COM] Passo {step}: avaliado={_fmt_bytes(candidate)} "
                    f"(prefixo={_fmt_bytes(prefix_bytes)}) | codigo emitido={w} | "
                    "dicionario congelado (4096)"
                )

            w = s

    step += 1
    codes.append(w)
    print(
        f"[COM] Passo {step}: avaliado={_fmt_bytes(seq_of[w])} (EOF) | "
        f"codigo emitido={w} | fim da entrada"
    )
    return codes
