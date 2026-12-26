# 🏆 Pódio da Arena: Go Puro × Rust Puro

**Modo de Execução**: `HTTP`  
**Tier de Execução**: `ACCELERATED`  
**Métrica primária**: codec (servidor, X-Arena-*-Ns)  
**Iterações por teste**: 5 medidas (+ 1 warmup); tempos como mediana [p25-p75]  
**Máquina**: AMD EPYC 9V74 80-Core Processor (4 CPUs lógicas), Linux-7.0.0-1020-azure-x86_64-with-glibc2.39  
**Data da Coleta**: 2026-12-26 10:50:07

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

**Razão geométrica Go/Rust (tempo): 2.18x** (Rust 2.18x mais rápido).

Vitórias em tempo de codec (empate estatístico quando os intervalos p25-p75 se sobrepõem):

- Go Puro: 7/34 (20.6%)
- Rust Puro: 27/34 (79.4%)
- Empates estatísticos: 0/34 (0.0%)

## 🧮 Por Operação

| Operação | Tarefas | Go | Rust | Empates | Razão geométrica Go/Rust | Leitura |
|---|---|---|---|---|---|---|
| analyze | 4 | 0 | 4 | 0 | 1.19x | Rust 1.19x mais rápido |
| encode | 21 | 3 | 18 | 0 | 3.52x | Rust 3.52x mais rápido |
| decode | 5 | 2 | 3 | 0 | 1.39x | Rust 1.39x mais rápido |
| transcode | 4 | 2 | 2 | 0 | 0.56x | Go 1.80x mais rápido |
| total | 34 | 7 | 27 | 0 | 2.18x | Rust 2.18x mais rápido |

## 📊 Tabela Completa de Resultados

Parâmetros (arena.toml `[params]`): q=75, effort=4, mode padrão `lossy`. Go/Rust acima de 1 significa saída maior no Go; o tempo só é comparável junto do tamanho e da qualidade (PSNR RGB contra o original, decodificado pela referência; `exato` = idêntico bit a bit).

| Tarefa / Operação | Go codec (ms) | Go MP/s | Rust codec (ms) | Rust MP/s | Go parede cliente (ms) | Rust parede cliente (ms) | Go (bytes) | Rust (bytes) | Go/Rust | PSNR Go | PSNR Rust | 🥇 Vencedor (codec) | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 16.95 [16.62-17.91] | 15.47 | 15.51 [15.48-15.52] | 16.90 | 17.55 | 16.28 | 0 | 0 | - | - | - | Rust | **1.09x** |
| Analyze [screenshot.pam] | 16.44 [15.13-16.77] | 15.94 | 13.29 [13.23-13.82] | 19.73 | 17.34 | 13.82 | 0 | 0 | - | - | - | Rust | **1.24x** |
| Analyze [illustration.pam] | 15.63 [15.19-15.80] | 16.77 | 13.00 [12.96-13.06] | 20.16 | 16.39 | 13.52 | 0 | 0 | - | - | - | Rust | **1.20x** |
| Analyze [alpha.pam] | 16.26 [15.97-16.31] | 16.12 | 13.16 [13.15-13.17] | 19.92 | 17.06 | 14.18 | 0 | 0 | - | - | - | Rust | **1.24x** |
| Encode PNG [photo.pam] | 13.80 [13.50-13.97] | 18.99 | 60.58 [60.56-60.62] | 4.33 | 14.99 | 61.27 | 171296 | 167611 | 1.02x | exato | exato | Go | **4.39x** |
| Encode PNG [screenshot.pam] | 5.03 [4.97-5.03] | 52.11 | 2.01 [2.00-2.01] | 130.73 | 5.93 | 2.41 | 7687 | 3804 | 2.02x | exato | exato | Rust | **2.51x** |
| Encode PNG [illustration.pam] | 6.55 [6.39-6.87] | 40.05 | 2.46 [2.45-2.46] | 106.71 | 7.57 | 2.85 | 8910 | 5517 | 1.62x | exato | exato | Rust | **2.66x** |
| Encode PNG [alpha.pam] | 6.29 [6.03-6.44] | 41.65 | 3.96 [3.96-3.97] | 66.26 | 7.72 | 4.45 | 14825 | 10690 | 1.39x | exato | exato | Rust | **1.59x** |
| Encode JPEG [photo.pam] | 5.25 [5.08-5.30] | 49.90 | 2.11 [2.10-2.12] | 124.41 | 6.04 | 2.54 | 18501 | 18575 | 1.00x | 38.45 dB | 38.18 dB | Rust | **2.49x** |
| Encode JPEG [screenshot.pam] | 4.94 [4.89-5.01] | 53.09 | 2.31 [2.30-2.31] | 113.69 | 5.63 | 2.66 | 55900 | 56551 | 0.99x | 30.69 dB | 29.82 dB | Rust | **2.14x** |
| Encode JPEG [illustration.pam] | 4.21 [4.14-4.21] | 62.29 | 2.08 [2.07-2.08] | 126.30 | 4.98 | 2.46 | 16992 | 17470 | 0.97x | 31.19 dB | 31.01 dB | Rust | **2.03x** |
| Encode WebP Lossy [photo.pam] | 17.53 [17.38-17.55] | 14.95 | 15.61 [15.60-15.61] | 16.79 | 18.39 | 16.09 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **1.12x** |
| Encode WebP Lossless [photo.pam] | 89.53 [87.49-89.87] | 2.93 | 2.21 [2.20-2.21] | 118.52 | 90.58 | 2.64 | 146160 | 172622 | 0.85x | exato | exato | Rust | **40.48x** |
| Encode WebP Lossy [screenshot.pam] | 20.54 [20.30-21.12] | 12.77 | 15.69 [15.69-15.79] | 16.71 | 21.42 | 16.23 | 23106 | 15082 | 1.53x | 32.17 dB | 32.45 dB | Rust | **1.31x** |
| Encode WebP Lossless [screenshot.pam] | 76.68 [76.29-79.24] | 3.42 | 0.77 [0.77-0.78] | 339.05 | 77.33 | 1.25 | 1324 | 2866 | 0.46x | exato | exato | Rust | **99.18x** |
| Encode WebP Lossy [illustration.pam] | 15.04 [14.87-15.15] | 17.43 | 12.06 [12.06-12.06] | 21.73 | 15.81 | 12.54 | 11864 | 9386 | 1.26x | 31.75 dB | 31.68 dB | Rust | **1.25x** |
| Encode WebP Lossless [illustration.pam] | 77.09 [75.12-77.26] | 3.40 | 0.82 [0.82-0.82] | 318.31 | 77.72 | 1.23 | 2584 | 12226 | 0.21x | exato | exato | Rust | **93.61x** |
| Encode WebP Lossy [alpha.pam] | 26.28 [26.15-26.52] | 9.98 | 11.50 [11.50-11.52] | 22.79 | 27.47 | 12.05 | 18670 | 9276 | 2.01x | 30.68 dB | 30.86 dB | Rust | **2.28x** |
| Encode WebP Lossless [alpha.pam] | 73.44 [73.24-76.64] | 3.57 | 0.73 [0.73-0.74] | 358.49 | 74.19 | 1.20 | 7922 | 9910 | 0.80x | exato | exato | Rust | **100.44x** |
| Encode AVIF Lossy [photo.pam] | 53.34 [52.99-54.05] | 4.91 | 270.80 [269.26-271.38] | 0.97 | 54.30 | 271.63 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **5.08x** |
| Encode AVIF Lossy [screenshot.pam] | 76.05 [75.82-76.21] | 3.45 | 278.84 [277.88-279.36] | 0.94 | 76.96 | 279.72 | 38247 | 27173 | 1.41x | 33.06 dB | 45.28 dB | Go | **3.67x** |
| Encode JXL Lossy [photo.pam] | 46.95 [46.86-47.73] | 5.58 | 10.53 [10.52-10.60] | 24.91 | 47.81 | 11.04 | 11961 | 10765 | 1.11x | 38.25 dB | 39.41 dB | Rust | **4.46x** |
| Encode JXL Lossless [photo.pam] | 204.56 [202.74-205.57] | 1.28 | 22.71 [22.64-22.73] | 11.54 | 205.22 | 23.31 | 139516 | 171924 | 0.81x | exato | exato | Rust | **9.01x** |
| Encode JXL Lossy [screenshot.pam] | 73.74 [73.19-75.53] | 3.55 | 16.71 [16.60-16.71] | 15.69 | 74.47 | 17.25 | 30793 | 33987 | 0.91x | 31.83 dB | 31.85 dB | Rust | **4.41x** |
| Encode JXL Lossless [screenshot.pam] | 154.07 [151.84-155.53] | 1.70 | 20.03 [20.00-20.05] | 13.09 | 154.78 | 20.60 | 4522 | 6998 | 0.65x | exato | exato | Rust | **7.69x** |
| Decode PNG [photo.png] | 5.61 [5.41-5.81] | 46.73 | 1.57 [1.56-1.58] | 166.92 | 6.03 | 1.95 | 786495 | 786495 | 1.00x | exato | exato | Rust | **3.57x** |
| Decode JPEG [photo.jpg] | 3.85 [3.67-4.04] | 68.04 | 0.58 [0.58-0.60] | 453.92 | 4.42 | 0.86 | 786495 | 786495 | 1.00x | 46.87 dB | 55.53 dB | Rust | **6.67x** |
| Decode WEBP [photo.webp] | 2.82 [2.76-3.12] | 93.03 | 2.49 [2.46-2.50] | 105.29 | 3.14 | 2.79 | 786495 | 786495 | 1.00x | exato | exato | Rust | **1.13x** |
| Decode AVIF [photo.avif] | 3.23 [3.13-3.24] | 81.25 | 8.37 [8.34-8.45] | 31.31 | 3.64 | 8.74 | 786495 | 786495 | 1.00x | 53.91 dB | 53.91 dB | Go | **2.60x** |
| Decode JXL [photo.jxl] | 7.38 [7.36-7.79] | 35.53 | 14.74 [14.69-14.78] | 17.78 | 8.14 | 15.11 | 786495 | 786495 | 1.00x | 54.24 dB | 54.23 dB | Go | **2.00x** |
| Transcode PNG -> WebP | 22.35 [22.29-22.57] | 11.73 | 17.18 [17.17-17.29] | 15.26 | 22.81 | 17.57 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **1.30x** |
| Transcode PNG -> AVIF | 58.48 [58.40-58.63] | 4.48 | 269.36 [268.50-270.07] | 0.97 | 58.97 | 269.92 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **4.61x** |
| Transcode JPEG -> WebP | 21.42 [21.13-21.46] | 12.24 | 16.45 [16.44-16.45] | 15.94 | 21.77 | 16.78 | 12624 | 9842 | 1.28x | 38.96 dB | 39.70 dB | Rust | **1.30x** |
| Transcode JXL -> PNG | 19.66 [19.51-20.69] | 13.34 | 75.48 [75.26-75.64] | 3.47 | 20.03 | 76.01 | 178784 | 175387 | 1.02x | 54.24 dB | 54.23 dB | Go | **3.84x** |

## 🌐 Todos os Engines (Go, Rust, C++, Python)

Classificação sobre as 34 tarefas que todos completaram. Distância = média geométrica de (tempo do engine ÷ tempo do mais rápido na tarefa); 1.00x seria o mais rápido em todas.

| # | Engine | Distância ao mais rápido | Tarefas vencidas (sem empate) |
|---|---|---|---|
| 1 | C++ | 1.82x | 14/34 |
| 2 | Rust | 1.97x | 9/34 |
| 3 | Python | 3.44x | 6/34 |
| 4 | Go | 4.28x | 3/34 |

| Tarefa / Operação | Go (ms) | Rust (ms) | C++ (ms) | Python (ms) | Go (bytes) | PSNR Go | Rust (bytes) | PSNR Rust | C++ (bytes) | PSNR C++ | Python (bytes) | PSNR Python | 🥇 Mais rápido |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 16.95 [16.62-17.91] | 15.51 [15.48-15.52] | 14.79 [14.44-14.87] | 2265.08 [2260.35-2277.72] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [screenshot.pam] | 16.44 [15.13-16.77] | 13.29 [13.23-13.82] | 10.54 [10.45-11.17] | 2278.21 [2270.84-2279.25] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [illustration.pam] | 15.63 [15.19-15.80] | 13.00 [12.96-13.06] | 10.34 [10.33-10.38] | 2269.61 [2267.09-2290.20] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [alpha.pam] | 16.26 [15.97-16.31] | 13.16 [13.15-13.17] | 10.57 [10.51-10.73] | 2040.96 [2033.24-2045.49] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Encode PNG [photo.pam] | 13.80 [13.50-13.97] | 60.58 [60.56-60.62] | 58.17 [57.54-58.32] | 59.09 [58.98-60.02] | 171296 | exato | 167611 | exato | 165886 | exato | 165808 | exato | Go |
| Encode PNG [screenshot.pam] | 5.03 [4.97-5.03] | 2.01 [2.00-2.01] | 5.53 [5.51-5.54] | 4.54 [4.51-4.55] | 7687 | exato | 3804 | exato | 4008 | exato | 4008 | exato | Rust |
| Encode PNG [illustration.pam] | 6.55 [6.39-6.87] | 2.46 [2.45-2.46] | 6.08 [6.07-6.09] | 5.72 [5.70-5.72] | 8910 | exato | 5517 | exato | 6119 | exato | 6119 | exato | Rust |
| Encode PNG [alpha.pam] | 6.29 [6.03-6.44] | 3.96 [3.96-3.97] | 9.00 [8.95-9.05] | 7.37 [7.37-7.38] | 14825 | exato | 10690 | exato | 10674 | exato | 10661 | exato | Rust |
| Encode JPEG [photo.pam] | 5.25 [5.08-5.30] | 2.11 [2.10-2.12] | 0.51 [0.50-0.53] | 0.64 [0.64-0.66] | 18501 | 38.45 dB | 18575 | 38.18 dB | 18521 | 38.42 dB | 18521 | 38.46 dB | C++ |
| Encode JPEG [screenshot.pam] | 4.94 [4.89-5.01] | 2.31 [2.30-2.31] | 0.63 [0.63-0.63] | 0.74 [0.74-0.75] | 55900 | 30.69 dB | 56551 | 29.82 dB | 55977 | 30.68 dB | 56041 | 30.68 dB | C++ |
| Encode JPEG [illustration.pam] | 4.21 [4.14-4.21] | 2.08 [2.07-2.08] | 0.48 [0.47-0.49] | 0.60 [0.59-0.61] | 16992 | 31.19 dB | 17470 | 31.01 dB | 17019 | 31.20 dB | 17024 | 31.19 dB | C++ |
| Encode WebP Lossy [photo.pam] | 17.53 [17.38-17.55] | 15.61 [15.60-15.61] | 6.55 [6.53-6.55] | 6.20 [6.19-6.23] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | Python |
| Encode WebP Lossless [photo.pam] | 89.53 [87.49-89.87] | 2.21 [2.20-2.21] | 128.45 [128.10-129.24] | 136.26 [136.21-137.13] | 146160 | exato | 172622 | exato | 113884 | exato | 113474 | exato | Rust |
| Encode WebP Lossy [screenshot.pam] | 20.54 [20.30-21.12] | 15.69 [15.69-15.79] | 7.08 [7.05-7.10] | 6.91 [6.90-6.96] | 23106 | 32.17 dB | 15082 | 32.45 dB | 15660 | 32.34 dB | 15660 | 32.34 dB | Python |
| Encode WebP Lossless [screenshot.pam] | 76.68 [76.29-79.24] | 0.77 [0.77-0.78] | 4.68 [4.60-5.41] | 5.04 [5.02-5.05] | 1324 | exato | 2866 | exato | 770 | exato | 756 | exato | Rust |
| Encode WebP Lossy [illustration.pam] | 15.04 [14.87-15.15] | 12.06 [12.06-12.06] | 5.39 [5.37-5.40] | 5.42 [5.41-5.43] | 11864 | 31.75 dB | 9386 | 31.68 dB | 9348 | 31.64 dB | 9348 | 31.64 dB | C++ |
| Encode WebP Lossless [illustration.pam] | 77.09 [75.12-77.26] | 0.82 [0.82-0.82] | 9.43 [9.42-9.44] | 9.82 [9.81-9.84] | 2584 | exato | 12226 | exato | 1992 | exato | 2012 | exato | Rust |
| Encode WebP Lossy [alpha.pam] | 26.28 [26.15-26.52] | 11.50 [11.50-11.52] | 22.79 [22.76-22.88] | 22.84 [22.83-22.89] | 18670 | 30.68 dB | 9276 | 30.86 dB | 8790 | 30.80 dB | 8740 | 30.80 dB | Rust |
| Encode WebP Lossless [alpha.pam] | 73.44 [73.24-76.64] | 0.73 [0.73-0.74] | 43.20 [41.04-43.23] | 45.66 [45.62-45.66] | 7922 | exato | 9910 | exato | 5616 | exato | 5564 | exato | Rust |
| Encode AVIF Lossy [photo.pam] | 53.34 [52.99-54.05] | 270.80 [269.26-271.38] | 30.61 [30.60-30.74] | 34.83 [34.79-34.92] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Encode AVIF Lossy [screenshot.pam] | 76.05 [75.82-76.21] | 278.84 [277.88-279.36] | 192.38 [179.93-193.30] | 79.50 [76.50-79.81] | 38247 | 33.06 dB | 27173 | 45.28 dB | 2529 | 33.48 dB | 2661 | 33.45 dB | Go |
| Encode JXL Lossy [photo.pam] | 46.95 [46.86-47.73] | 10.53 [10.52-10.60] | 4.99 [4.97-5.02] | 5.18 [5.11-5.22] | 11961 | 38.25 dB | 10765 | 39.41 dB | 10459 | 37.99 dB | 10828 | 38.30 dB | C++ |
| Encode JXL Lossless [photo.pam] | 204.56 [202.74-205.57] | 22.71 [22.64-22.73] | 18.34 [18.08-18.39] | 16.98 [16.75-17.37] | 139516 | exato | 171924 | exato | 141872 | exato | 141850 | exato | Python |
| Encode JXL Lossy [screenshot.pam] | 73.74 [73.19-75.53] | 16.71 [16.60-16.71] | 7.20 [7.15-7.25] | 7.55 [7.45-7.56] | 30793 | 31.83 dB | 33987 | 31.85 dB | 31432 | 31.67 dB | 32023 | 31.77 dB | C++ |
| Encode JXL Lossless [screenshot.pam] | 154.07 [151.84-155.53] | 20.03 [20.00-20.05] | 17.17 [16.63-17.62] | 17.59 [17.35-17.62] | 4522 | exato | 6998 | exato | 11612 | exato | 5641 | exato | Empate |
| Decode PNG [photo.png] | 5.61 [5.41-5.81] | 1.57 [1.56-1.58] | 3.11 [3.08-3.11] | 3.31 [3.31-3.33] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | Rust |
| Decode JPEG [photo.jpg] | 3.85 [3.67-4.04] | 0.58 [0.58-0.60] | 0.57 [0.54-0.58] | 0.75 [0.75-0.77] | 786495 | 46.87 dB | 786495 | 55.53 dB | 786495 | exato | 786495 | exato | Empate |
| Decode WEBP [photo.webp] | 2.82 [2.76-3.12] | 2.49 [2.46-2.50] | 1.33 [1.28-1.33] | 1.55 [1.54-1.55] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | C++ |
| Decode AVIF [photo.avif] | 3.23 [3.13-3.24] | 8.37 [8.34-8.45] | 1.54 [1.50-1.61] | 1.89 [1.89-1.91] | 786495 | 53.91 dB | 786495 | 53.91 dB | 786495 | exato | 786495 | exato | C++ |
| Decode JXL [photo.jxl] | 7.38 [7.36-7.79] | 14.74 [14.69-14.78] | 4.50 [4.46-4.52] | 3.63 [3.59-3.63] | 786495 | 54.24 dB | 786495 | 54.23 dB | 786495 | 54.24 dB | 786495 | exato | Python |
| Transcode PNG -> WebP | 22.35 [22.29-22.57] | 17.18 [17.17-17.29] | 9.60 [9.59-9.64] | 9.58 [9.55-9.58] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | Python |
| Transcode PNG -> AVIF | 58.48 [58.40-58.63] | 269.36 [268.50-270.07] | 33.91 [33.81-33.93] | 38.13 [38.08-38.17] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Transcode JPEG -> WebP | 21.42 [21.13-21.46] | 16.45 [16.44-16.45] | 7.18 [7.17-7.18] | 7.07 [7.06-7.09] | 12624 | 38.96 dB | 9842 | 39.70 dB | 9798 | 39.44 dB | 9798 | 39.44 dB | Python |
| Transcode JXL -> PNG | 19.66 [19.51-20.69] | 75.48 [75.26-75.64] | 63.63 [63.54-63.73] | 87.02 [86.96-87.78] | 178784 | 54.24 dB | 175387 | 54.23 dB | 173244 | 54.24 dB | 227136 | exato | Go |

## ⚖️ Comparação a Qualidade Equivalente (AVIF e JXL lossy)

O mesmo `q` não dá a mesma qualidade nos dois engines (o gav1d grava AVIF 4:2:0 e o ravif 4:4:4; os mapeamentos de `q` são nativos de cada biblioteca). Alvo = PSNR do Go no `q` padrão; o Rust usa o menor `q` que alcança esse PSNR. Tamanho e tempo abaixo são medidos nesses `q`.

| Tarefa | Alvo (dB) | Go q | Rust q | PSNR Go | PSNR Rust | Go (bytes) | Rust (bytes) | Go/Rust | Go tempo (ms) | Rust tempo (ms) | 🥇 Vencedor | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Encode AVIF Lossy [photo.pam] | 41.48 | 75 | 46 | 41.482 | 41.734 | 10788 | 7371 | 1.46x | 53.09 [53.06-53.10] | 247.80 [247.68-250.22] | Go | **4.67x** |
| Encode AVIF Lossy [screenshot.pam] | 33.06 | 75 | 36 | 33.058 | 33.191 | 38247 | 12050 | 3.17x | 75.64 [75.53-75.85] | 138.99 [138.90-139.01] | Go | **1.84x** |
| Encode JXL Lossy [photo.pam] | 38.25 | 75 | 66 | 38.254 | 38.293 | 11961 | 9328 | 1.28x | 47.75 [46.65-47.78] | 9.86 [9.83-9.87] | Rust | **4.84x** |
| Encode JXL Lossy [screenshot.pam] | 31.83 | 75 | 71 | 31.833 | 31.906 | 30793 | 32453 | 0.95x | 73.87 [72.64-74.48] | 16.56 [16.54-16.61] | Rust | **4.46x** |
