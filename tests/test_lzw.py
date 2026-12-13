"""Suite de testes automatizados para o compressor/descompressor lzw_tool."""

import ast
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import (  # noqa: E402
    BIT_WIDTH,
    HEADER_SIZE,
    MAGIC,
    MAX_CODE,
    STRATEGY_FREEZE,
    LZWCorruptedDataError,
    LZWFormatError,
)
from src.bitstream import pack_codes, unpack_codes  # noqa: E402
from src.decoder import decode  # noqa: E402
from src.encoder import encode  # noqa: E402

FORBIDDEN_MODULES = {"zlib", "gzip", "bz2", "lzma", "zipfile", "tarfile"}


def _lzw_cmd(*args: str) -> list[str]:
    """Monta comando de execucao de lzw_tool compativel com POSIX e Windows."""
    exe = str(ROOT / "lzw_tool")
    if os.name == "nt":
        return [sys.executable, exe, *args]
    return [exe, *args]


class TestProjectCompliance(unittest.TestCase):
    """Verifica regras estruturais, shebang, LF, Makefile e proibicao de libs."""

    def test_entrypoint_and_makefile_format(self) -> None:
        lzw_tool_path = ROOT / "lzw_tool"
        typo_path = ROOT / "lzw-tool"
        makefile_path = ROOT / "Makefile"

        self.assertTrue(lzw_tool_path.is_file(), "lzw_tool deve existir na raiz.")
        self.assertFalse(typo_path.exists(), "Arquivo legado lzw-tool nao deve existir.")
        self.assertTrue(makefile_path.is_file(), "Makefile deve existir na raiz.")

        lzw_raw = lzw_tool_path.read_bytes()
        self.assertTrue(
            lzw_raw.startswith(b"#!/usr/bin/env python3\n"),
            "lzw_tool deve iniciar exatamente com #!/usr/bin/env python3 e quebra LF.",
        )
        self.assertNotIn(b"\r", lzw_raw, "lzw_tool deve usar apenas quebras LF.")

        mk_raw = makefile_path.read_bytes()
        self.assertNotIn(b"\r", mk_raw, "Makefile deve usar apenas quebras LF.")
        self.assertIn(b"\tchmod +x lzw_tool", mk_raw, "Makefile deve usar TAB real.")

    def test_no_forbidden_compression_imports_or_crlf_in_src(self) -> None:
        targets = [
            ROOT / "lzw_tool",
            *sorted((ROOT / "src").glob("*.py")),
            ROOT / "tests" / "benchmark.py",
        ]
        for path in targets:
            raw = path.read_bytes()
            self.assertNotIn(b"\r", raw, f"{path.name} contem CRLF.")
            text = raw.decode("utf-8")
            tree = ast.parse(text, filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertNotIn(top, FORBIDDEN_MODULES, f"Import proibido em {path}: {top}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    self.assertNotIn(top, FORBIDDEN_MODULES, f"Import proibido em {path}: {top}")
            for forbidden in FORBIDDEN_MODULES:
                self.assertNotIn(forbidden, text, f"Referencia proibida '{forbidden}' em {path}")


class TestBitstream(unittest.TestCase):
    """Testa cabecalho de 6 bytes e empacotamento/desempacotamento MSB-first."""

    def test_empty_codes_header(self) -> None:
        packed = pack_codes([])
        self.assertEqual(len(packed), HEADER_SIZE)
        self.assertEqual(packed, MAGIC + bytes([BIT_WIDTH, STRATEGY_FREEZE]))
        self.assertEqual(unpack_codes(packed), [])

    def test_exact_msb_first_bit_layout(self) -> None:
        packed_pair = pack_codes([0x123, 0x456])
        self.assertEqual(packed_pair, b"LZW1\x0c\x00\x12\x34\x56")
        self.assertEqual(unpack_codes(packed_pair), [0x123, 0x456])

        packed_odd = pack_codes([0xABC])
        self.assertEqual(packed_odd, b"LZW1\x0c\x00\xab\xc0")
        self.assertEqual(unpack_codes(packed_odd), [0xABC])

    def test_all_12bit_values_roundtrip(self) -> None:
        all_even = list(range(MAX_CODE + 1))  # 4096 codigos (par)
        all_odd = list(range(MAX_CODE))       # 4095 codigos (impar)
        self.assertEqual(unpack_codes(pack_codes(all_even)), all_even)
        self.assertEqual(unpack_codes(pack_codes(all_odd)), all_odd)

    def test_invalid_headers_and_truncation(self) -> None:
        with self.assertRaises(LZWFormatError):
            unpack_codes(b"LZW1\x0c")  # < 6 bytes
        with self.assertRaises(LZWFormatError):
            unpack_codes(b"LZW2\x0c\x00")  # magic invalido
        with self.assertRaises(LZWFormatError):
            unpack_codes(b"LZW1\x10\x00")  # largura 16 != 12
        with self.assertRaises(LZWFormatError):
            unpack_codes(b"LZW1\x0c\x01")  # estrategia 1 != 0
        with self.assertRaises(LZWFormatError):
            unpack_codes(b"LZW1\x0c\x00\xab")  # len(payload) % 3 == 1
        with self.assertRaises(LZWFormatError):
            unpack_codes(b"LZW1\x0c\x00\x12\x34\x56\xff")  # 4 bytes -> resto 1
        with self.assertRaises(ValueError):
            pack_codes([4096])
        with self.assertRaises(ValueError):
            pack_codes([-1])


class TestAlgorithm(unittest.TestCase):
    """Testa algoritmo LZW, caso especial KwKwK e congelamento em 4096."""

    def test_classic_abababa(self) -> None:
        codes = encode(b"ABABABA")
        self.assertEqual(codes, [65, 66, 256, 258])
        self.assertEqual(decode(codes), b"ABABABA")

    def test_edge_cases(self) -> None:
        for sample in [
            b"",
            b"\x00",
            b"A",
            b"\xff",
            b"A" * 100_000,
            bytes(range(256)),
            random.Random(42).randbytes(65_536),
        ]:
            with self.subTest(size=len(sample)):
                codes = encode(sample)
                self.assertEqual(decode(codes), sample)

    def test_dictionary_freeze_sync(self) -> None:
        # Gera entrada com mais de 5000 pares distintos para forcar congelamento em 4096
        rng = random.Random(12345)
        data = rng.randbytes(40_000)
        codes = encode(data)
        self.assertTrue(all(0 <= c <= MAX_CODE for c in codes))
        self.assertEqual(decode(codes), data)

    def test_corrupted_code_stream(self) -> None:
        with self.assertRaises(LZWCorruptedDataError):
            decode([256])  # Primeiro codigo >= 256
        with self.assertRaises(LZWCorruptedDataError):
            decode([65, 257])  # c > k (k=256)


class TestCLI(unittest.TestCase):
    """Testa execucao end-to-end de lzw_tool em modo normal, debug e erro."""

    def test_silent_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_in = Path(tmp) / "input.bin"
            p_comp = Path(tmp) / "output.lzw"
            p_rest = Path(tmp) / "restored.bin"
            payload = (b"MATA54 LZW Test! \x00\xff\x7f" * 500)
            p_in.write_bytes(payload)

            r_com = subprocess.run(
                _lzw_cmd("--com", str(p_in), str(p_comp)),
                capture_output=True,
                check=False,
            )
            self.assertEqual(r_com.returncode, 0)
            self.assertEqual(r_com.stdout, b"")
            self.assertEqual(r_com.stderr, b"")

            r_desc = subprocess.run(
                _lzw_cmd("--desc", str(p_comp), str(p_rest)),
                capture_output=True,
                check=False,
            )
            self.assertEqual(r_desc.returncode, 0)
            self.assertEqual(r_desc.stdout, b"")
            self.assertEqual(r_desc.stderr, b"")
            self.assertEqual(p_rest.read_bytes(), payload)

    def test_debug_abababa_and_freeze(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_in = Path(tmp) / "aba.txt"
            p_comp = Path(tmp) / "aba.lzw"
            p_rest = Path(tmp) / "aba_rest.txt"
            p_in.write_bytes(b"ABABABA")

            r_com = subprocess.run(
                _lzw_cmd("--debug", "--com", str(p_in), str(p_comp)),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(r_com.returncode, 0)
            self.assertEqual(r_com.stderr, "")
            for expected in ("65", "66", "256", "258", "(65, 66)"):
                self.assertIn(expected, r_com.stdout)

            r_desc = subprocess.run(
                _lzw_cmd("--debug", "--desc", str(p_comp), str(p_rest)),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(r_desc.returncode, 0)
            self.assertEqual(r_desc.stderr, "")
            self.assertIn("KwKwK", r_desc.stdout)
            self.assertEqual(p_rest.read_bytes(), b"ABABABA")

            # Teste de aviso de congelamento no --debug
            p_big = Path(tmp) / "big.bin"
            p_big_lzw = Path(tmp) / "big.lzw"
            p_big_rest = Path(tmp) / "big_rest.bin"
            p_big.write_bytes(random.Random(7).randbytes(10_000))

            r_big_c = subprocess.run(
                _lzw_cmd("--debug", "--com", str(p_big), str(p_big_lzw)),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(r_big_c.returncode, 0)
            self.assertIn("4096", r_big_c.stdout)
            self.assertIn("Freeze", r_big_c.stdout)

            r_big_d = subprocess.run(
                _lzw_cmd("--debug", "--desc", str(p_big_lzw), str(p_big_rest)),
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(r_big_d.returncode, 0)
            self.assertIn("4096", r_big_d.stdout)
            self.assertIn("Freeze", r_big_d.stdout)

    def test_cli_errors_and_corrupted_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p_in = Path(tmp) / "ok.bin"
            p_out = Path(tmp) / "out.bin"
            p_in.write_bytes(b"hello")

            bad_invocations = [
                [],
                ["--com"],
                ["--com", str(p_in)],
                ["--com", "--debug", str(p_in), str(p_out)],
                ["--com", str(p_in), str(p_out), "--debug"],
                ["--invalid", str(p_in), str(p_out)],
                ["--com", str(Path(tmp) / "missing.bin"), str(p_out)],
            ]
            for args in bad_invocations:
                with self.subTest(args=args):
                    res = subprocess.run(_lzw_cmd(*args), capture_output=True, check=False)
                    self.assertNotEqual(res.returncode, 0)
                    self.assertEqual(res.stdout, b"")
                    self.assertNotEqual(res.stderr, b"")

            # Arquivos corrompidos
            bad_files = [
                b"BAD!\x0c\x00",
                b"LZW1\x0c\x00\x12",  # resto 1 mod 3
                pack_codes([65, 257]),  # c > k
            ]
            for idx, content in enumerate(bad_files):
                p_bad = Path(tmp) / f"bad_{idx}.lzw"
                p_bad_out = Path(tmp) / f"bad_{idx}.out"
                p_bad.write_bytes(content)
                res = subprocess.run(
                    _lzw_cmd("--desc", str(p_bad), str(p_bad_out)),
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(res.returncode, 0)
                self.assertNotEqual(res.stderr, b"")
                self.assertFalse(p_bad_out.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
