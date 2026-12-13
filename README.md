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

## 6. Resultados dos Testes Reais e Análise

Os resultados abaixo foram obtidos pela execução real de `python tests/benchmark.py` invocando `lzw_tool` via subprocesso, com verificação de integridade byte a byte e hash `MD5` em todas as entradas:

| Categoria | Arquivo | Original (bytes) | Comprimido (bytes) | Taxa (Comp/Orig) | Variação | Tempo Comp (s) | Tempo Desc (s) | MD5 OK |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| Com redundância | `texto_puro.txt` | 600,000 | 107,199 | 0.1787 | -82.13% | 0.356 | 0.084 | SIM |
| Com redundância | `codigo_fonte.py` | 400,000 | 231,779 | 0.5794 | -42.06% | 0.221 | 0.169 | SIM |
| Com redundância | `imagem_rgb.bmp` | 1,440,054 | 883,886 | 0.6138 | -38.62% | 0.457 | 0.272 | SIM |
| Já comprimido | `arquivo.zip` | 500,134 | 710,261 | 1.4201 | +42.01% | 0.250 | 0.231 | SIM |
| Já comprimido | `documento.pdf` | 500,270 | 710,610 | 1.4205 | +42.05% | 0.228 | 0.172 | SIM |
| Já comprimido | `imagem.jpg` | 502,090 | 710,096 | 1.4143 | +41.43% | 0.252 | 0.210 | SIM |
| Caso de borda | `vazio.bin` | 0 | 6 | N/A (0 B) | +6 B (cabeçalho) | 0.063 | 0.057 | SIM |
| Caso de borda | `um_byte.bin` | 1 | 8 | 8.0000 | +700.00% | 0.057 | 0.063 | SIM |
| Caso de borda | `repetido_A.txt` | 100,000 | 677 | 0.0068 | -99.32% | 0.082 | 0.077 | SIM |
| Caso de borda (20 MB) | `grande_20mb.bin` | 20,971,520 | 9,274,355 | 0.4422 | -55.78% | 5.611 | 4.206 | SIM |

### Análise dos Resultados

1. **Arquivos com redundância (`texto_puro.txt`, `codigo_fonte.py`, `imagem_rgb.bmp`):**
   - O LZW obteve reduções expressivas de `-82.13%` em texto repetitivo, `-42.06%` em código-fonte Python e `-38.62%` em imagem BMP sem compressão, confirmando a eficácia do dicionário adaptativo de 12 bits em capturar prefixos frequentes.
2. **Arquivos já comprimidos (`arquivo.zip`, `documento.pdf`, `imagem.jpg`):**
   - Por possuírem alta entropia próxima do limite teórico, poucos prefixos se repetem antes do preenchimento do dicionário. Cada byte isolado passa a emitir um código de 12 bits (1,5 byte), levando à expansão esperada próxima de $12/8 = 1.5\times$ (taxas medidas entre `1.4143` e `1.4205`, ou cerca de `+42%`), com restauração 100% idêntica na descompressão.
3. **Casos de borda e `KwKwK`:**
   - `vazio.bin` gera exatamente os 6 bytes do cabeçalho `LZW1` e restaura `0` bytes; `um_byte.bin` gera 8 bytes (6 de cabeçalho + 2 bytes para o código único de 12 bits); e `repetido_A.txt` (100.000 bytes `'A'`) alcança taxa de `0.0068` (`-99.32%`), exercitando continuamente o caso especial `KwKwK`.
4. **Desempenho em 20 MB (`grande_20mb.bin`):**
   - Com **20.971.520 bytes (20 MiB)** misturando texto, registros estruturados e blocos de alta entropia que preenchem completamente as 4096 entradas do dicionário, o `lzw_tool` comprimiu em **5,611 s** e descomprimiu em **4,206 s** — aproximadamente **10x abaixo do limite de 60 segundos**, mantendo integridade `MD5` perfeita.
