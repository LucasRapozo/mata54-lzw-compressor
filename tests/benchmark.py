"""Benchmark automatizado end-to-end para lzw_tool (incluindo arquivo de 20 MB)."""

from __future__ import annotations

import binascii
import hashlib
import os
import random
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _lzw_cmd(*args: str) -> list[str]:
    exe = str(ROOT / "lzw_tool")
    if os.name == "nt":
        return [sys.executable, exe, *args]
    return [exe, *args]


def _md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _make_text_corpus(target_bytes: int) -> bytes:
    paragraphs = (
        "Universidade Federal da Bahia — Instituto de Computacao (MATA54: Estrutura de Dados e Algoritmos II).\n"
        "O algoritmo Lempel-Ziv-Welch (LZW) constroi dinamicamente uma tabela de cadeias prefixadas durante uma unica passada.\n"
        "Com codigos de largura fixa em 12 bits (4096 entradas) e congelamento ao atingir o limite, o decodificador reconstrui "
        "o dicionario em sincronia exata com o codificador, tratando inclusive o caso especial KwKwK.\n"
        "Registro de telemetria: status=OK, latencia_ms=12.4, taxa_compressao=variavel, integridade=MD5_VERIFICADO.\n\n"
    ).encode("utf-8")
    repeats = (target_bytes // len(paragraphs)) + 1
    return (paragraphs * repeats)[:target_bytes]


def _make_source_corpus(target_bytes: int) -> bytes:
    chunks: list[bytes] = []
    for p in sorted((ROOT / "src").glob("*.py")):
        chunks.append(p.read_bytes())
    stdlib_dir = Path(os.__file__).resolve().parent
    for name in ("argparse.py", "ast.py", "collections/__init__.py", "json/decoder.py", "pathlib.py"):
        candidate = stdlib_dir / name
        if candidate.is_file():
            chunks.append(candidate.read_bytes())
    joined = b"\n".join(chunks)
    repeats = (target_bytes // len(joined)) + 1
    return (joined * repeats)[:target_bytes]


def _make_bmp(width: int = 800, height: int = 600) -> bytes:
    row_stride = (width * 3 + 3) & ~3
    pixel_size = row_stride * height
    file_size = 54 + pixel_size
    header = struct.pack(
        "<2sIHHI", b"BM", file_size, 0, 0, 54
    ) + struct.pack(
        "<IIIHHIIIIII", 40, width, height, 1, 24, 0, pixel_size, 2835, 2835, 0, 0
    )
    rows = bytearray(pixel_size)
    for y in range(height):
        band = (y // 100) % 6
        c1 = bytes([(band * 40) & 0xFF, (band * 85) & 0xFF, (255 - band * 40) & 0xFF])
        c2 = bytes([240, 240, 240])
        row_off = y * row_stride
        if 150 <= y < 450:
            line = (c1 * 250) + (c2 * 300) + (c1 * 250)
        else:
            line = c1 * width
        rows[row_off:row_off + width * 3] = line[:width * 3]
    return header + bytes(rows)


def _make_zip_fixture(target_bytes: int) -> bytes:
    """Monta um ZIP valido manualmente (metodo STORED) com payload de alta entropia.

    O conteudo aleatorio simula dados ja comprimidos sem depender de nenhum
    modulo de compressao, proibidos pela especificacao.
    """
    rng = random.Random(101)
    name = b"random_payload.bin"
    data = rng.randbytes(target_bytes)
    crc = binascii.crc32(data) & 0xFFFFFFFF
    size = len(data)

    # Local file header (assinatura 0x04034B50), metodo 0 = STORED
    local = struct.pack(
        "<IHHHHHIIIHH", 0x04034B50, 20, 0, 0, 0, 0, crc, size, size, len(name), 0
    ) + name
    # Central directory header (assinatura 0x02014B50) apontando para o offset 0
    central = struct.pack(
        "<IHHHHHHIIIHHHHHII",
        0x02014B50, 20, 20, 0, 0, 0, 0, crc, size, size, len(name), 0, 0, 0, 0, 0, 0,
    ) + name
    cd_offset = len(local) + size
    # End of central directory (assinatura 0x06054B50)
    eocd = struct.pack(
        "<IHHHHIIH", 0x06054B50, 0, 0, 1, 1, len(central), cd_offset, 0
    )
    return local + data + central + eocd


def _make_pdf_fixture(target_bytes: int) -> bytes:
    rng = random.Random(202)
    # Stream binario de alta entropia simulando conteudo ja comprimido
    stream_data = rng.randbytes(target_bytes)
    body = (
        b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>\nendobj\n"
        + f"4 0 obj\n<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
        + stream_data
        + b"\nendstream\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
    )
    return body


def _make_jpeg_fixture(target_bytes: int) -> bytes:
    rng = random.Random(303)
    # Estrutura JFIF com payload de alta entropia simulando scan comprimido Huffman
    jfif_header = (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
        b"\xff\xdb\x00\x43\x00" + bytes(range(1, 65))
        + b"\xff\xc0\x00\x0b\x08\x01\x00\x01\x00\x01\x01\x11\x00"
        + b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00"
    )
    scan_raw = rng.randbytes(target_bytes).replace(b"\xff", b"\xff\x00")
    return jfif_header + scan_raw + b"\xff\xd9"


def _make_20mb_fixture() -> bytes:
    target = 20 * 1024 * 1024  # 20.971.520 bytes exatos
    rng = random.Random(2026)
    block_text = _make_text_corpus(8192)
    block_json = (
        b'{"evento":"sync","modulo":"lzw_12b","estrategia":"freeze","status":200,'
        b'"payload":"' + b"ABCDEF0123456789" * 8 + b'"}\n'
    ) * 32
    # Inclui tambem blocos de ruido controlado para garantir preenchimento total das 4096 entradas
    block_entropy = rng.randbytes(4096)
    unit = block_text + block_json + block_entropy
    repeats = (target // len(unit)) + 1
    return (unit * repeats)[:target]


def run_benchmark() -> int:
    fixtures: list[tuple[str, str, bytes]] = [
        ("Com redundancia", "texto_puro.txt", _make_text_corpus(600_000)),
        ("Com redundancia", "codigo_fonte.py", _make_source_corpus(400_000)),
        ("Com redundancia", "imagem_rgb.bmp", _make_bmp(800, 600)),
        ("Ja comprimido", "arquivo.zip", _make_zip_fixture(500_000)),
        ("Ja comprimido", "documento.pdf", _make_pdf_fixture(500_000)),
        ("Ja comprimido", "imagem.jpg", _make_jpeg_fixture(500_000)),
        ("Caso de borda", "vazio.bin", b""),
        ("Caso de borda", "um_byte.bin", b"Z"),
        ("Caso de borda", "repetido_A.txt", b"A" * 100_000),
        ("Caso de borda (20 MB)", "grande_20mb.bin", _make_20mb_fixture()),
    ]

    rows: list[str] = []
    rows.append(
        "| Categoria | Arquivo | Original (bytes) | Comprimido (bytes) | "
        "Taxa (Comp/Orig) | Variacao | Tempo Comp (s) | Tempo Desc (s) | MD5 OK |"
    )
    rows.append("|---|---|---:|---:|---:|---:|---:|---:|:---:|")

    all_ok = True
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for category, name, payload in fixtures:
            p_orig = tmp_dir / name
            p_comp = tmp_dir / f"{name}.lzw"
            p_rest = tmp_dir / f"{name}.rest"
            p_orig.write_bytes(payload)

            t0 = time.perf_counter()
            r_com = subprocess.run(
                _lzw_cmd("--com", str(p_orig), str(p_comp)),
                capture_output=True,
                check=False,
            )
            t1 = time.perf_counter()

            t2 = time.perf_counter()
            r_desc = subprocess.run(
                _lzw_cmd("--desc", str(p_comp), str(p_rest)),
                capture_output=True,
                check=False,
            )
            t3 = time.perf_counter()

            if r_com.returncode != 0 or r_desc.returncode != 0:
                print(
                    f"FALHA em {name}: com={r_com.returncode}, desc={r_desc.returncode}",
                    file=sys.stderr,
                )
                all_ok = False
                continue

            if r_com.stdout or r_com.stderr or r_desc.stdout or r_desc.stderr:
                print(f"FALHA em {name}: stdout/stderr nao vazio no modo normal.", file=sys.stderr)
                all_ok = False

            orig_size = p_orig.stat().st_size
            comp_size = p_comp.stat().st_size
            t_com = t1 - t0
            t_desc = t3 - t2

            md5_orig = _md5_file(p_orig)
            md5_rest = _md5_file(p_rest)
            integrity = (md5_orig == md5_rest) and (p_orig.read_bytes() == p_rest.read_bytes())
            if not integrity:
                all_ok = False

            if t_com >= 60.0 or t_desc >= 60.0:
                print(f"AVISO: {name} excedeu 60s ({t_com:.2f}s / {t_desc:.2f}s)", file=sys.stderr)
                all_ok = False

            if orig_size > 0:
                ratio = comp_size / orig_size
                ratio_str = f"{ratio:.4f}"
                delta_pct = (ratio - 1.0) * 100.0
                delta_str = f"{delta_pct:+.2f}%"
            else:
                ratio_str = "N/A (0 B)"
                delta_str = "+6 B (cabecalho)"

            rows.append(
                f"| {category} | `{name}` | {orig_size:,} | {comp_size:,} | "
                f"{ratio_str} | {delta_str} | {t_com:.3f} | {t_desc:.3f} | "
                f"{'SIM' if integrity else 'NAO'} |"
            )

    print("\n".join(rows))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(run_benchmark())
