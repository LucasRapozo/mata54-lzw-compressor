# lzw_tool — Compressor e Descompressor LZW (MATA54 / UFBA)

**Equipe:** \
David Guimarães Landim \
Lucas Pereira Rapozo \
Pedro Henrique Dias Simão

Implementação de compressor e descompressor sem perdas baseado no algoritmo **Lempel-Ziv-Welch (LZW)** para arquivos binários e textuais arbitrários, desenvolvido em **Python 3.12+** utilizando **exclusivamente a biblioteca padrão**.

---

## 1. Compilação (`make`) e Execução

### 1.1 Pré-requisitos e Obtenção do Código

- **Ambiente:** Linux (testado em Ubuntu 24.04 LTS) com **`make`** e **Python 3.12 ou superior** instalados (utilizando apenas a biblioteca padrão).
  - Para conferir a versão do Python instalada:
    ```bash
    python3 --version
    ```
- **Obtenção do projeto:** clone o repositório ou baixe e extraia o arquivo `.zip` do projeto:
  ```bash
  git clone https://github.com/LucasRapozo/mata54-lzw-compressor.git
  cd */mata54-lzw-compressor
  ```

### 1.2 Preparação do Executável

Com python 3.12 ou superior instalados e o repositório adquirido, na raiz do repositório (mata54-lzw-compressor) execute:

```bash
make
```

O alvo padrão do [Makefile](Makefile) concede permissão de execução ao script raiz [lzw_tool](lzw_tool) (`chmod +x lzw_tool`), que inicia com `#!/usr/bin/env python3` e quebras de linha Unix (`LF`).

Alvos auxiliares disponíveis:

```bash
make test       # Executa a suíte automatizada (tests/test_lzw.py)
make benchmark  # Executa o benchmark end-to-end com arquivo de 20 MB (tests/benchmark.py)
make clean      # Remove __pycache__ e arquivos temporários locais
```

### 1.3 Sintaxe da Linha de Comando (CLI)

```bash
./lzw_tool [--debug] <MODO> <arquivo_entrada> <arquivo_saida>
```

- `<MODO>` (obrigatório):
  - `--com`: comprime `<arquivo_entrada>` para `<arquivo_saida>`.
  - `--desc`: descomprime `<arquivo_entrada>` para `<arquivo_saida>`.
- `--debug` (opcional): quando informado, **deve preceder `<MODO>`**.
  - Sem `--debug`, a execução é totalmente silenciosa em `stdout`.
  - Com `--debug`, o arquivo de saída é gerado normalmente e o rastro passo a passo (string avaliada, código emitido/lido, novas entradas `(prefixo, byte)` no dicionário, aviso de congelamento em `4096` entradas e detecção do caso especial `KwKwK`) é impresso em `stdout`.
- **Tratamento de erros:** parâmetros inválidos (incluindo ordem invertida como `--com --debug`), arquivos inexistentes, erros de permissão ou arquivos comprimidos malformados/truncados produzem mensagem descritiva em `stderr` e encerram o processo com código de saída diferente de zero (`1`).

Exemplos:

```bash
./lzw_tool --com entrada.txt saida.lzw
./lzw_tool --desc saida.lzw restaurado.txt
./lzw_tool --debug --com entrada.txt saida.lzw
./lzw_tool --debug --desc saida.lzw restaurado.txt
```

---

## 2. Versão Implementada do Algoritmo LZW

Foi adotada a versão de **largura fixa de 12 bits** (`M = 4096`, códigos válidos de `0` a `4095`), utilizando apenas a biblioteca padrão do Python (sem `zlib`, `gzip`, `bz2`, `lzma` ou bibliotecas externas).

- **Alfabeto inicial (raízes):** códigos `0..255` correspondem aos 256 valores possíveis de 1 byte.
- **Entradas dinâmicas:** códigos `256..4095` (até `3840` novas cadeias aprendidas durante a passada única).

---

## 3. Estruturas de Dados e Complexidade $O(1)$

### 3.1 Codificador ([src/encoder.py](src/encoder.py))

- **Estrutura:** Tabela Hash nativa do Python (`dict[int, int]`), mantendo as raízes `0..255` implícitas.
- **Chave compactada:** Cada par `(codigo_prefixo, byte_sufixo)` é codificado pela chave inteira bijetiva:
  $$\text{chave} = (w \ll 8) \mid s$$
  onde $w \in [0, 4095]$ e $s \in [0, 255]$.
- **Complexidade:** Como nunca se armazena nem se concatena a string inteira na tabela de busca durante o caminho rápido, cada transição realiza apenas operações bitwise constantes e uma consulta/inserção em tabela hash de custo médio $O(1)$ por byte lido ($O(N)$ no tamanho $N$ da entrada, sem alocação de tuplas ou cópias de strings).

### 3.2 Decodificador ([src/decoder.py](src/decoder.py))

- **Estrutura:** Vetor de indexação direta (`list[bytes]`) de tamanho máximo `4096`, inicializado com `[bytes([i]) for i in range(256)]`.
- **Complexidade:** Cada código `c` recebido é resolvido diretamente por indexação `table[c]` em tempo $O(1)$ no pior caso.
- **Tratamento explícito do caso especial `KwKwK`:** Quando o codificador acaba de inserir uma cadeia `K + w` no índice `k` e imediatamente a encontra como próximo prefixo, ele emite o código `c == k` antes que o decodificador tenha inserido essa entrada. O decodificador trata o caso em $O(1)$ verificando:
  - Se $0 \le c < k$: $x = \text{table}[c]$
  - Se $c == k$ (**`KwKwK`**): $x = p + p[:1]$ (onde $p$ é a cadeia decodificada no passo anterior)
  - Se $c > k$ ou $c < 0$: lança `LZWCorruptedDataError` (fluxo corrompido).

---

## 4. Estratégia de Dicionário Cheio e Sincronia

- **Estrategia adotada:** **Congelamento (Freeze, código `0`)**.
- Quando o próximo índice disponível atinge `k == 4096`, nenhuma nova entrada é inserida no dicionário; tanto o codificador quanto o decodificador continuam utilizando normalmente os `4096` códigos já aprendidos até o fim do arquivo.
- **Sincronia determinística:** O codificador inicializa $k = 256$ e insere uma nova entrada a cada emissão de código após o primeiro símbolo (`k < 4096`). O decodificador também inicializa $k = 256$, não insere entrada ao ler o 1º código (que deve estar em `0..255`), e passa a inserir `p + x[:1]` exatamente um passo depois do codificador. Assim, ambos atingem `k == 4096` no mesmo limite e congelam de forma idêntica sem necessidade de sinalização adicional no fluxo.

---

## 5. Especificação do Formato Binário (`LZW1`)

Implementado em [src/bitstream.py](src/bitstream.py) com empacotamento e desempacotamento direto via operações bitwise (`<<`, `>>`, `&`, `|`).

### 5.1 Cabeçalho Fixo (6 bytes)

| Deslocamento | Tamanho | Campo | Valor Fixo | Descrição |
| ---: | ---: | --- | --- | --- |
| `0..3` | 4 bytes | Magic Number | `b"LZW1"` (`0x4C 0x5A 0x57 0x31`) | Identificador do formato |
| `4` | 1 byte | Largura dos códigos | `12` (`0x0C`, unsigned) | Largura fixa de 12 bits |
| `5` | 1 byte | Estratégia de dicionário | `0` (`0x00`, unsigned) | `0` = Congelamento (Freeze) |

### 5.2 Corpo de Dados (12 bits MSB-first)

Os códigos de 12 bits são empacotados em **ordem MSB-first** (bit mais significativo primeiro), agrupando cada par de códigos `(c1, c2)` em exatos **3 bytes (24 bits)**:

- `b0 = (c1 >> 4) & 0xFF`
- `b1 = ((c1 & 0x0F) << 4) | ((c2 >> 8) & 0x0F)`
- `b2 = c2 & 0xFF`

**Desempacotamento de cada bloco de 3 bytes `(b0, b1, b2)`:**

- `c1 = (b0 << 4) | (b1 >> 4)`
- `c2 = ((b1 & 0x0F) << 8) | b2`

### 5.3 Término, Padding e Detecção de Corrupção

- **Número ímpar de códigos:** O último código `c1` ocupa **2 bytes** finais com os 4 bits menos significativos zerados como padding:
  - `b0 = (c1 >> 4) & 0xFF`
  - `b1 = (c1 & 0x0F) << 4`
  - Na leitura, esses 2 bytes recuperam `c1 = (b0 << 4) | (b1 >> 4)` e descartam os 4 bits de padding.
- **Arquivo vazio (`0` bytes):** Na compressão, grava-se apenas o cabeçalho de `6` bytes (`payload` de `0` bytes). Na descompressão, após validar o cabeçalho, restaura-se um arquivo vazio de `0` bytes.
- **Validação de truncamento:** Como um payload válido só pode ter resto `0` (número par de códigos) ou `2` (último código ímpar) módulo `3`, qualquer arquivo com `len(data) < 6`, cabeçalho inválido ou `len(payload) % 3 == 1` é rejeitado com `LZWFormatError` (`exit(1)`).

---

## 6. Resultados dos Testes e Análise

### 6.1 Arquivos de Teste

Para a tabela de taxas de compressão foram usados arquivos reais de cada categoria da especificação. Os casos de borda são gerados por programa, pois o próprio conteúdo é o que se quer testar.

| Arquivo | Categoria | Origem |
| --- | --- | --- |
| `lista01.txt` | Com redundância | Texto extraído da Lista de Exercícios 01 de MATA54: `pdftotext -enc UTF-8 lista01.pdf lista01.txt` |
| `test_lzw.py` | Com redundância | Cópia de [tests/test_lzw.py](tests/test_lzw.py) (código-fonte Python) |
| `lista01_pag1.bmp` | Com redundância | Página 1 da lista a 100 dpi, BMP 24 bits (827×1170): `pdftoppm -f 1 -l 1 -r 100 lista01.pdf pag` e `convert pag-01.ppm -type TrueColor BMP3:lista01_pag1.bmp` |
| `foto_celular.bmp` | Com redundância | Foto de celular (720×1280) convertida para BMP 24 bits: `convert foto_celular.jpg -type TrueColor BMP3:foto_celular.bmp` |
| `fontes.zip` | Já comprimido | O próprio projeto compactado: `zip -9 -r -X fontes.zip lzw_tool Makefile README.md src tests -x '*__pycache__*'` |
| `lista01.pdf` | Já comprimido | Lista de Exercícios 01 de MATA54 (PDF original) |
| `foto_celular.jpg` | Já comprimido | Foto de celular, JPEG progressivo 720×1280, sem edição |
| `vazio.bin`, `um_byte.bin`, `repetido_A.txt` | Caso de borda | Gerados: 0 bytes, 1 byte (`Z`) e 100.000 bytes `A` |
| `grande_20mb.bin` | Caso de borda | Gerado por `_make_20mb_fixture()` de [tests/benchmark.py](tests/benchmark.py): 20 MiB de texto, registros JSON e blocos aleatórios |

O PDF da lista (material da disciplina) e a foto (pessoal) não são versionados no repositório. Os comandos acima permitem gerar os arquivos derivados a partir de qualquer PDF ou foto equivalente. O ZIP é gerado com a ferramenta `zip` do sistema apenas para produzir a entrada de teste; o `lzw_tool` não usa nenhum módulo de compressão.

### 6.2 Procedimento

Cada arquivo foi comprimido e descomprimido pelo `lzw_tool` três vezes, e a tabela registra a mediana dos tempos. A integridade foi verificada por hash `MD5` e por comparação byte a byte entre o original e o arquivo restaurado. Ambiente: Python 3.12.3, na máquina de um dos integrantes da equipe.

O alvo `make benchmark` executa uma verificação equivalente sobre arquivos sintéticos gerados por [tests/benchmark.py](tests/benchmark.py), sem depender de arquivos externos.

### 6.3 Tabela de Taxas de Compressão

| Categoria | Arquivo | Original (bytes) | Comprimido (bytes) | Taxa (Comp/Orig) | Variação | Tempo Comp (s) | Tempo Desc (s) | MD5 OK |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| Com redundância | `lista01.txt` | 65,532 | 35,333 | 0.5392 | -46.08% | 0.049 | 0.040 | SIM |
| Com redundância | `test_lzw.py` | 11,730 | 5,445 | 0.4642 | -53.58% | 0.034 | 0.035 | SIM |
| Com redundância | `lista01_pag1.bmp` | 2,906,334 | 221,307 | 0.0761 | -92.39% | 0.357 | 0.081 | SIM |
| Com redundância | `foto_celular.bmp` | 2,764,854 | 3,256,088 | 1.1777 | +17.77% | 0.711 | 0.534 | SIM |
| Já comprimido | `fontes.zip` | 17,481 | 24,378 | 1.3945 | +39.45% | 0.033 | 0.032 | SIM |
| Já comprimido | `lista01.pdf` | 306,343 | 431,174 | 1.4075 | +40.75% | 0.111 | 0.091 | SIM |
| Já comprimido | `foto_celular.jpg` | 66,933 | 94,334 | 1.4094 | +40.94% | 0.047 | 0.044 | SIM |
| Caso de borda | `vazio.bin` | 0 | 6 | N/A (0 B) | +6 B (cabeçalho) | 0.028 | 0.029 | SIM |
| Caso de borda | `um_byte.bin` | 1 | 8 | 8.0000 | +700.00% | 0.032 | 0.030 | SIM |
| Caso de borda | `repetido_A.txt` | 100,000 | 677 | 0.0068 | -99.32% | 0.041 | 0.027 | SIM |
| Caso de borda (20 MB) | `grande_20mb.bin` | 20,971,520 | 9,274,355 | 0.4422 | -55.78% | 3.463 | 1.429 | SIM |

### 6.4 Análise dos Resultados

Com códigos de 12 bits, cada código emitido custa 1,5 byte. O arquivo diminui quando, em média, cada código representa mais de 1,5 byte da entrada, e aumenta quando representa menos. Essa relação explica todos os resultados abaixo.

1. **Texto e código-fonte (`lista01.txt`, `test_lzw.py`):**
   - Reduções de `-46.08%` e `-53.58%`, com cada código representando em média 2,8 e 3,2 bytes, graças à repetição de palavras, palavras-chave e indentação.
   - Em `lista01.txt`, o dicionário enche por volta do byte 10.900 e congela; o restante do texto é codificado apenas com as sequências aprendidas no início do arquivo. Em `test_lzw.py` (3.626 códigos emitidos), o dicionário não chega a encher.
2. **Imagens BMP (`lista01_pag1.bmp`, `foto_celular.bmp`):**
   - O resultado depende do conteúdo da imagem, e não do formato. A página da lista tem grandes áreas de fundo branco, isto é, longas sequências do mesmo byte, e cada código chega a representar em média 19,7 bytes (`-92.39%`).
   - A foto de celular aumentou `+17.77%`. O ruído do sensor faz com que quase nenhuma sequência de pixels se repita exatamente, e cada código representa em média apenas 1,27 byte, abaixo do ponto de equilíbrio de 1,5. Além disso, o dicionário enche nos primeiros 10.000 bytes (menos de 0,4% da imagem) e congela com sequências do topo da foto, que pouco servem para o restante dela. Esse resultado mostra uma limitação da versão de largura fixa com congelamento: um dicionário maior ou a estratégia de reset se adaptariam melhor a imagens fotográficas.
3. **Arquivos já comprimidos (`fontes.zip`, `lista01.pdf`, `foto_celular.jpg`):**
   - Por terem alta entropia, quase todo byte gera um código próprio, e o tamanho se aproxima do limite de 1,5 vez previsto na especificação (taxas entre `1.3945` e `1.4094`).
   - As taxas ficam um pouco abaixo de 1,5 porque cabeçalhos e metadados (nomes de arquivos no ZIP, estrutura textual do PDF, marcadores do JPEG) ainda contêm algumas repetições. Em todos os casos a restauração foi idêntica ao original.
4. **Casos de borda:**
   - `vazio.bin` gera exatamente os 6 bytes do cabeçalho `LZW1` e restaura 0 bytes; `um_byte.bin` gera 8 bytes (6 de cabeçalho e 2 para o único código de 12 bits); e `repetido_A.txt` (100.000 bytes `A`) alcança taxa de `0.0068` (`-99.32%`), exercitando continuamente o caso especial `KwKwK`.
5. **Desempenho:**
   - O arquivo de 20 MiB, que enche o dicionário, foi comprimido em **3,463 s** e descomprimido em **1,429 s**, muito abaixo do limite de 60 segundos da especificação, com integridade `MD5` confirmada. Entre os arquivos reais, o mais lento foi `foto_celular.bmp` (2,7 MB), com 0,711 s na compressão.
