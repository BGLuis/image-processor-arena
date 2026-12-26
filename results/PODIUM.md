# 🏆 Pódio da Arena: Go Puro × Rust Puro

**Modo de Execução**: `HTTP`  
**Tier de Execução**: `ACCELERATED`  
**Métrica primária**: codec (servidor, X-Arena-*-Ns)  
**Iterações por teste**: 10 medidas (+ 3 warmup); tempos como mediana [p25-p75]  
**Máquina**: INTEL(R) XEON(R) PLATINUM 8573C (4 CPUs lógicas), Linux-7.0.0-1020-azure-x86_64-with-glibc2.39  
**Data da Coleta**: 2026-12-26 11:21:07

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

**Razão geométrica Go/Rust (tempo): 2.46x** (Rust 2.46x mais rápido).

Vitórias em tempo de codec (empate estatístico quando os intervalos p25-p75 se sobrepõem):

- Go Puro: 7/34 (20.6%)
- Rust Puro: 27/34 (79.4%)
- Empates estatísticos: 0/34 (0.0%)

## 🧮 Por Operação

| Operação | Tarefas | Go | Rust | Empates | Razão geométrica Go/Rust | Leitura |
|---|---|---|---|---|---|---|
| analyze | 4 | 0 | 4 | 0 | 1.11x | Rust 1.11x mais rápido |
| encode | 21 | 3 | 18 | 0 | 3.85x | Rust 3.85x mais rápido |
| decode | 5 | 2 | 3 | 0 | 1.83x | Rust 1.83x mais rápido |
| transcode | 4 | 2 | 2 | 0 | 0.76x | Go 1.31x mais rápido |
| total | 34 | 7 | 27 | 0 | 2.46x | Rust 2.46x mais rápido |

## 📊 Tabela Completa de Resultados

Parâmetros (arena.toml `[params]`): q=75, effort=4, mode padrão `lossy`. Go/Rust acima de 1 significa saída maior no Go; o tempo só é comparável junto do tamanho e da qualidade (PSNR RGB contra o original, decodificado pela referência; `exato` = idêntico bit a bit).

| Tarefa / Operação | Go codec (ms) | Go MP/s | Rust codec (ms) | Rust MP/s | Go parede cliente (ms) | Rust parede cliente (ms) | Go (bytes) | Rust (bytes) | Go/Rust | PSNR Go | PSNR Rust | 🥇 Vencedor (codec) | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 15.83 [15.50-16.56] | 16.56 | 14.16 [14.14-14.18] | 18.52 | 16.70 | 14.78 | 0 | 0 | - | - | - | Rust | **1.12x** |
| Analyze [screenshot.pam] | 15.44 [14.97-15.88] | 16.98 | 13.79 [13.77-13.83] | 19.01 | 16.40 | 14.34 | 0 | 0 | - | - | - | Rust | **1.12x** |
| Analyze [illustration.pam] | 15.35 [15.15-16.01] | 17.08 | 13.95 [13.90-14.05] | 18.79 | 16.50 | 14.50 | 0 | 0 | - | - | - | Rust | **1.10x** |
| Analyze [alpha.pam] | 15.85 [15.23-16.25] | 16.54 | 14.20 [14.18-14.28] | 18.46 | 17.11 | 14.91 | 0 | 0 | - | - | - | Rust | **1.12x** |
| Encode PNG [photo.pam] | 14.69 [14.62-14.88] | 17.84 | 59.68 [59.66-59.73] | 4.39 | 15.70 | 60.57 | 171296 | 167611 | 1.02x | exato | exato | Go | **4.06x** |
| Encode PNG [screenshot.pam] | 4.64 [4.49-4.80] | 56.46 | 1.72 [1.70-1.74] | 152.69 | 5.37 | 2.21 | 7687 | 3804 | 2.02x | exato | exato | Rust | **2.70x** |
| Encode PNG [illustration.pam] | 6.53 [6.49-6.69] | 40.17 | 2.16 [2.15-2.17] | 121.10 | 7.36 | 2.61 | 8910 | 5517 | 1.62x | exato | exato | Rust | **3.01x** |
| Encode PNG [alpha.pam] | 5.83 [5.79-6.10] | 44.97 | 3.80 [3.79-3.82] | 68.99 | 7.00 | 4.47 | 14825 | 10690 | 1.39x | exato | exato | Rust | **1.53x** |
| Encode JPEG [photo.pam] | 5.06 [5.00-5.37] | 51.77 | 1.72 [1.72-1.73] | 152.61 | 5.64 | 2.21 | 18501 | 18575 | 1.00x | 38.45 dB | 38.18 dB | Rust | **2.95x** |
| Encode JPEG [screenshot.pam] | 4.60 [4.56-4.65] | 56.96 | 1.96 [1.94-1.97] | 133.95 | 5.47 | 2.43 | 55900 | 56551 | 0.99x | 30.69 dB | 29.82 dB | Rust | **2.35x** |
| Encode JPEG [illustration.pam] | 3.61 [3.52-3.81] | 72.58 | 1.69 [1.69-1.70] | 155.00 | 4.31 | 2.14 | 16992 | 17470 | 0.97x | 31.19 dB | 31.01 dB | Rust | **2.14x** |
| Encode WebP Lossy [photo.pam] | 37.50 [37.32-37.70] | 6.99 | 17.09 [17.06-17.34] | 15.34 | 38.61 | 17.75 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **2.19x** |
| Encode WebP Lossless [photo.pam] | 79.07 [78.61-80.81] | 3.32 | 2.60 [2.58-2.62] | 100.67 | 79.91 | 3.14 | 146160 | 172622 | 0.85x | exato | exato | Rust | **30.36x** |
| Encode WebP Lossy [screenshot.pam] | 41.94 [41.79-42.11] | 6.25 | 17.21 [17.18-17.31] | 15.23 | 42.88 | 17.83 | 23106 | 15082 | 1.53x | 32.17 dB | 32.45 dB | Rust | **2.44x** |
| Encode WebP Lossless [screenshot.pam] | 65.85 [65.72-68.09] | 3.98 | 0.82 [0.80-0.82] | 320.37 | 66.58 | 1.23 | 1324 | 2866 | 0.46x | exato | exato | Rust | **80.47x** |
| Encode WebP Lossy [illustration.pam] | 35.52 [35.21-35.65] | 7.38 | 13.25 [13.23-13.27] | 19.78 | 36.41 | 13.80 | 11864 | 9386 | 1.26x | 31.75 dB | 31.68 dB | Rust | **2.68x** |
| Encode WebP Lossless [illustration.pam] | 67.53 [66.12-68.74] | 3.88 | 0.88 [0.88-0.89] | 296.90 | 68.42 | 1.37 | 2584 | 12226 | 0.21x | exato | exato | Rust | **76.48x** |
| Encode WebP Lossy [alpha.pam] | 45.37 [45.14-45.82] | 5.78 | 12.61 [12.60-12.79] | 20.79 | 46.28 | 13.30 | 18670 | 9276 | 2.01x | 30.68 dB | 30.86 dB | Rust | **3.60x** |
| Encode WebP Lossless [alpha.pam] | 64.71 [64.39-67.03] | 4.05 | 0.84 [0.83-0.85] | 312.30 | 65.67 | 1.39 | 7922 | 9910 | 0.80x | exato | exato | Rust | **77.09x** |
| Encode AVIF Lossy [photo.pam] | 55.50 [55.25-55.91] | 4.72 | 305.37 [303.87-306.05] | 0.86 | 56.66 | 306.33 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **5.50x** |
| Encode AVIF Lossy [screenshot.pam] | 83.34 [82.94-83.64] | 3.15 | 312.05 [310.58-313.53] | 0.84 | 84.76 | 312.99 | 38247 | 27173 | 1.41x | 33.06 dB | 45.28 dB | Go | **3.74x** |
| Encode JXL Lossy [photo.pam] | 46.54 [45.79-47.31] | 5.63 | 11.23 [11.16-11.32] | 23.34 | 48.14 | 11.84 | 11961 | 10765 | 1.11x | 38.25 dB | 39.41 dB | Rust | **4.14x** |
| Encode JXL Lossless [photo.pam] | 199.77 [196.18-206.34] | 1.31 | 24.72 [24.65-24.78] | 10.61 | 200.95 | 25.47 | 139516 | 171924 | 0.81x | exato | exato | Rust | **8.08x** |
| Encode JXL Lossy [screenshot.pam] | 69.87 [68.87-70.56] | 3.75 | 17.86 [17.82-19.43] | 14.68 | 71.57 | 18.65 | 30793 | 33987 | 0.91x | 31.83 dB | 31.85 dB | Rust | **3.91x** |
| Encode JXL Lossless [screenshot.pam] | 149.03 [147.22-150.29] | 1.76 | 16.27 [16.25-16.36] | 16.11 | 149.91 | 16.97 | 4522 | 6998 | 0.65x | exato | exato | Rust | **9.16x** |
| Decode PNG [photo.png] | 6.02 [5.95-6.07] | 43.58 | 1.79 [1.78-1.80] | 146.52 | 6.55 | 2.18 | 786495 | 786495 | 1.00x | exato | exato | Rust | **3.36x** |
| Decode JPEG [photo.jpg] | 3.88 [3.51-4.07] | 67.51 | 0.76 [0.74-0.77] | 346.66 | 4.35 | 1.04 | 786495 | 786495 | 1.00x | 46.87 dB | 55.53 dB | Rust | **5.13x** |
| Decode WEBP [photo.webp] | 14.55 [14.49-14.79] | 18.02 | 2.51 [2.50-2.52] | 104.60 | 15.26 | 2.84 | 786495 | 786495 | 1.00x | exato | exato | Rust | **5.81x** |
| Decode AVIF [photo.avif] | 4.05 [3.98-4.18] | 64.77 | 10.22 [10.14-10.28] | 25.65 | 4.48 | 10.74 | 786495 | 786495 | 1.00x | 53.91 dB | 53.91 dB | Go | **2.53x** |
| Decode JXL [photo.jxl] | 8.39 [8.00-8.78] | 31.25 | 16.32 [16.23-16.37] | 16.07 | 8.89 | 16.82 | 786495 | 786495 | 1.00x | 54.24 dB | 54.23 dB | Go | **1.95x** |
| Transcode PNG -> WebP | 43.78 [43.50-44.17] | 5.99 | 18.96 [18.93-19.04] | 13.83 | 44.48 | 19.40 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **2.31x** |
| Transcode PNG -> AVIF | 62.82 [62.23-62.95] | 4.17 | 304.57 [302.70-305.22] | 0.86 | 63.65 | 305.20 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **4.85x** |
| Transcode JPEG -> WebP | 42.33 [41.73-42.59] | 6.19 | 18.12 [18.09-18.13] | 14.47 | 42.84 | 18.53 | 12624 | 9842 | 1.28x | 38.96 dB | 39.70 dB | Rust | **2.34x** |
| Transcode JXL -> PNG | 23.27 [22.66-23.59] | 11.27 | 77.01 [76.91-77.11] | 3.40 | 23.74 | 77.62 | 178784 | 175387 | 1.02x | 54.24 dB | 54.23 dB | Go | **3.31x** |

## 🌐 Todos os Engines (Go, Rust, C++, Python)

Classificação sobre as 34 tarefas que todos completaram. Distância = média geométrica de (tempo do engine ÷ tempo do mais rápido na tarefa); 1.00x seria o mais rápido em todas.

| # | Engine | Distância ao mais rápido | Tarefas vencidas (sem empate) |
|---|---|---|---|
| 1 | C++ | 1.81x | 15/34 |
| 2 | Rust | 1.92x | 10/34 |
| 3 | Python | 3.65x | 3/34 |
| 4 | Go | 4.72x | 3/34 |

| Tarefa / Operação | Go (ms) | Rust (ms) | C++ (ms) | Python (ms) | Go (bytes) | PSNR Go | Rust (bytes) | PSNR Rust | C++ (bytes) | PSNR C++ | Python (bytes) | PSNR Python | 🥇 Mais rápido |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 15.83 [15.50-16.56] | 14.16 [14.14-14.18] | 13.25 [12.71-14.01] | 2050.49 [2043.22-2065.58] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [screenshot.pam] | 15.44 [14.97-15.88] | 13.79 [13.77-13.83] | 11.14 [10.55-11.84] | 2052.43 [2048.78-2057.20] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [illustration.pam] | 15.35 [15.15-16.01] | 13.95 [13.90-14.05] | 10.79 [10.65-11.07] | 2041.53 [2037.20-2043.61] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [alpha.pam] | 15.85 [15.23-16.25] | 14.20 [14.18-14.28] | 10.95 [10.85-11.09] | 1863.26 [1860.74-1874.91] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Encode PNG [photo.pam] | 14.69 [14.62-14.88] | 59.68 [59.66-59.73] | 57.53 [57.44-57.83] | 60.04 [60.00-60.08] | 171296 | exato | 167611 | exato | 165886 | exato | 165808 | exato | Go |
| Encode PNG [screenshot.pam] | 4.64 [4.49-4.80] | 1.72 [1.70-1.74] | 4.97 [4.94-5.00] | 4.54 [4.50-4.57] | 7687 | exato | 3804 | exato | 4008 | exato | 4008 | exato | Rust |
| Encode PNG [illustration.pam] | 6.53 [6.49-6.69] | 2.16 [2.15-2.17] | 5.50 [5.49-5.53] | 5.72 [5.69-5.76] | 8910 | exato | 5517 | exato | 6119 | exato | 6119 | exato | Rust |
| Encode PNG [alpha.pam] | 5.83 [5.79-6.10] | 3.80 [3.79-3.82] | 8.28 [8.27-8.31] | 7.46 [7.46-7.49] | 14825 | exato | 10690 | exato | 10674 | exato | 10661 | exato | Rust |
| Encode JPEG [photo.pam] | 5.06 [5.00-5.37] | 1.72 [1.72-1.73] | 0.54 [0.52-0.54] | 0.73 [0.73-0.73] | 18501 | 38.45 dB | 18575 | 38.18 dB | 18521 | 38.42 dB | 18521 | 38.46 dB | C++ |
| Encode JPEG [screenshot.pam] | 4.60 [4.56-4.65] | 1.96 [1.94-1.97] | 0.64 [0.63-0.65] | 0.86 [0.85-0.89] | 55900 | 30.69 dB | 56551 | 29.82 dB | 55977 | 30.68 dB | 56041 | 30.68 dB | C++ |
| Encode JPEG [illustration.pam] | 3.61 [3.52-3.81] | 1.69 [1.69-1.70] | 0.47 [0.45-0.48] | 0.69 [0.67-0.69] | 16992 | 31.19 dB | 17470 | 31.01 dB | 17019 | 31.20 dB | 17024 | 31.19 dB | C++ |
| Encode WebP Lossy [photo.pam] | 37.50 [37.32-37.70] | 17.09 [17.06-17.34] | 6.84 [6.83-6.86] | 6.80 [6.77-6.81] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | Python |
| Encode WebP Lossless [photo.pam] | 79.07 [78.61-80.81] | 2.60 [2.58-2.62] | 131.40 [131.31-131.86] | 142.90 [142.68-142.96] | 146160 | exato | 172622 | exato | 113884 | exato | 113474 | exato | Rust |
| Encode WebP Lossy [screenshot.pam] | 41.94 [41.79-42.11] | 17.21 [17.18-17.31] | 7.58 [7.55-7.60] | 7.59 [7.55-7.60] | 23106 | 32.17 dB | 15082 | 32.45 dB | 15660 | 32.34 dB | 15660 | 32.34 dB | Empate |
| Encode WebP Lossless [screenshot.pam] | 65.85 [65.72-68.09] | 0.82 [0.80-0.82] | 4.84 [4.79-4.94] | 5.42 [5.41-5.44] | 1324 | exato | 2866 | exato | 770 | exato | 756 | exato | Rust |
| Encode WebP Lossy [illustration.pam] | 35.52 [35.21-35.65] | 13.25 [13.23-13.27] | 6.05 [6.02-6.07] | 6.09 [6.07-6.11] | 11864 | 31.75 dB | 9386 | 31.68 dB | 9348 | 31.64 dB | 9348 | 31.64 dB | C++ |
| Encode WebP Lossless [illustration.pam] | 67.53 [66.12-68.74] | 0.88 [0.88-0.89] | 9.77 [9.73-9.81] | 10.35 [10.32-10.46] | 2584 | exato | 12226 | exato | 1992 | exato | 2012 | exato | Rust |
| Encode WebP Lossy [alpha.pam] | 45.37 [45.14-45.82] | 12.61 [12.60-12.79] | 30.66 [30.61-30.92] | 30.68 [30.63-30.76] | 18670 | 30.68 dB | 9276 | 30.86 dB | 8790 | 30.80 dB | 8740 | 30.80 dB | Rust |
| Encode WebP Lossless [alpha.pam] | 64.71 [64.39-67.03] | 0.84 [0.83-0.85] | 62.20 [62.12-62.28] | 66.82 [66.77-67.08] | 7922 | exato | 9910 | exato | 5616 | exato | 5564 | exato | Rust |
| Encode AVIF Lossy [photo.pam] | 55.50 [55.25-55.91] | 305.37 [303.87-306.05] | 31.95 [31.92-32.00] | 51.95 [51.77-52.19] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Encode AVIF Lossy [screenshot.pam] | 83.34 [82.94-83.64] | 312.05 [310.58-313.53] | 175.17 [174.82-176.55] | 107.23 [106.45-107.73] | 38247 | 33.06 dB | 27173 | 45.28 dB | 2529 | 33.48 dB | 2661 | 33.45 dB | Go |
| Encode JXL Lossy [photo.pam] | 46.54 [45.79-47.31] | 11.23 [11.16-11.32] | 5.61 [5.57-5.63] | 5.93 [5.91-5.95] | 11961 | 38.25 dB | 10765 | 39.41 dB | 10459 | 37.99 dB | 10828 | 38.30 dB | C++ |
| Encode JXL Lossless [photo.pam] | 199.77 [196.18-206.34] | 24.72 [24.65-24.78] | 19.35 [18.84-20.14] | 18.03 [17.94-18.35] | 139516 | exato | 171924 | exato | 141872 | exato | 141850 | exato | Python |
| Encode JXL Lossy [screenshot.pam] | 69.87 [68.87-70.56] | 17.86 [17.82-19.43] | 8.50 [8.41-9.19] | 9.59 [9.01-10.65] | 30793 | 31.83 dB | 33987 | 31.85 dB | 31432 | 31.67 dB | 32023 | 31.77 dB | Empate |
| Encode JXL Lossless [screenshot.pam] | 149.03 [147.22-150.29] | 16.27 [16.25-16.36] | 18.12 [16.59-19.44] | 20.56 [20.50-20.65] | 4522 | exato | 6998 | exato | 11612 | exato | 5641 | exato | Rust |
| Decode PNG [photo.png] | 6.02 [5.95-6.07] | 1.79 [1.78-1.80] | 3.80 [3.77-4.00] | 4.64 [4.20-5.03] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | Rust |
| Decode JPEG [photo.jpg] | 3.88 [3.51-4.07] | 0.76 [0.74-0.77] | 0.64 [0.63-0.67] | 0.91 [0.91-0.95] | 786495 | 46.87 dB | 786495 | 55.53 dB | 786495 | exato | 786495 | exato | C++ |
| Decode WEBP [photo.webp] | 14.55 [14.49-14.79] | 2.51 [2.50-2.52] | 1.55 [1.51-1.58] | 1.97 [1.97-2.01] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | C++ |
| Decode AVIF [photo.avif] | 4.05 [3.98-4.18] | 10.22 [10.14-10.28] | 1.95 [1.90-1.99] | 2.37 [2.32-2.39] | 786495 | 53.91 dB | 786495 | 53.91 dB | 786495 | exato | 786495 | exato | C++ |
| Decode JXL [photo.jxl] | 8.39 [8.00-8.78] | 16.32 [16.23-16.37] | 4.46 [4.40-4.51] | 3.91 [3.89-3.92] | 786495 | 54.24 dB | 786495 | 54.23 dB | 786495 | 54.24 dB | 786495 | exato | Python |
| Transcode PNG -> WebP | 43.78 [43.50-44.17] | 18.96 [18.93-19.04] | 10.70 [10.66-11.29] | 10.95 [10.91-10.98] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | Empate |
| Transcode PNG -> AVIF | 62.82 [62.23-62.95] | 304.57 [302.70-305.22] | 36.02 [35.95-36.73] | 56.31 [55.94-56.47] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Transcode JPEG -> WebP | 42.33 [41.73-42.59] | 18.12 [18.09-18.13] | 7.58 [7.56-7.59] | 7.80 [7.78-7.81] | 12624 | 38.96 dB | 9842 | 39.70 dB | 9798 | 39.44 dB | 9798 | 39.44 dB | C++ |
| Transcode JXL -> PNG | 23.27 [22.66-23.59] | 77.01 [76.91-77.11] | 63.70 [63.44-64.02] | 86.07 [85.84-86.21] | 178784 | 54.24 dB | 175387 | 54.23 dB | 173244 | 54.24 dB | 227135 | exato | Go |

## ⚖️ Comparação a Qualidade Equivalente (AVIF e JXL lossy)

O mesmo `q` não dá a mesma qualidade nos dois engines (o gav1d grava AVIF 4:2:0 e o ravif 4:4:4; os mapeamentos de `q` são nativos de cada biblioteca). Alvo = PSNR do Go no `q` padrão; o Rust usa o menor `q` que alcança esse PSNR. Tamanho e tempo abaixo são medidos nesses `q`.

| Tarefa | Alvo (dB) | Go q | Rust q | PSNR Go | PSNR Rust | Go (bytes) | Rust (bytes) | Go/Rust | Go tempo (ms) | Rust tempo (ms) | 🥇 Vencedor | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Encode AVIF Lossy [photo.pam] | 41.48 | 75 | 46 | 41.482 | 41.734 | 10788 | 7371 | 1.46x | 55.40 [55.15-55.60] | 281.22 [279.28-284.42] | Go | **5.08x** |
| Encode AVIF Lossy [screenshot.pam] | 33.06 | 75 | 36 | 33.058 | 33.191 | 38247 | 12050 | 3.17x | 83.57 [83.12-83.63] | 150.37 [150.26-150.67] | Go | **1.80x** |
| Encode JXL Lossy [photo.pam] | 38.25 | 75 | 66 | 38.254 | 38.293 | 11961 | 9328 | 1.28x | 45.32 [44.52-46.64] | 10.46 [10.46-10.48] | Rust | **4.33x** |
| Encode JXL Lossy [screenshot.pam] | 31.83 | 75 | 71 | 31.833 | 31.906 | 30793 | 32453 | 0.95x | 69.88 [69.39-70.84] | 17.59 [17.57-17.64] | Rust | **3.97x** |
