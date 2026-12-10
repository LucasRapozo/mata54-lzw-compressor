"""Constantes de protocolo e excecoes do compressor/descompressor LZW."""

MAGIC = b"LZW1"
HEADER_SIZE = 6
BIT_WIDTH = 12
INITIAL_DICT_SIZE = 256
MAX_DICT_SIZE = 1 << BIT_WIDTH  # 4096
MAX_CODE = MAX_DICT_SIZE - 1    # 4095
STRATEGY_FREEZE = 0


class LZWError(Exception):
    """Excecao base para erros do fluxo LZW."""


class LZWFormatError(LZWError):
    """Erro de formato de arquivo, cabecalho invalido ou payload truncado."""


class LZWCorruptedDataError(LZWError):
    """Erro de integridade no fluxo de codigos LZW durante a decodificacao."""
