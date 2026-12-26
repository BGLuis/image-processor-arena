# 🏆 Pódio da Arena: Go Puro × Rust Puro

**Modo de Execução**: `HTTP`  
**Tier de Execução**: `ACCELERATED`  
**Métrica primária**: codec (servidor, X-Arena-*-Ns)  
**Iterações por teste**: 10 medidas (+ 3 warmup); tempos como mediana [p25-p75]  
**Máquina**: Intel(R) Xeon(R) 6975P-C (4 CPUs lógicas), Linux-7.0.0-1018-aws-x86_64-with-glibc2.39  
**Data da Coleta**: 2026-12-26 11:51:34

## Notas de Medição

- Métrica primária: tempo de codec reportado pelo servidor nos headers X-Arena-*-Ns (transcode = decode + encode; analyze = só a análise nos dois servidores). A coluna de parede do cliente inclui rede, PAM e serialização. Requisições sequenciais em conexão persistente.
- Regra de empate (a mesma no console, no Markdown e no JSON): há empate estatístico quando os intervalos p25-p75 das duas medianas se sobrepõem; só vale como vitória uma diferença fora deles.
- Razão geométrica = média geométrica de (tempo do Go ÷ tempo do Rust) sobre as tarefas; acima de 1 o Rust é mais rápido, abaixo de 1 o Go. Ela pondera a magnitude, que a contagem de vitórias ignora.
- Cada saída é decodificada por um decoder de referência (Pillow/libjxl/libavif) antes de o tempo ser aceito; lossless exige igualdade exata e lossy um PSNR mínimo por classe de imagem. PSNR RGB sobre os pixels opacos do original. O tempo só é comparável junto do tamanho e da qualidade.
- C++ e Python: fora do duelo Go × Rust. Os codecs são bibliotecas nativas em C/C++ (só PNG, sem elas, no tier portable), e a política de pureza da arena vale só para Go e Rust. Os servidores desses engines fecham a conexão a cada resposta, o que só afeta o tempo de parede.

## 📋 Matriz de Suporte por Operação

| Operação | Suporte em Go | Suporte em Rust |
|---|---|---|
| analyze | ✅ Suportado | ✅ Suportado |
| encode | ✅ Suportado | ✅ Suportado |
| decode | ✅ Suportado | ✅ Suportado |
| transcode | ✅ Suportado | ✅ Suportado |
| resize | ✅ Suportado | ✅ Suportado |
| filter | ✅ Suportado | ✅ Suportado |
| seam_carving | ✅ Suportado | ❌ Não suportado |

## 🥇 Classificação Geral

**Razão geométrica Go/Rust (tempo): 2.47x** (Rust 2.47x mais rápido).

Vitórias em tempo de codec (empate estatístico quando os intervalos p25-p75 se sobrepõem):

- Go Puro: 7/34 (20.6%)
- Rust Puro: 27/34 (79.4%)
- Empates estatísticos: 0/34 (0.0%)

## 🧮 Por Operação

| Operação | Tarefas | Go | Rust | Empates | Razão geométrica Go/Rust | Leitura |
|---|---|---|---|---|---|---|
| analyze | 4 | 0 | 4 | 0 | 1.21x | Rust 1.21x mais rápido |
| encode | 21 | 3 | 18 | 0 | 3.81x | Rust 3.81x mais rápido |
| decode | 5 | 2 | 3 | 0 | 1.75x | Rust 1.75x mais rápido |
| transcode | 4 | 2 | 2 | 0 | 0.79x | Go 1.27x mais rápido |
| total | 34 | 7 | 27 | 0 | 2.47x | Rust 2.47x mais rápido |

## 📊 Tabela Completa de Resultados

Parâmetros (arena.toml `[params]`): q=75, effort=4, mode padrão `lossy`. Go/Rust acima de 1 significa saída maior no Go; o tempo só é comparável junto do tamanho e da qualidade (PSNR RGB contra o original, decodificado pela referência; `exato` = idêntico bit a bit).

| Tarefa / Operação | Go codec (ms) | Go MP/s | Rust codec (ms) | Rust MP/s | Go parede cliente (ms) | Rust parede cliente (ms) | Go (bytes) | Rust (bytes) | Go/Rust | PSNR Go | PSNR Rust | 🥇 Vencedor (codec) | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 14.58 [14.50-15.32] | 17.99 | 12.88 [12.76-12.92] | 20.35 | 15.36 | 13.51 | 0 | 0 | - | - | - | Rust | **1.13x** |
| Analyze [screenshot.pam] | 14.16 [13.96-14.45] | 18.51 | 11.57 [11.54-11.65] | 22.66 | 15.14 | 12.39 | 0 | 0 | - | - | - | Rust | **1.22x** |
| Analyze [illustration.pam] | 14.45 [14.21-14.71] | 18.14 | 11.61 [11.60-11.66] | 22.57 | 15.51 | 12.41 | 0 | 0 | - | - | - | Rust | **1.24x** |
| Analyze [alpha.pam] | 14.61 [14.38-15.21] | 17.94 | 11.91 [11.89-11.98] | 22.02 | 15.68 | 12.91 | 0 | 0 | - | - | - | Rust | **1.23x** |
| Encode PNG [photo.pam] | 13.63 [13.53-13.68] | 19.24 | 54.51 [54.47-54.57] | 4.81 | 14.69 | 55.65 | 171296 | 167611 | 1.02x | exato | exato | Go | **4.00x** |
| Encode PNG [screenshot.pam] | 4.38 [4.29-4.49] | 59.89 | 1.64 [1.61-1.64] | 160.12 | 5.44 | 2.15 | 7687 | 3804 | 2.02x | exato | exato | Rust | **2.67x** |
| Encode PNG [illustration.pam] | 6.21 [6.09-6.35] | 42.20 | 2.05 [2.03-2.05] | 128.16 | 7.31 | 2.54 | 8910 | 5517 | 1.62x | exato | exato | Rust | **3.04x** |
| Encode PNG [alpha.pam] | 5.92 [5.82-6.05] | 44.26 | 3.51 [3.49-3.53] | 74.61 | 7.21 | 4.24 | 14825 | 10690 | 1.39x | exato | exato | Rust | **1.69x** |
| Encode JPEG [photo.pam] | 5.04 [4.97-5.17] | 51.98 | 1.70 [1.68-1.72] | 153.94 | 5.91 | 2.29 | 18501 | 18575 | 1.00x | 38.45 dB | 38.18 dB | Rust | **2.96x** |
| Encode JPEG [screenshot.pam] | 4.56 [4.44-4.67] | 57.54 | 1.89 [1.87-1.92] | 138.97 | 5.29 | 2.42 | 55900 | 56551 | 0.99x | 30.69 dB | 29.82 dB | Rust | **2.42x** |
| Encode JPEG [illustration.pam] | 3.30 [3.28-3.34] | 79.39 | 1.66 [1.64-1.67] | 158.25 | 4.26 | 2.24 | 16992 | 17470 | 0.97x | 31.19 dB | 31.01 dB | Rust | **1.99x** |
| Encode WebP Lossy [photo.pam] | 34.43 [34.34-34.66] | 7.61 | 15.64 [15.62-15.65] | 16.76 | 35.49 | 16.58 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **2.20x** |
| Encode WebP Lossless [photo.pam] | 74.05 [72.68-74.50] | 3.54 | 2.37 [2.35-2.40] | 110.43 | 75.12 | 3.01 | 146160 | 172622 | 0.85x | exato | exato | Rust | **31.19x** |
| Encode WebP Lossy [screenshot.pam] | 38.94 [38.69-39.12] | 6.73 | 15.77 [15.75-15.82] | 16.62 | 40.43 | 16.71 | 23106 | 15082 | 1.53x | 32.17 dB | 32.45 dB | Rust | **2.47x** |
| Encode WebP Lossless [screenshot.pam] | 61.36 [61.25-61.70] | 4.27 | 0.74 [0.74-0.75] | 352.51 | 62.41 | 1.18 | 1324 | 2866 | 0.46x | exato | exato | Rust | **82.51x** |
| Encode WebP Lossy [illustration.pam] | 33.20 [33.15-33.38] | 7.90 | 12.26 [12.22-12.29] | 21.39 | 34.40 | 13.27 | 11864 | 9386 | 1.26x | 31.75 dB | 31.68 dB | Rust | **2.71x** |
| Encode WebP Lossless [illustration.pam] | 61.83 [61.30-63.26] | 4.24 | 0.79 [0.78-0.80] | 332.30 | 62.73 | 1.24 | 2584 | 12226 | 0.21x | exato | exato | Rust | **78.38x** |
| Encode WebP Lossy [alpha.pam] | 44.48 [44.19-44.79] | 5.89 | 11.77 [11.71-11.80] | 22.27 | 45.79 | 12.92 | 18670 | 9276 | 2.01x | 30.68 dB | 30.86 dB | Rust | **3.78x** |
| Encode WebP Lossless [alpha.pam] | 59.88 [59.49-60.38] | 4.38 | 0.79 [0.78-0.79] | 333.62 | 61.05 | 1.43 | 7922 | 9910 | 0.80x | exato | exato | Rust | **76.20x** |
| Encode AVIF Lossy [photo.pam] | 50.92 [50.82-51.07] | 5.15 | 257.97 [257.57-258.78] | 1.02 | 52.22 | 258.99 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **5.07x** |
| Encode AVIF Lossy [screenshot.pam] | 77.10 [76.82-77.58] | 3.40 | 270.53 [268.21-271.94] | 0.97 | 78.65 | 271.60 | 38247 | 27173 | 1.41x | 33.06 dB | 45.28 dB | Go | **3.51x** |
| Encode JXL Lossy [photo.pam] | 43.22 [42.78-43.59] | 6.07 | 10.42 [10.40-10.44] | 25.16 | 44.31 | 11.29 | 11961 | 10765 | 1.11x | 38.25 dB | 39.41 dB | Rust | **4.15x** |
| Encode JXL Lossless [photo.pam] | 179.54 [178.35-181.39] | 1.46 | 27.88 [27.47-28.06] | 9.40 | 180.60 | 29.11 | 139516 | 171924 | 0.81x | exato | exato | Rust | **6.44x** |
| Encode JXL Lossy [screenshot.pam] | 64.83 [63.58-65.53] | 4.04 | 17.15 [16.84-17.32] | 15.28 | 66.10 | 18.21 | 30793 | 33987 | 0.91x | 31.83 dB | 31.85 dB | Rust | **3.78x** |
| Encode JXL Lossless [screenshot.pam] | 137.81 [136.92-139.07] | 1.90 | 20.50 [20.14-21.08] | 12.79 | 138.78 | 21.69 | 4522 | 6998 | 0.65x | exato | exato | Rust | **6.72x** |
| Decode PNG [photo.png] | 5.66 [5.62-5.80] | 46.29 | 1.71 [1.69-1.71] | 153.40 | 6.31 | 2.28 | 786495 | 786495 | 1.00x | exato | exato | Rust | **3.31x** |
| Decode JPEG [photo.jpg] | 3.20 [3.10-3.39] | 81.86 | 0.73 [0.73-0.74] | 359.45 | 3.88 | 1.16 | 786495 | 786495 | 1.00x | 46.87 dB | 55.53 dB | Rust | **4.39x** |
| Decode WEBP [photo.webp] | 13.70 [13.56-13.93] | 19.14 | 2.35 [2.35-2.36] | 111.36 | 14.77 | 2.83 | 786495 | 786495 | 1.00x | exato | exato | Rust | **5.82x** |
| Decode AVIF [photo.avif] | 3.60 [3.50-3.72] | 72.77 | 9.36 [9.29-9.41] | 28.01 | 4.12 | 10.00 | 786495 | 786495 | 1.00x | 53.91 dB | 53.91 dB | Go | **2.60x** |
| Decode JXL [photo.jxl] | 8.04 [7.44-8.27] | 32.60 | 15.77 [15.63-15.94] | 16.62 | 8.83 | 16.61 | 786495 | 786495 | 1.00x | 54.24 dB | 54.23 dB | Go | **1.96x** |
| Transcode PNG -> WebP | 40.29 [39.91-40.77] | 6.51 | 17.37 [17.35-17.40] | 15.09 | 41.16 | 18.08 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **2.32x** |
| Transcode PNG -> AVIF | 57.57 [57.00-57.80] | 4.55 | 257.45 [257.02-258.65] | 1.02 | 58.55 | 258.11 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **4.47x** |
| Transcode JPEG -> WebP | 38.61 [38.42-38.72] | 6.79 | 16.69 [16.65-16.74] | 15.71 | 39.25 | 17.26 | 12624 | 9842 | 1.28x | 38.96 dB | 39.70 dB | Rust | **2.31x** |
| Transcode JXL -> PNG | 22.77 [22.39-22.95] | 11.51 | 71.47 [71.06-71.93] | 3.67 | 23.47 | 72.20 | 178784 | 175387 | 1.02x | 54.24 dB | 54.23 dB | Go | **3.14x** |

## 🌐 Todos os Engines (Go, Rust, C++, Python)

Classificação sobre as 34 tarefas que todos completaram. Distância = média geométrica de (tempo do engine ÷ tempo do mais rápido na tarefa); 1.00x seria o mais rápido em todas.

| # | Engine | Distância ao mais rápido | Tarefas vencidas (sem empate) |
|---|---|---|---|
| 1 | C++ | 1.81x | 17/34 |
| 2 | Rust | 1.92x | 9/34 |
| 3 | Python | 3.63x | 3/34 |
| 4 | Go | 4.73x | 3/34 |

| Tarefa / Operação | Go (ms) | Rust (ms) | C++ (ms) | Python (ms) | Go (bytes) | PSNR Go | Rust (bytes) | PSNR Rust | C++ (bytes) | PSNR C++ | Python (bytes) | PSNR Python | 🥇 Mais rápido |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 14.58 [14.50-15.32] | 12.88 [12.76-12.92] | 11.87 [11.49-12.07] | 1806.04 [1800.79-1811.14] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [screenshot.pam] | 14.16 [13.96-14.45] | 11.57 [11.54-11.65] | 10.31 [9.86-10.83] | 1765.19 [1762.38-1775.23] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [illustration.pam] | 14.45 [14.21-14.71] | 11.61 [11.60-11.66] | 9.90 [9.86-10.51] | 1758.68 [1754.46-1767.94] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [alpha.pam] | 14.61 [14.38-15.21] | 11.91 [11.89-11.98] | 10.28 [10.17-10.42] | 1596.81 [1594.54-1601.73] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Encode PNG [photo.pam] | 13.63 [13.53-13.68] | 54.51 [54.47-54.57] | 53.01 [52.95-53.05] | 55.60 [55.50-55.67] | 171296 | exato | 167611 | exato | 165886 | exato | 165808 | exato | Go |
| Encode PNG [screenshot.pam] | 4.38 [4.29-4.49] | 1.64 [1.61-1.64] | 4.45 [4.44-4.49] | 4.20 [4.18-4.20] | 7687 | exato | 3804 | exato | 4008 | exato | 4008 | exato | Rust |
| Encode PNG [illustration.pam] | 6.21 [6.09-6.35] | 2.05 [2.03-2.05] | 4.91 [4.88-4.96] | 5.26 [5.24-5.27] | 8910 | exato | 5517 | exato | 6119 | exato | 6119 | exato | Rust |
| Encode PNG [alpha.pam] | 5.92 [5.82-6.05] | 3.51 [3.49-3.53] | 7.49 [7.48-7.53] | 6.84 [6.81-6.86] | 14825 | exato | 10690 | exato | 10674 | exato | 10661 | exato | Rust |
| Encode JPEG [photo.pam] | 5.04 [4.97-5.17] | 1.70 [1.68-1.72] | 0.50 [0.48-0.51] | 0.70 [0.69-0.70] | 18501 | 38.45 dB | 18575 | 38.18 dB | 18521 | 38.42 dB | 18521 | 38.46 dB | C++ |
| Encode JPEG [screenshot.pam] | 4.56 [4.44-4.67] | 1.89 [1.87-1.92] | 0.60 [0.59-0.62] | 0.81 [0.80-0.82] | 55900 | 30.69 dB | 56551 | 29.82 dB | 55977 | 30.68 dB | 56041 | 30.68 dB | C++ |
| Encode JPEG [illustration.pam] | 3.30 [3.28-3.34] | 1.66 [1.64-1.67] | 0.45 [0.44-0.45] | 0.65 [0.63-0.67] | 16992 | 31.19 dB | 17470 | 31.01 dB | 17019 | 31.20 dB | 17024 | 31.19 dB | C++ |
| Encode WebP Lossy [photo.pam] | 34.43 [34.34-34.66] | 15.64 [15.62-15.65] | 6.27 [6.25-6.33] | 6.21 [6.16-6.23] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | Python |
| Encode WebP Lossless [photo.pam] | 74.05 [72.68-74.50] | 2.37 [2.35-2.40] | 126.04 [125.86-126.14] | 140.17 [139.31-142.08] | 146160 | exato | 172622 | exato | 113884 | exato | 113474 | exato | Rust |
| Encode WebP Lossy [screenshot.pam] | 38.94 [38.69-39.12] | 15.77 [15.75-15.82] | 7.02 [7.01-7.04] | 6.89 [6.86-6.92] | 23106 | 32.17 dB | 15082 | 32.45 dB | 15660 | 32.34 dB | 15660 | 32.34 dB | Python |
| Encode WebP Lossless [screenshot.pam] | 61.36 [61.25-61.70] | 0.74 [0.74-0.75] | 4.75 [4.73-4.82] | 4.78 [4.77-4.80] | 1324 | exato | 2866 | exato | 770 | exato | 756 | exato | Rust |
| Encode WebP Lossy [illustration.pam] | 33.20 [33.15-33.38] | 12.26 [12.22-12.29] | 5.62 [5.60-5.64] | 5.58 [5.53-5.61] | 11864 | 31.75 dB | 9386 | 31.68 dB | 9348 | 31.64 dB | 9348 | 31.64 dB | Empate |
| Encode WebP Lossless [illustration.pam] | 61.83 [61.30-63.26] | 0.79 [0.78-0.80] | 9.01 [8.98-9.04] | 9.53 [9.50-9.56] | 2584 | exato | 12226 | exato | 1992 | exato | 2012 | exato | Rust |
| Encode WebP Lossy [alpha.pam] | 44.48 [44.19-44.79] | 11.77 [11.71-11.80] | 28.94 [28.88-28.97] | 29.72 [29.65-29.81] | 18670 | 30.68 dB | 9276 | 30.86 dB | 8790 | 30.80 dB | 8740 | 30.80 dB | Rust |
| Encode WebP Lossless [alpha.pam] | 59.88 [59.49-60.38] | 0.79 [0.78-0.79] | 58.13 [58.07-58.28] | 64.06 [63.84-64.16] | 7922 | exato | 9910 | exato | 5616 | exato | 5564 | exato | Rust |
| Encode AVIF Lossy [photo.pam] | 50.92 [50.82-51.07] | 257.97 [257.57-258.78] | 29.89 [29.70-30.26] | 50.08 [49.71-50.39] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Encode AVIF Lossy [screenshot.pam] | 77.10 [76.82-77.58] | 270.53 [268.21-271.94] | 165.30 [164.58-165.75] | 99.83 [99.71-100.32] | 38247 | 33.06 dB | 27173 | 45.28 dB | 2529 | 33.48 dB | 2661 | 33.45 dB | Go |
| Encode JXL Lossy [photo.pam] | 43.22 [42.78-43.59] | 10.42 [10.40-10.44] | 5.11 [5.08-5.16] | 5.70 [5.67-5.74] | 11961 | 38.25 dB | 10765 | 39.41 dB | 10459 | 37.99 dB | 10828 | 38.30 dB | C++ |
| Encode JXL Lossless [photo.pam] | 179.54 [178.35-181.39] | 27.88 [27.47-28.06] | 18.55 [18.17-19.59] | 17.97 [17.07-18.73] | 139516 | exato | 171924 | exato | 141872 | exato | 141850 | exato | Empate |
| Encode JXL Lossy [screenshot.pam] | 64.83 [63.58-65.53] | 17.15 [16.84-17.32] | 7.64 [7.45-7.99] | 8.11 [8.05-8.44] | 30793 | 31.83 dB | 33987 | 31.85 dB | 31432 | 31.67 dB | 32023 | 31.77 dB | C++ |
| Encode JXL Lossless [screenshot.pam] | 137.81 [136.92-139.07] | 20.50 [20.14-21.08] | 15.99 [15.15-17.15] | 18.69 [18.50-18.83] | 4522 | exato | 6998 | exato | 11612 | exato | 5641 | exato | C++ |
| Decode PNG [photo.png] | 5.66 [5.62-5.80] | 1.71 [1.69-1.71] | 3.51 [3.48-3.53] | 3.82 [3.81-3.83] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | Rust |
| Decode JPEG [photo.jpg] | 3.20 [3.10-3.39] | 0.73 [0.73-0.74] | 0.65 [0.58-0.72] | 1.12 [1.11-1.13] | 786495 | 46.87 dB | 786495 | 55.53 dB | 786495 | exato | 786495 | exato | C++ |
| Decode WEBP [photo.webp] | 13.70 [13.56-13.93] | 2.35 [2.35-2.36] | 1.37 [1.37-1.39] | 1.83 [1.81-1.85] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | C++ |
| Decode AVIF [photo.avif] | 3.60 [3.50-3.72] | 9.36 [9.29-9.41] | 1.69 [1.64-1.71] | 2.18 [2.16-2.20] | 786495 | 53.91 dB | 786495 | 53.91 dB | 786495 | exato | 786495 | exato | C++ |
| Decode JXL [photo.jxl] | 8.04 [7.44-8.27] | 15.77 [15.63-15.94] | 4.27 [4.24-4.30] | 3.76 [3.67-3.84] | 786495 | 54.24 dB | 786495 | 54.23 dB | 786495 | 54.24 dB | 786495 | exato | Python |
| Transcode PNG -> WebP | 40.29 [39.91-40.77] | 17.37 [17.35-17.40] | 9.84 [9.82-9.88] | 10.08 [10.05-10.11] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | C++ |
| Transcode PNG -> AVIF | 57.57 [57.00-57.80] | 257.45 [257.02-258.65] | 32.57 [32.49-32.75] | 50.78 [50.19-52.24] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Transcode JPEG -> WebP | 38.61 [38.42-38.72] | 16.69 [16.65-16.74] | 7.22 [7.10-7.28] | 7.48 [7.40-7.55] | 12624 | 38.96 dB | 9842 | 39.70 dB | 9798 | 39.44 dB | 9798 | 39.44 dB | C++ |
| Transcode JXL -> PNG | 22.77 [22.39-22.95] | 71.47 [71.06-71.93] | 58.69 [58.65-58.74] | 79.80 [79.71-79.85] | 178784 | 54.24 dB | 175387 | 54.23 dB | 173244 | 54.24 dB | 227135 | exato | Go |

## ⚖️ Comparação a Qualidade Equivalente (AVIF e JXL lossy)

O mesmo `q` não dá a mesma qualidade nos dois engines (o gav1d grava AVIF 4:2:0 e o ravif 4:4:4; os mapeamentos de `q` são nativos de cada biblioteca). Alvo = PSNR do Go no `q` padrão; o Rust usa o menor `q` que alcança esse PSNR. Tamanho e tempo abaixo são medidos nesses `q`.

| Tarefa | Alvo (dB) | Go q | Rust q | PSNR Go | PSNR Rust | Go (bytes) | Rust (bytes) | Go/Rust | Go tempo (ms) | Rust tempo (ms) | 🥇 Vencedor | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Encode AVIF Lossy [photo.pam] | 41.48 | 75 | 46 | 41.482 | 41.734 | 10788 | 7371 | 1.46x | 50.93 [50.90-51.17] | 241.00 [240.13-242.74] | Go | **4.73x** |
| Encode AVIF Lossy [screenshot.pam] | 33.06 | 75 | 36 | 33.058 | 33.191 | 38247 | 12050 | 3.17x | 76.89 [76.44-77.14] | 126.42 [126.29-126.73] | Go | **1.64x** |
| Encode JXL Lossy [photo.pam] | 38.25 | 75 | 66 | 38.254 | 38.293 | 11961 | 9328 | 1.28x | 43.11 [42.80-43.43] | 10.48 [10.02-10.90] | Rust | **4.11x** |
| Encode JXL Lossy [screenshot.pam] | 31.83 | 75 | 71 | 31.833 | 31.906 | 30793 | 32453 | 0.95x | 65.75 [65.41-66.57] | 16.79 [16.75-16.87] | Rust | **3.92x** |
