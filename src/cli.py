"""Interface de linha de comando (CLI) para o compressor/descompressor lzw_tool."""

import sys

from . import LZWError
from .bitstream import pack_codes, unpack_codes
from .decoder import decode
from .encoder import encode

USAGE_MSG = "Uso: ./lzw_tool [--debug] <--com|--desc> <arquivo_entrada> <arquivo_saida>"


def _parse_args(args: list[str]) -> tuple[bool, str, str, str]:
    """Valida estritamente a sintaxe [--debug] <--com|--desc> <entrada> <saida>."""
    if len(args) == 3 and args[0] in ("--com", "--desc"):
        return False, args[0], args[1], args[2]

    if len(args) == 4 and args[0] == "--debug" and args[1] in ("--com", "--desc"):
        return True, args[1], args[2], args[3]

    raise ValueError(f"Parametros invalidos.\n{USAGE_MSG}")


def main(argv: list[str] | None = None) -> int:
    """Executa a CLI do lzw_tool e retorna codigo de saida (0 = sucesso, 1 = erro)."""
    args = list(sys.argv[1:]) if argv is None else list(argv)

    try:
        debug, mode, in_path, out_path = _parse_args(args)
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    try:
        with open(in_path, "rb") as f_in:
            raw_data = f_in.read()
    except FileNotFoundError:
        print(f"Erro: arquivo de entrada nao encontrado: '{in_path}'.", file=sys.stderr)
        return 1
    except IsADirectoryError:
        print(f"Erro: o caminho de entrada e um diretorio: '{in_path}'.", file=sys.stderr)
        return 1
    except PermissionError:
        print(f"Erro: permissao negada ao ler o arquivo: '{in_path}'.", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Erro de E/S ao ler '{in_path}': {exc}", file=sys.stderr)
        return 1

    try:
        if mode == "--com":
            out_bytes = pack_codes(encode(raw_data, debug=debug))
        else:
            out_bytes = decode(unpack_codes(raw_data), debug=debug)
    except (LZWError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    try:
        with open(out_path, "wb") as f_out:
            f_out.write(out_bytes)
    except IsADirectoryError:
        print(f"Erro: o caminho de saida e um diretorio: '{out_path}'.", file=sys.stderr)
        return 1
    except PermissionError:
        print(f"Erro: permissao negada ao gravar o arquivo: '{out_path}'.", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Erro de E/S ao gravar '{out_path}': {exc}", file=sys.stderr)
        return 1

    return 0
