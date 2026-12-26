# 🏆 Image Processor Arena — Dashboard Interativo

Dashboard analítico moderno desenvolvido com **Next.js**, **TypeScript**, **Tailwind CSS** e motor de banco de dados analítico in-browser **DuckDB-Wasm** (OLAP via WebAssembly).

---

## 🚀 Como Iniciar

### Pré-requisitos
- **Node.js**: v18+ (recomendado v20+)
- **npm** ou **pnpm** / **yarn**

### Instalação e Execução

```bash
# 1. Entre no diretório do dashboard
cd dashboard

# 2. Instale as dependências (se ainda não o fez)
npm install

# 3. Inicie o servidor de desenvolvimento
npm run dev
```

Abra [http://localhost:3000](http://localhost:3000) no seu navegador para explorar o dashboard.

---

## 🛠️ Arquitetura

- **Framework Web**: [Next.js](https://nextjs.org/) (App Router) + React 19 + TypeScript.
- **Banco de Dados Analítico**: [DuckDB-Wasm](https://github.com/duckdb/duckdb-wasm) rodando 100% no cliente em WebAssembly, permitindo consultas analíticas em SQL ultrarrápidas sem necessidade de servidor de banco de dados externo.
- **Gráficos**: [Recharts](https://recharts.org/) integrados com dados reativos do DuckDB.
- **Estilização**: [Tailwind CSS v4](https://tailwindcss.com/) com design system dark-tech / arena visual.
- **Pipeline de Dados**: `scripts/prepare_dashboard_data.py` converte os resultados da Arena (`results/benchmark_results.json`) em tabelas analíticas para o DuckDB em `dashboard/public/data/`.

---

## 📊 Recursos do Dashboard

1. **Pódio Geral & KPIs**:
   - Três melhores implementações entre todas as linguagens e a melhor sem bibliotecas nativas.
   - Vitórias por tarefa, com empate estatístico pelos intervalos p25-p75.
2. **Filtros Dinâmicos Reativos**:
   - Por Operação (`analyze`, `encode`, `decode`, `transcode`).
   - Por Formato (`png`, `jpeg`, `webp`, `avif`, `jxl`, `pam`).
   - Por Modo (`lossy`, `lossless`).
   - Por Imagem de Teste (`photo.pam`, `screenshot.pam`, etc.).
   - Busca textual em tempo real.
3. **Visualizações Gráficas**:
   - Comparativo de Throughput (MP/s).
   - Latência de Codec (ms) de servidores.
   - Distribuição de Vitórias por Operação.
   - Razão de Tamanho da Saída (KB).
4. **Comparação a Qualidade Equivalente (Equal PSNR)**:
   - Seção dedicada para AVIF e JXL lossy comparados no mesmo nível de decibéis (PSNR).
5. **Tabela Analítica Completa**:
   - Ordenação dinâmica por qualquer coluna ao clicar no cabeçalho.
6. **Console SQL Interativo (DuckDB-Wasm)**:
   - Permite executar consultas SQL arbitrárias sobre a tabela `benchmark_results` em tempo real.

---

## 🔄 Atualizando os Dados do Benchmark

O CI atualiza `results/` e `dashboard/public/data/` a cada mudança de código na `main` (`.github/workflows/_publish.yml`). Para gerar os dados à mão a partir de `results/benchmark_results.json`:

```bash
# Na raiz do repositório
python3 scripts/prepare_dashboard_data.py
```

### Linguagens novas

O site não tem lista de linguagens: ele mostra todos os engines presentes em `results/benchmark_results.json`. Depois de integrar o engine ao harness (`ENGINE_LABELS` e `EXTRA_ENGINES` em `harness/benchmark_arena.py`), só falta:

- Acrescentar o nome **no fim** de `ENGINE_LABELS`: a posição define a cor. As 8 primeiras têm cor própria e as demais usam uma cor neutra.
- Opcionalmente, informar a versão em `toolchains()`, em `scripts/prepare_dashboard_data.py`.

Variante nova de uma linguagem que já existe (outro compilador, tier ou biblioteca): acrescentar em `VARIANTS`, em `harness/benchmark_arena.py`, e subir o servidor dela em `.github/workflows/_arena.yml`. O ranking agrupa as variantes por linguagem, e o pódio usa a melhor de cada uma.

---

## 📦 Build para Produção

```bash
cd dashboard
npm run build
npm run start
```
