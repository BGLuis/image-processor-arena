# 🏆 Pódio da Arena: Go Puro × Rust Puro

**Modo de Execução**: `HTTP`  
**Tier de Execução**: `ACCELERATED`  
**Métrica primária**: codec (servidor, X-Arena-*-Ns)  
**Iterações por teste**: 10 medidas (+ 3 warmup); tempos como mediana [p25-p75]  
**Máquina**: Intel(R) Xeon(R) 6975P-C (4 CPUs lógicas), Linux-7.0.0-1018-aws-x86_64-with-glibc2.39  
**Data da Coleta**: 2026-12-26 13:31:00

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

**Razão geométrica Go/Rust (tempo): 2.45x** (Rust 2.45x mais rápido).

Vitórias em tempo de codec (empate estatístico quando os intervalos p25-p75 se sobrepõem):

- Go Puro: 7/34 (20.6%)
- Rust Puro: 27/34 (79.4%)
- Empates estatísticos: 0/34 (0.0%)

## 🧮 Por Operação

| Operação | Tarefas | Go | Rust | Empates | Razão geométrica Go/Rust | Leitura |
|---|---|---|---|---|---|---|
| analyze | 4 | 0 | 4 | 0 | 1.10x | Rust 1.10x mais rápido |
| encode | 21 | 3 | 18 | 0 | 3.83x | Rust 3.83x mais rápido |
| decode | 5 | 2 | 3 | 0 | 1.75x | Rust 1.75x mais rápido |
| transcode | 4 | 2 | 2 | 0 | 0.80x | Go 1.25x mais rápido |
| total | 34 | 7 | 27 | 0 | 2.45x | Rust 2.45x mais rápido |

## 📊 Tabela Completa de Resultados

Parâmetros (arena.toml `[params]`): q=75, effort=4, mode padrão `lossy`. Go/Rust acima de 1 significa saída maior no Go; o tempo só é comparável junto do tamanho e da qualidade (PSNR RGB contra o original, decodificado pela referência; `exato` = idêntico bit a bit).

| Tarefa / Operação | Go codec (ms) | Go MP/s | Rust codec (ms) | Rust MP/s | Go parede cliente (ms) | Rust parede cliente (ms) | Go (bytes) | Rust (bytes) | Go/Rust | PSNR Go | PSNR Rust | 🥇 Vencedor (codec) | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 14.71 [14.66-15.67] | 17.82 | 13.20 [13.15-13.27] | 19.86 | 15.55 | 14.17 | 0 | 0 | - | - | - | Rust | **1.11x** |
| Analyze [screenshot.pam] | 14.25 [14.10-14.67] | 18.39 | 12.79 [12.76-12.85] | 20.50 | 15.27 | 13.50 | 0 | 0 | - | - | - | Rust | **1.11x** |
| Analyze [illustration.pam] | 14.00 [13.81-14.47] | 18.73 | 12.92 [12.79-13.06] | 20.28 | 15.05 | 13.79 | 0 | 0 | - | - | - | Rust | **1.08x** |
| Analyze [alpha.pam] | 14.23 [14.17-14.48] | 18.42 | 13.21 [13.19-13.23] | 19.85 | 15.60 | 14.31 | 0 | 0 | - | - | - | Rust | **1.08x** |
| Encode PNG [photo.pam] | 13.53 [13.36-13.57] | 19.37 | 54.25 [54.21-54.35] | 4.83 | 14.86 | 55.34 | 171296 | 167611 | 1.02x | exato | exato | Go | **4.01x** |
| Encode PNG [screenshot.pam] | 4.53 [4.39-4.57] | 57.92 | 1.63 [1.62-1.63] | 161.30 | 5.15 | 2.17 | 7687 | 3804 | 2.02x | exato | exato | Rust | **2.78x** |
| Encode PNG [illustration.pam] | 6.07 [6.00-6.24] | 43.22 | 2.07 [2.05-2.09] | 126.73 | 7.13 | 2.66 | 8910 | 5517 | 1.62x | exato | exato | Rust | **2.93x** |
| Encode PNG [alpha.pam] | 5.69 [5.61-5.76] | 46.06 | 3.52 [3.51-3.53] | 74.55 | 6.63 | 4.30 | 14825 | 10690 | 1.39x | exato | exato | Rust | **1.62x** |
| Encode JPEG [photo.pam] | 4.76 [4.74-4.91] | 55.05 | 1.67 [1.67-1.68] | 157.14 | 5.50 | 2.10 | 18501 | 18575 | 1.00x | 38.45 dB | 38.18 dB | Rust | **2.85x** |
| Encode JPEG [screenshot.pam] | 4.40 [4.30-4.52] | 59.56 | 1.87 [1.85-1.88] | 139.83 | 5.05 | 2.45 | 55900 | 56551 | 0.99x | 30.69 dB | 29.82 dB | Rust | **2.35x** |
| Encode JPEG [illustration.pam] | 3.55 [3.50-3.56] | 73.93 | 1.64 [1.62-1.65] | 159.58 | 4.05 | 2.19 | 16992 | 17470 | 0.97x | 31.19 dB | 31.01 dB | Rust | **2.16x** |
| Encode WebP Lossy [photo.pam] | 34.39 [34.32-34.51] | 7.62 | 15.50 [15.48-15.51] | 16.92 | 35.47 | 16.54 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **2.22x** |
| Encode WebP Lossless [photo.pam] | 72.23 [71.97-72.45] | 3.63 | 2.37 [2.36-2.38] | 110.79 | 73.37 | 3.04 | 146160 | 172622 | 0.85x | exato | exato | Rust | **30.53x** |
| Encode WebP Lossy [screenshot.pam] | 38.36 [38.22-38.46] | 6.83 | 15.60 [15.59-15.61] | 16.81 | 39.86 | 16.55 | 23106 | 15082 | 1.53x | 32.17 dB | 32.45 dB | Rust | **2.46x** |
| Encode WebP Lossless [screenshot.pam] | 60.98 [60.71-61.62] | 4.30 | 0.75 [0.75-0.76] | 349.02 | 61.99 | 1.31 | 1324 | 2866 | 0.46x | exato | exato | Rust | **81.20x** |
| Encode WebP Lossy [illustration.pam] | 32.75 [32.44-32.84] | 8.00 | 12.04 [12.03-12.05] | 21.78 | 33.88 | 12.99 | 11864 | 9386 | 1.26x | 31.75 dB | 31.68 dB | Rust | **2.72x** |
| Encode WebP Lossless [illustration.pam] | 60.75 [60.63-61.09] | 4.32 | 0.78 [0.78-0.79] | 334.06 | 61.89 | 1.23 | 2584 | 12226 | 0.21x | exato | exato | Rust | **77.41x** |
| Encode WebP Lossy [alpha.pam] | 43.77 [43.35-44.45] | 5.99 | 11.60 [11.59-11.65] | 22.60 | 45.09 | 12.68 | 18670 | 9276 | 2.01x | 30.68 dB | 30.86 dB | Rust | **3.77x** |
| Encode WebP Lossless [alpha.pam] | 59.24 [59.05-59.52] | 4.43 | 0.78 [0.78-0.79] | 335.72 | 60.50 | 1.44 | 7922 | 9910 | 0.80x | exato | exato | Rust | **75.86x** |
| Encode AVIF Lossy [photo.pam] | 51.85 [51.42-51.99] | 5.06 | 258.09 [257.31-260.51] | 1.02 | 53.32 | 259.34 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **4.98x** |
| Encode AVIF Lossy [screenshot.pam] | 77.79 [77.20-77.91] | 3.37 | 266.68 [266.38-266.86] | 0.98 | 79.04 | 267.81 | 38247 | 27173 | 1.41x | 33.06 dB | 45.28 dB | Go | **3.43x** |
| Encode JXL Lossy [photo.pam] | 42.83 [42.66-43.35] | 6.12 | 10.70 [10.56-11.27] | 24.50 | 44.11 | 11.82 | 11961 | 10765 | 1.11x | 38.25 dB | 39.41 dB | Rust | **4.00x** |
| Encode JXL Lossless [photo.pam] | 177.52 [176.57-177.97] | 1.48 | 23.89 [23.53-24.01] | 10.97 | 178.45 | 25.04 | 139516 | 171924 | 0.81x | exato | exato | Rust | **7.43x** |
| Encode JXL Lossy [screenshot.pam] | 64.15 [63.46-64.65] | 4.09 | 16.79 [16.72-16.85] | 15.61 | 65.34 | 17.75 | 30793 | 33987 | 0.91x | 31.83 dB | 31.85 dB | Rust | **3.82x** |
| Encode JXL Lossless [screenshot.pam] | 136.34 [135.72-138.66] | 1.92 | 20.14 [20.02-20.51] | 13.01 | 137.30 | 21.12 | 4522 | 6998 | 0.65x | exato | exato | Rust | **6.77x** |
| Decode PNG [photo.png] | 5.74 [5.58-5.82] | 45.71 | 1.71 [1.68-1.72] | 153.73 | 6.37 | 2.28 | 786495 | 786495 | 1.00x | exato | exato | Rust | **3.36x** |
| Decode JPEG [photo.jpg] | 3.21 [3.10-3.46] | 81.71 | 0.73 [0.72-0.73] | 359.13 | 3.86 | 1.21 | 786495 | 786495 | 1.00x | 46.87 dB | 55.53 dB | Rust | **4.40x** |
| Decode WEBP [photo.webp] | 13.67 [13.54-13.80] | 19.17 | 2.29 [2.29-2.30] | 114.27 | 14.53 | 2.71 | 786495 | 786495 | 1.00x | exato | exato | Rust | **5.96x** |
| Decode AVIF [photo.avif] | 3.70 [3.55-3.85] | 70.92 | 9.53 [9.47-9.55] | 27.52 | 4.24 | 10.05 | 786495 | 786495 | 1.00x | 53.91 dB | 53.91 dB | Go | **2.58x** |
| Decode JXL [photo.jxl] | 7.39 [7.01-8.03] | 35.48 | 15.46 [15.36-15.55] | 16.95 | 7.95 | 16.19 | 786495 | 786495 | 1.00x | 54.24 dB | 54.23 dB | Go | **2.09x** |
| Transcode PNG -> WebP | 40.38 [40.15-40.51] | 6.49 | 17.35 [17.29-17.40] | 15.11 | 41.18 | 17.97 | 11456 | 9438 | 1.21x | 37.96 dB | 38.89 dB | Rust | **2.33x** |
| Transcode PNG -> AVIF | 57.92 [57.69-58.21] | 4.53 | 254.88 [254.11-255.30] | 1.03 | 58.84 | 255.68 | 10788 | 14379 | 0.75x | 41.48 dB | 46.73 dB | Go | **4.40x** |
| Transcode JPEG -> WebP | 38.88 [38.78-38.92] | 6.74 | 16.58 [16.53-16.64] | 15.81 | 39.65 | 17.20 | 12624 | 9842 | 1.28x | 38.96 dB | 39.70 dB | Rust | **2.35x** |
| Transcode JXL -> PNG | 23.23 [22.77-24.29] | 11.29 | 71.39 [71.27-71.57] | 3.67 | 23.94 | 72.21 | 178784 | 175387 | 1.02x | 54.24 dB | 54.23 dB | Go | **3.07x** |

## 🌐 Todos os Engines (Go, Rust, C++, Python)

Classificação sobre as 34 tarefas que todos completaram. Distância = média geométrica de (tempo do engine ÷ tempo do mais rápido na tarefa); 1.00x seria o mais rápido em todas.

| # | Engine | Distância ao mais rápido | Tarefas vencidas (sem empate) |
|---|---|---|---|
| 1 | C++ | 1.80x | 17/34 |
| 2 | Rust | 1.93x | 9/34 |
| 3 | Python | 3.63x | 4/34 |
| 4 | Go | 4.72x | 3/34 |

| Tarefa / Operação | Go (ms) | Rust (ms) | C++ (ms) | Python (ms) | Go (bytes) | PSNR Go | Rust (bytes) | PSNR Rust | C++ (bytes) | PSNR C++ | Python (bytes) | PSNR Python | 🥇 Mais rápido |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Analyze [photo.pam] | 14.71 [14.66-15.67] | 13.20 [13.15-13.27] | 12.27 [11.92-12.50] | 1755.69 [1753.36-1757.12] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [screenshot.pam] | 14.25 [14.10-14.67] | 12.79 [12.76-12.85] | 10.37 [9.98-10.94] | 1751.05 [1748.62-1758.35] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [illustration.pam] | 14.00 [13.81-14.47] | 12.92 [12.79-13.06] | 9.99 [9.89-10.20] | 1742.98 [1737.14-1745.67] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Analyze [alpha.pam] | 14.23 [14.17-14.48] | 13.21 [13.19-13.23] | 10.29 [10.22-10.39] | 1588.91 [1587.48-1594.84] | 0 | - | 0 | - | 0 | - | 0 | - | C++ |
| Encode PNG [photo.pam] | 13.53 [13.36-13.57] | 54.25 [54.21-54.35] | 52.84 [52.79-52.89] | 55.67 [55.55-55.79] | 171296 | exato | 167611 | exato | 165886 | exato | 165808 | exato | Go |
| Encode PNG [screenshot.pam] | 4.53 [4.39-4.57] | 1.63 [1.62-1.63] | 4.44 [4.44-4.47] | 4.17 [4.16-4.19] | 7687 | exato | 3804 | exato | 4008 | exato | 4008 | exato | Rust |
| Encode PNG [illustration.pam] | 6.07 [6.00-6.24] | 2.07 [2.05-2.09] | 4.91 [4.90-4.95] | 5.19 [5.17-5.20] | 8910 | exato | 5517 | exato | 6119 | exato | 6119 | exato | Rust |
| Encode PNG [alpha.pam] | 5.69 [5.61-5.76] | 3.52 [3.51-3.53] | 7.46 [7.45-7.50] | 6.80 [6.79-6.83] | 14825 | exato | 10690 | exato | 10674 | exato | 10661 | exato | Rust |
| Encode JPEG [photo.pam] | 4.76 [4.74-4.91] | 1.67 [1.67-1.68] | 0.47 [0.46-0.49] | 0.70 [0.70-0.71] | 18501 | 38.45 dB | 18575 | 38.18 dB | 18521 | 38.42 dB | 18521 | 38.46 dB | C++ |
| Encode JPEG [screenshot.pam] | 4.40 [4.30-4.52] | 1.87 [1.85-1.88] | 0.59 [0.58-0.61] | 0.81 [0.80-0.82] | 55900 | 30.69 dB | 56551 | 29.82 dB | 55977 | 30.68 dB | 56041 | 30.68 dB | C++ |
| Encode JPEG [illustration.pam] | 3.55 [3.50-3.56] | 1.64 [1.62-1.65] | 0.44 [0.42-0.45] | 0.64 [0.63-0.66] | 16992 | 31.19 dB | 17470 | 31.01 dB | 17019 | 31.20 dB | 17024 | 31.19 dB | C++ |
| Encode WebP Lossy [photo.pam] | 34.39 [34.32-34.51] | 15.50 [15.48-15.51] | 6.27 [6.25-6.28] | 6.15 [6.14-6.17] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | Python |
| Encode WebP Lossless [photo.pam] | 72.23 [71.97-72.45] | 2.37 [2.36-2.38] | 125.33 [124.87-125.96] | 137.18 [137.14-137.43] | 146160 | exato | 172622 | exato | 113884 | exato | 113474 | exato | Rust |
| Encode WebP Lossy [screenshot.pam] | 38.36 [38.22-38.46] | 15.60 [15.59-15.61] | 6.96 [6.93-7.00] | 6.89 [6.89-6.90] | 23106 | 32.17 dB | 15082 | 32.45 dB | 15660 | 32.34 dB | 15660 | 32.34 dB | Python |
| Encode WebP Lossless [screenshot.pam] | 60.98 [60.71-61.62] | 0.75 [0.75-0.76] | 4.69 [4.63-4.72] | 4.78 [4.76-4.79] | 1324 | exato | 2866 | exato | 770 | exato | 756 | exato | Rust |
| Encode WebP Lossy [illustration.pam] | 32.75 [32.44-32.84] | 12.04 [12.03-12.05] | 5.55 [5.55-5.56] | 5.49 [5.46-5.50] | 11864 | 31.75 dB | 9386 | 31.68 dB | 9348 | 31.64 dB | 9348 | 31.64 dB | Python |
| Encode WebP Lossless [illustration.pam] | 60.75 [60.63-61.09] | 0.78 [0.78-0.79] | 8.90 [8.88-8.96] | 9.43 [9.40-9.48] | 2584 | exato | 12226 | exato | 1992 | exato | 2012 | exato | Rust |
| Encode WebP Lossy [alpha.pam] | 43.77 [43.35-44.45] | 11.60 [11.59-11.65] | 28.72 [28.70-28.88] | 29.11 [29.03-29.16] | 18670 | 30.68 dB | 9276 | 30.86 dB | 8790 | 30.80 dB | 8740 | 30.80 dB | Rust |
| Encode WebP Lossless [alpha.pam] | 59.24 [59.05-59.52] | 0.78 [0.78-0.79] | 57.99 [57.92-58.11] | 63.40 [63.28-63.79] | 7922 | exato | 9910 | exato | 5616 | exato | 5564 | exato | Rust |
| Encode AVIF Lossy [photo.pam] | 51.85 [51.42-51.99] | 258.09 [257.31-260.51] | 28.71 [28.62-28.75] | 48.13 [47.56-49.51] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Encode AVIF Lossy [screenshot.pam] | 77.79 [77.20-77.91] | 266.68 [266.38-266.86] | 162.44 [162.19-163.40] | 99.00 [98.12-99.41] | 38247 | 33.06 dB | 27173 | 45.28 dB | 2529 | 33.48 dB | 2661 | 33.45 dB | Go |
| Encode JXL Lossy [photo.pam] | 42.83 [42.66-43.35] | 10.70 [10.56-11.27] | 5.03 [4.90-5.11] | 5.61 [5.58-5.71] | 11961 | 38.25 dB | 10765 | 39.41 dB | 10459 | 37.99 dB | 10828 | 38.30 dB | C++ |
| Encode JXL Lossless [photo.pam] | 177.52 [176.57-177.97] | 23.89 [23.53-24.01] | 18.24 [17.64-18.68] | 17.77 [17.31-18.60] | 139516 | exato | 171924 | exato | 141872 | exato | 141850 | exato | Empate |
| Encode JXL Lossy [screenshot.pam] | 64.15 [63.46-64.65] | 16.79 [16.72-16.85] | 7.61 [7.54-7.66] | 8.15 [8.10-8.24] | 30793 | 31.83 dB | 33987 | 31.85 dB | 31432 | 31.67 dB | 32023 | 31.77 dB | C++ |
| Encode JXL Lossless [screenshot.pam] | 136.34 [135.72-138.66] | 20.14 [20.02-20.51] | 17.31 [16.69-18.04] | 18.63 [18.58-18.76] | 4522 | exato | 6998 | exato | 11612 | exato | 5641 | exato | C++ |
| Decode PNG [photo.png] | 5.74 [5.58-5.82] | 1.71 [1.68-1.72] | 3.49 [3.45-3.52] | 3.76 [3.76-3.78] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | Rust |
| Decode JPEG [photo.jpg] | 3.21 [3.10-3.46] | 0.73 [0.72-0.73] | 0.57 [0.56-0.60] | 1.15 [1.15-1.16] | 786495 | 46.87 dB | 786495 | 55.53 dB | 786495 | exato | 786495 | exato | C++ |
| Decode WEBP [photo.webp] | 13.67 [13.54-13.80] | 2.29 [2.29-2.30] | 1.40 [1.39-1.41] | 1.90 [1.88-1.91] | 786495 | exato | 786495 | exato | 786495 | exato | 786495 | exato | C++ |
| Decode AVIF [photo.avif] | 3.70 [3.55-3.85] | 9.53 [9.47-9.55] | 1.72 [1.71-1.77] | 2.12 [2.09-2.15] | 786495 | 53.91 dB | 786495 | 53.91 dB | 786495 | exato | 786495 | exato | C++ |
| Decode JXL [photo.jxl] | 7.39 [7.01-8.03] | 15.46 [15.36-15.55] | 4.25 [4.23-4.30] | 3.73 [3.68-3.75] | 786495 | 54.24 dB | 786495 | 54.23 dB | 786495 | 54.24 dB | 786495 | exato | Python |
| Transcode PNG -> WebP | 40.38 [40.15-40.51] | 17.35 [17.29-17.40] | 9.83 [9.78-9.91] | 10.26 [10.21-10.35] | 11456 | 37.96 dB | 9438 | 38.89 dB | 9378 | 38.65 dB | 9378 | 38.65 dB | C++ |
| Transcode PNG -> AVIF | 57.92 [57.69-58.21] | 254.88 [254.11-255.30] | 32.11 [32.03-32.19] | 50.47 [50.26-51.07] | 10788 | 41.48 dB | 14379 | 46.73 dB | 9265 | 41.42 dB | 12673 | 41.93 dB | C++ |
| Transcode JPEG -> WebP | 38.88 [38.78-38.92] | 16.58 [16.53-16.64] | 7.03 [6.99-7.09] | 7.46 [7.43-7.48] | 12624 | 38.96 dB | 9842 | 39.70 dB | 9798 | 39.44 dB | 9798 | 39.44 dB | C++ |
| Transcode JXL -> PNG | 23.23 [22.77-24.29] | 71.39 [71.27-71.57] | 58.64 [58.55-58.69] | 79.54 [79.34-79.78] | 178784 | 54.24 dB | 175387 | 54.23 dB | 173244 | 54.24 dB | 227135 | exato | Go |

## ⚖️ Comparação a Qualidade Equivalente (AVIF e JXL lossy)

O mesmo `q` não dá a mesma qualidade nos dois engines (o gav1d grava AVIF 4:2:0 e o ravif 4:4:4; os mapeamentos de `q` são nativos de cada biblioteca). Alvo = PSNR do Go no `q` padrão; o Rust usa o menor `q` que alcança esse PSNR. Tamanho e tempo abaixo são medidos nesses `q`.

| Tarefa | Alvo (dB) | Go q | Rust q | PSNR Go | PSNR Rust | Go (bytes) | Rust (bytes) | Go/Rust | Go tempo (ms) | Rust tempo (ms) | 🥇 Vencedor | Vantagem |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Encode AVIF Lossy [photo.pam] | 41.48 | 75 | 46 | 41.482 | 41.734 | 10788 | 7371 | 1.46x | 52.01 [51.70-52.12] | 238.01 [237.67-238.61] | Go | **4.58x** |
| Encode AVIF Lossy [screenshot.pam] | 33.06 | 75 | 36 | 33.058 | 33.191 | 38247 | 12050 | 3.17x | 77.47 [77.02-78.08] | 126.06 [125.68-126.46] | Go | **1.63x** |
| Encode JXL Lossy [photo.pam] | 38.25 | 75 | 66 | 38.254 | 38.293 | 11961 | 9328 | 1.28x | 43.91 [43.15-44.19] | 9.95 [9.94-10.06] | Rust | **4.41x** |
| Encode JXL Lossy [screenshot.pam] | 31.83 | 75 | 71 | 31.833 | 31.906 | 30793 | 32453 | 0.95x | 65.09 [64.31-66.25] | 17.18 [17.07-17.29] | Rust | **3.79x** |
