#!/usr/bin/env python3
"""
benchmark_arena.py - Suite Oficial de Benchmark e Construção do Pódio (Go Puro × Rust Puro).

Executa a matriz comparativa completa da Arena de Processamento de Imagens:
- Operações: analyze, encode, decode, transcode
- Formatos: PNG, JPEG, WebP (lossy/lossless), AVIF (lossy), JPEG XL (lossy/lossless)
- Corpus: photo, screenshot, illustration, alpha (Netpbm PAM P7)
- Modos:
    --mode http: executa requisições HTTP sequenciais contra os servidores (/run); a métrica primária é
        o tempo de codec reportado pelos headers X-Arena-*-Ns, e o tempo de parede do cliente é
        reportado à parte
    --mode batch: executa os binários locais compilados (arena-batch); cronometra o processo inteiro e
        reporta o custo de startup de cada binário separadamente. Não mede velocidade de codec.
    --mode load: carga HTTP concorrente com `oha` (latência p50/p95/p99 e throughput)
Cada tempo é reportado como mediana com p25-p75 (mínimo de 5 iterações medidas).

Nenhum tempo é aceito sem antes validar a saída: cada resultado é decodificado por um decoder de
REFERÊNCIA (Pillow, ver harness/requirements.txt) e comparado ao original (lossless: igualdade exata;
lossy: PSNR mínimo). Uma tarefa que falha não some do placar: ela aparece na seção "Falhas" dos
relatórios e o script termina com código 1.

O pódio é o duelo Go × Rust. `--extra-engines cpp python` mede também C++ e Python nas mesmas tarefas e com
a mesma validação; eles usam bibliotecas nativas, então saem numa classificação à parte, sem mudar o duelo.
`--variants go-hybrid=http://localhost:8086/run ...` mede também outras variantes de cada linguagem (ver
VARIANTS); elas só vão para o JSON, que alimenta o dashboard.

Gera o relatório do PÓDIO em console, Markdown (results/PODIUM.md) e JSON (results/benchmark_results.json);
o modo load gera results/LOAD.md e results/benchmark_load.json.
"""

import argparse
import http.client
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.parse
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import arena_load as load
import arena_quality as quality
import arena_scorecard as scorecard

MIN_ITERATIONS = 5
STARTUP_PROBE_ARGS = ["--op", "analyze", "--input", "/dev/null"]
CODEC_TIME_HEADERS = {
    "analyze": ("X-Arena-Analyze-Ns",),
    "encode": ("X-Arena-Encode-Ns",),
    "decode": ("X-Arena-Decode-Ns",),
    "transcode": ("X-Arena-Decode-Ns", "X-Arena-Encode-Ns"),
    "resize": ("X-Arena-Process-Ns",),
    "filter": ("X-Arena-Process-Ns",),
    "seam_carving": ("X-Arena-Process-Ns",),
}
# Tolerância do modo load: sem repetições por tarefa não há p25-p75, então duas vazões a menos de
# 5% uma da outra contam como empate.
LOAD_TIE_TOLERANCE = 0.05
EQUAL_QUALITY_FORMATS = ("avif", "jxl")
ENGINE_LABELS = {"go": "Go", "rust": "Rust", "cpp": "C++", "python": "Python"}
EXTRA_ENGINES = ("cpp", "python")


@dataclass(frozen=True)
class Variant:
    """Outra configuração de um engine, medida à parte nas mesmas tarefas."""

    lang: str
    tier: str
    label: str
    impl: Optional[str] = None
    png_only: bool = False


VARIANTS = {
    "go-nopgo": Variant("go", "accelerated", "sem PGO"),
    "go-portable": Variant("go", "portable", "sem assembly"),
    # Os binários híbridos continuam com os codecs puros por padrão: sem `impl` a variante mediria o código puro.
    "go-hybrid": Variant("go", "hybrid", "CGO", impl="hybrid"),
    "rust-hybrid": Variant("rust", "hybrid", "FFI", impl="hybrid"),
    "cpp-clang": Variant("cpp", "hybrid", "Clang"),
    "cpp-portable": Variant("cpp", "portable", "lodepng", png_only=True),
    # `hybrid` porque o NumPy é uma biblioteca em C.
    "python-numpy": Variant("python", "hybrid", "NumPy", impl="numpy", png_only=True),
    "python-pure": Variant("python", "portable", "Python puro", impl="pure", png_only=True),
}

ARENA_TOML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "arena.toml")

TIE_RULE = (
    "Regra de empate (a mesma no console, no Markdown e no JSON): há empate estatístico quando os "
    "intervalos p25-p75 das duas medianas se sobrepõem; só vale como vitória uma diferença fora deles."
)
RATIO_NOTE = (
    "Razão geométrica = média geométrica de (tempo do Go ÷ tempo do Rust) sobre as tarefas; acima de 1 o "
    "Rust é mais rápido, abaixo de 1 o Go. Ela pondera a magnitude, que a contagem de vitórias ignora."
)


def load_arena_toml(path: str = ARENA_TOML) -> Dict[str, Any]:
    with open(path, "rb") as f:
        return tomllib.load(f)


def load_param_contract(path: str = ARENA_TOML) -> Dict[str, Any]:
    """Lê a tabela [params] de arena.toml: o contrato único de mode/q/effort dos dois engines."""
    return load_arena_toml(path)["params"]


def bytes_ratio(go_bytes: int, rust_bytes: int) -> Optional[float]:
    """Tamanho de saída Go / Rust; None quando a operação não produz arquivo comparável."""
    if go_bytes <= 0 or rust_bytes <= 0:
        return None
    return go_bytes / rust_bytes


def format_ratio(ratio: Optional[float]) -> str:
    return "-" if ratio is None else f"{ratio:.2f}x"


def summarize(samples: List[float]) -> Dict[str, float]:
    ordered = sorted(samples)
    p25, _, p75 = statistics.quantiles(ordered, n=4, method="inclusive")
    return {
        "median": statistics.median(ordered),
        "p25": p25,
        "p75": p75,
        "min": ordered[0],
        "max": ordered[-1],
        "n": len(ordered),
    }


def format_stats(stats: Dict[str, float]) -> str:
    return f"{stats['median']:.2f} [{stats['p25']:.2f}-{stats['p75']:.2f}]"


def quartiles_overlap(a: Dict[str, float], b: Dict[str, float]) -> bool:
    return a["p25"] <= b["p75"] and b["p25"] <= a["p75"]


def decide_winner(go: Dict[str, float], rust: Dict[str, float]) -> Tuple[str, float]:
    fastest = min(go["median"], rust["median"])
    speedup = max(go["median"], rust["median"]) / fastest if fastest > 0 else 0.0
    if quartiles_overlap(go, rust):
        return "Empate", speedup
    return ("Go" if go["median"] < rust["median"] else "Rust"), speedup


def geometric_mean(values: List[float]) -> Optional[float]:
    positive = [v for v in values if v > 0]
    if not positive:
        return None
    return math.exp(sum(math.log(v) for v in positive) / len(positive))


def describe_ratio(ratio: Optional[float]) -> str:
    """Lê a razão Go/Rust em linguagem corrente."""
    if ratio is None:
        return "-"
    if abs(ratio - 1.0) < 0.005:
        return "equivalentes"
    return f"Rust {ratio:.2f}x mais rápido" if ratio > 1 else f"Go {1 / ratio:.2f}x mais rápido"


def go_over_rust(result: Dict[str, Any]) -> Optional[float]:
    """Tempo do Go ÷ tempo do Rust na métrica primária da tarefa."""
    go = result["go"][result["metric"]]["median"]
    rust = result["rust"][result["metric"]]["median"]
    return go / rust if go > 0 and rust > 0 else None


def standings(results: List[Dict[str, Any]]) -> Tuple[int, int, int]:
    go_wins = sum(1 for r in results if r["winner"] == "Go")
    rust_wins = sum(1 for r in results if r["winner"] == "Rust")
    return go_wins, rust_wins, len(results) - go_wins - rust_wins


def per_operation(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Placar e razão geométrica por operação (analyze, encode, decode, transcode) e no total."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for r in results:
        groups.setdefault(r["op"], []).append(r)
    rows = []
    for op, rs in [*groups.items(), ("total", results)]:
        go_wins, rust_wins, ties = standings(rs)
        ratios = [x for x in (go_over_rust(r) for r in rs) if x is not None]
        rows.append(
            {
                "op": op,
                "tasks": len(rs),
                "go_wins": go_wins,
                "rust_wins": rust_wins,
                "ties": ties,
                "geomean_go_over_rust": geometric_mean(ratios),
            }
        )
    return rows


def was_measured(engine_result: Dict[str, Any]) -> bool:
    return engine_result.get("supported", True) and not engine_result.get("failed", False)


def fastest_engine(result: Dict[str, Any], keys: List[str]) -> Optional[str]:
    """Chave do engine mais rápido na tarefa, ou None se outro empata com ele (mesma regra do duelo)."""
    times = {k: result[k][result["metric"]] for k in keys if was_measured(result[k])}
    if not times:
        return None
    best = min(times, key=lambda k: times[k]["median"])
    tied = any(k != best and quartiles_overlap(times[best], t) for k, t in times.items())
    return None if tied else best


def rank_engines(results: List[Dict[str, Any]], keys: List[str]) -> List[Dict[str, Any]]:
    """Classifica os engines pela média geométrica de (tempo do engine ÷ tempo do mais rápido na tarefa).
    Só entram as tarefas que todos completaram: médias sobre tarefas diferentes não são comparáveis."""
    common = [r for r in results if all(was_measured(r[k]) for k in keys)]
    if not common:
        return []
    fastest = [fastest_engine(r, keys) for r in common]
    rows = []
    for key in keys:
        slowdowns = []
        for r in common:
            medians = {k: r[k][r["metric"]]["median"] for k in keys}
            best = min(medians.values())
            if best > 0:
                slowdowns.append(medians[key] / best)
        rows.append(
            {
                "engine": key,
                "tasks": len(common),
                "wins": fastest.count(key),
                "geomean_slowdown": geometric_mean(slowdowns),
            }
        )
    return sorted(rows, key=lambda row: row["geomean_slowdown"] or math.inf)


def read_pam_dims(filepath: str) -> Tuple[int, int, int]:
    """Largura, altura e depth do cabeçalho de um PAM; levanta ValueError se for inválido."""
    with open(filepath, "rb") as f:
        header = f.read(4096)
    try:
        width, height, depth, _ = quality.parse_pam_header(header)
    except ValueError as exc:
        raise ValueError(f"{filepath}: {exc}") from exc
    return width, height, depth


def cpu_model() -> str:
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "desconhecido"


def environment() -> Dict[str, Any]:
    env: Dict[str, Any] = {
        "platform": platform.platform(),
        "cpu": cpu_model(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
    }
    if quality.Image is not None:
        env["reference_decoder"] = f"Pillow {quality.Image.__version__}" + (
            " + pillow-jxl-plugin" if quality.pillow_jxl else ""
        )
    return env


@dataclass(frozen=True)
class Engine:
    key: str
    bin_path: str
    url: str


@dataclass(frozen=True)
class Task:
    name: str
    op: str
    fmt: str
    mode: str
    input_file: str
    to_format: Optional[str] = None
    target_w: Optional[int] = None
    target_h: Optional[int] = None
    filter_name: Optional[str] = None
    sigma: Optional[float] = None
    impl: Optional[str] = None

    @property
    def target_format(self) -> str:
        return self.to_format or self.fmt

    @property
    def lossless_output(self) -> bool:
        """A saída é lossless por construção (PNG) ou porque o modo lossless foi pedido."""
        return self.target_format == "png" or (self.mode == "lossless" and self.target_format in ("webp", "jxl"))


class TaskFailure(RuntimeError):
    """Uma tarefa não pôde ser medida ou teve a saída recusada; vai para a seção Falhas."""

    def __init__(self, engine: Optional[str], message: str):
        super().__init__(message)
        self.engine = engine
        self.message = message


class HttpClient:
    """Cliente HTTP/1.1 com conexão persistente por engine: o tempo de parede deixa de incluir um
    handshake TCP por requisição."""

    def __init__(self, url: str):
        parsed = urllib.parse.urlparse(url)
        self.host = parsed.hostname or "localhost"
        self.port = parsed.port or 80
        self.path = parsed.path or "/run"
        self.conn: Optional[http.client.HTTPConnection] = None

    def post(self, query: Dict[str, str], body: bytes) -> Tuple[float, Dict[str, str], bytes]:
        target = f"{self.path}?{urllib.parse.urlencode(query)}"
        headers = {"Content-Type": "image/x-netpbm-pam"}
        for attempt in (0, 1):
            if self.conn is None:
                self.conn = http.client.HTTPConnection(self.host, self.port, timeout=60)
            try:
                t0 = time.perf_counter_ns()
                self.conn.request("POST", target, body=body, headers=headers)
                resp = self.conn.getresponse()
                data = resp.read()
                wall_ms = (time.perf_counter_ns() - t0) / 1e6
            except (http.client.HTTPException, OSError):
                self.close()
                if attempt:
                    raise
                continue
            if resp.status != 200:
                raise RuntimeError(f"HTTP {resp.status}: {data[:200].decode(errors='replace')}")
            return wall_ms, {k.lower(): v for k, v in resp.getheaders()}, data
        raise AssertionError("inalcançável")

    def close(self) -> None:
        if self.conn is not None:
            self.conn.close()
            self.conn = None


class ArenaBenchmark:
    def __init__(
        self,
        mode: str = "batch",
        go_bin: str = "./go/bin/arena-batch",
        rust_bin: str = "./rust/target/release/arena-batch",
        go_url: str = "http://localhost:8080/run",
        rust_url: str = "http://localhost:8081/run",
        corpus_dir: str = "./harness/fixtures/corpus",
        iterations: int = 5,
        warmup: int = 2,
        params: Optional[Dict[str, Any]] = None,
        validate: bool = True,
        equal_quality: bool = True,
        tmp_dir: Optional[str] = None,
        tier: str = "accelerated",
        all_impls: bool = False,
        cpp_bin: str = "./cpp/bin/arena-batch",
        python_bin: str = "./python/bin/arena-batch",
        cpp_url: str = "http://localhost:8082/run",
        python_url: str = "http://localhost:8083/run",
        extra_engines: Sequence[str] = (),
        variants: Optional[Dict[str, str]] = None,
    ):
        if iterations < MIN_ITERATIONS:
            raise ValueError(f"iterations deve ser >= {MIN_ITERATIONS} (recebido: {iterations})")
        self.params = params or load_param_contract()
        self.mode = mode
        self.duel = [Engine("go", go_bin, go_url), Engine("rust", rust_bin, rust_url)]
        available = {"cpp": Engine("cpp", cpp_bin, cpp_url), "python": Engine("python", python_bin, python_url)}
        self.extras = [available[key] for key in EXTRA_ENGINES if key in extra_engines]
        self.engines = self.duel + self.extras
        self.variants = [Engine(key, "", url) for key, url in (variants or {}).items()]
        self.clients = {e.key: HttpClient(e.url) for e in self.engines + self.variants}
        self.corpus_dir = corpus_dir
        self.iterations = iterations
        self.warmup = warmup
        self.validate = validate
        self.equal_quality_enabled = equal_quality
        self.tmp_dir = tmp_dir
        self.tier = tier
        self.all_impls = all_impls
        self.arena = load_arena_toml()
        self.results: List[Dict[str, Any]] = []
        self.equal_quality: List[Dict[str, Any]] = []
        self.failures: List[Dict[str, Any]] = []
        self.intra_results: List[Dict[str, Any]] = []
        self.load_results: List[Dict[str, Any]] = []
        self.load_meta: Dict[str, Any] = {}
        self.startup_ms: Dict[str, Dict[str, float]] = {}
        self._reference_images: Dict[str, Any] = {}
        if validate and "seam_carving" not in self.corpus_dir:
            quality.require_reference("png", "jpeg", "webp", "avif", "jxl")

    def engine_supports_op(self, engine_key: str, op: str) -> bool:
        if op in ("analyze", "encode", "decode", "transcode"):
            return True
        ops_table = self.arena.get("operations", {}).get(engine_key, {})
        if op in ops_table:
            return len(ops_table[op]) > 0
        return False

    def engine_supports_impl(self, engine_key: str, task: Task) -> bool:
        if engine_key in VARIANTS:
            return not VARIANTS[engine_key].png_only or {task.fmt, task.target_format} <= {"pam", "png"}
        if engine_key in EXTRA_ENGINES:
            # As variantes portáveis de C++ e Python só têm PNG, e nenhum dos dois conhece os `impl` de Go e Rust.
            if self.tier == "portable" and not {task.fmt, task.target_format} <= {"pam", "png"}:
                return False
            return not task.impl
        if not task.impl:
            return True
        imp = task.impl.lower().strip()
        if engine_key == "go":
            if task.op == "encode" and task.fmt == "webp":
                return imp in ("deepteams", "gowebp", "default")
            if task.op == "decode" and task.fmt == "webp":
                return imp in ("ximage", "gowebp", "default")
            if task.fmt == "jpeg":
                return imp in ("stdlib", "jpegn", "default")
            if task.op == "resize":
                return imp in ("xdraw", "draw", "imaging", "default")
            if task.op == "filter":
                return imp in ("imaging", "default")
            return imp in ("stdlib", "default", "")
        elif engine_key == "rust":
            if task.op == "encode" and task.fmt == "webp":
                return imp in ("zenwebp", "image-webp", "image_webp", "gowebp", "default")
            if task.op == "decode" and task.fmt == "webp":
                return imp in ("image-webp", "image_webp", "imagewebp", "zenwebp", "gowebp", "default")
            if task.op == "resize":
                return imp in ("fast_image_resize", "fir", "image", "imageproc", "default")
            if task.op == "filter":
                return imp in ("imageproc", "default")
            if task.fmt == "avif":
                return imp in ("ravif", "zenravif", "zenavif", "rav1d", "default")
            if task.fmt == "jxl":
                return imp in ("jxl-encoder", "jxl-oxide", "gen2brain", "jxl", "default")
            if task.fmt == "jpeg":
                return imp in ("jpeg-encoder", "zune-jpeg", "zune", "stdlib", "default")
            if task.fmt == "png":
                return imp in ("png", "stdlib", "default")
            return imp in ("default", "")
        return True

    # ------------------------------------------------------------------ medição

    @property
    def metric(self) -> str:
        return "codec_ms" if self.mode == "http" else "wall_ms"

    def corpus(self, name: str) -> str:
        return os.path.join(self.corpus_dir, name)

    def workdir(self) -> "tempfile.TemporaryDirectory[str]":
        return tempfile.TemporaryDirectory(prefix="arena_bench_", dir=self.tmp_dir)

    def run_cli_cmd(self, bin_path: str, cmd_args: List[str]) -> Tuple[float, bytes]:
        cmd = [bin_path] + cmd_args
        t0 = time.perf_counter_ns()
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        t1 = time.perf_counter_ns()
        if res.returncode != 0:
            err = res.stderr.decode("utf-8", errors="ignore").strip()
            raise RuntimeError(f"Comando falhou ({res.returncode}): {' '.join(cmd)}\n{err}")
        return (t1 - t0) / 1e6, res.stdout

    def run_startup_probe(self, bin_path: str) -> float:
        t0 = time.perf_counter_ns()
        subprocess.run([bin_path] + STARTUP_PROBE_ARGS, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return (time.perf_counter_ns() - t0) / 1e6

    def measure_startup(self) -> None:
        for engine in self.engines:
            samples = []
            for i in range(self.warmup + self.iterations):
                elapsed_ms = self.run_startup_probe(engine.bin_path)
                if i >= self.warmup:
                    samples.append(elapsed_ms)
            self.startup_ms[engine.key] = summarize(samples)

    def request_args(self, task: Task, q: int, effort: int) -> Tuple[List[str], Dict[str, str]]:
        if task.op == "seam_carving":
            w = task.target_w or 350
            h = task.target_h or 300
            batch_args = ["--op", "seam_carving", "--w", str(w), "--h", str(h), "--input", task.input_file]
            query = {"op": "seam_carving", "w": str(w), "h": str(h)}
            return batch_args, query
        if task.op == "resize":
            w = task.target_w or 256
            h = task.target_h or 256
            f = task.filter_name or "lanczos3"
            batch_args = ["--op", "resize", "--w", str(w), "--h", str(h), "--filter", f, "--input", task.input_file]
            query = {"op": "resize", "w": str(w), "h": str(h), "filter": f}
            if task.impl:
                batch_args.extend(["--impl", task.impl])
                query["impl"] = task.impl
            return batch_args, query
        if task.op == "filter":
            f = task.filter_name or "blur"
            batch_args = ["--op", "filter", "--filter", f, "--input", task.input_file]
            query = {"op": "filter", "filter": f}
            if task.sigma is not None:
                batch_args.extend(["--sigma", str(task.sigma)])
                query["sigma"] = str(task.sigma)
            if task.impl:
                batch_args.extend(["--impl", task.impl])
                query["impl"] = task.impl
            return batch_args, query
        batch_args = [
            "--op", task.op, "--format", task.fmt, "--mode", task.mode,
            "--q", str(q), "--effort", str(effort), "--input", task.input_file,
        ]
        query = {"op": task.op, "format": task.fmt, "mode": task.mode, "q": str(q), "effort": str(effort)}
        if task.to_format:
            batch_args.extend(["--to", task.to_format])
            query["to"] = task.to_format
        if task.impl:
            batch_args.extend(["--impl", task.impl])
            query["impl"] = task.impl
        return batch_args, query

    def engine_request_args(self, engine: Engine, task: Task, q: int, effort: int) -> Tuple[List[str], Dict[str, str]]:
        batch_args, query = self.request_args(task, q, effort)
        variant = VARIANTS.get(engine.key)
        if variant and variant.impl and (variant.lang == "python" or task.op != "analyze"):
            query["impl"] = variant.impl
        if engine.key == "python":
            # O default do engine Python é `pure` no analyze e Pillow nos codecs, qualquer que seja o tier.
            impl = "pure" if self.tier == "portable" else "numpy" if task.op == "analyze" else None
            if impl:
                batch_args.extend(["--impl", impl])
                query["impl"] = impl
        return batch_args, query

    def run_http_req(self, engine: Engine, op: str, query: Dict[str, str], body: bytes) -> Tuple[float, float, bytes]:
        wall_ms, headers, data = self.clients[engine.key].post(query, body)
        codec_ns = 0
        for header in CODEC_TIME_HEADERS[op]:
            value = headers.get(header.lower())
            if value is None:
                raise RuntimeError(f"Resposta sem o header {header} (op={op}, url={engine.url})")
            codec_ns += int(value)
        return wall_ms, codec_ns / 1e6, data

    def encode_once(self, engine: Engine, task: Task, q: int, effort: int) -> bytes:
        """Uma execução sem cronometragem, para a busca do q equivalente."""
        batch_args, query = self.engine_request_args(engine, task, q, effort)
        if self.mode == "http":
            with open(task.input_file, "rb") as f:
                return self.clients[engine.key].post(query, f.read())[2]
        with self.workdir() as workdir:
            out = os.path.join(workdir, f"{engine.key}.{task.target_format}")
            self.run_cli_cmd(engine.bin_path, batch_args + ["--output", out])
            with open(out, "rb") as f:
                return f.read()

    def measure_engine(
        self, engine: Engine, task: Task, q: int, effort: int, body: Optional[bytes], output_path: str
    ) -> Tuple[Dict[str, Any], bytes]:
        wall_samples: List[float] = []
        codec_samples: List[float] = []
        output = b""
        batch_args, query = self.engine_request_args(engine, task, q, effort)
        cli_args = list(batch_args)
        if task.op != "analyze":
            cli_args.extend(["--output", output_path])

        for i in range(self.warmup + self.iterations):
            if self.mode == "batch":
                wall_ms, stdout = self.run_cli_cmd(engine.bin_path, cli_args)
                if task.op == "analyze":
                    output = stdout
                else:
                    with open(output_path, "rb") as f:
                        output = f.read()
            else:
                assert body is not None
                wall_ms, codec_ms, output = self.run_http_req(engine, task.op, query, body)
            if i < self.warmup:
                continue
            wall_samples.append(wall_ms)
            if self.mode == "http":
                codec_samples.append(codec_ms)

        result: Dict[str, Any] = {
            "wall_ms": summarize(wall_samples),
            "codec_ms": None,
            "net_of_startup_ms": None,
            "out_bytes": len(output),
        }
        if self.mode == "http":
            result["codec_ms"] = summarize(codec_samples)
        else:
            startup_median = self.startup_ms[engine.key]["median"]
            result["net_of_startup_ms"] = summarize([max(w - startup_median, 0.0) for w in wall_samples])
        return result, output

    # ------------------------------------------------------------------ validação

    def reference_image(self, path: str) -> Any:
        """Imagem original decodificada pela referência (o PAM do corpus, ou o arquivo comprimido)."""
        if path not in self._reference_images:
            with open(path, "rb") as f:
                data = f.read()
            ext = os.path.splitext(path)[1].lstrip(".").lower()
            if ext == "pam":
                img = quality.pam_to_image(quality.parse_pam(data))
            else:
                img = quality.reference_decode({"jpg": "jpeg"}.get(ext, ext), data)
            self._reference_images[path] = img
        return self._reference_images[path]

    def judge(self, want: Any, got: Any, expect_exact: bool, min_psnr: float) -> Dict[str, Any]:
        psnr = quality.rgb_psnr(want, got)
        exact = quality.exact_match(want, got)
        if expect_exact and not exact:
            raise quality.ValidationError(f"saída lossless difere do original (PSNR {psnr:.2f} dB)")
        if not expect_exact and psnr < min_psnr:
            raise quality.ValidationError(f"PSNR {psnr:.2f} dB abaixo do mínimo de {min_psnr:.0f} dB")
        return {"validated": True, "exact": exact, "psnr_db": None if math.isinf(psnr) else round(psnr, 3)}

    def validate_output(self, task: Task, output: bytes) -> Dict[str, Any]:
        """Recusa a saída que não é o que a operação deveria produzir. Devolve as métricas de qualidade."""
        if not self.validate:
            return {"validated": False, "exact": None, "psnr_db": None}

        if task.op == "analyze":
            try:
                doc = json.loads(output)
            except ValueError as exc:
                raise quality.ValidationError(f"analyze não devolveu JSON: {exc}") from exc
            width, height, _ = read_pam_dims(task.input_file)
            if (doc.get("width"), doc.get("height")) != (width, height):
                raise quality.ValidationError(
                    f"analyze reportou {doc.get('width')}x{doc.get('height')}, esperado {width}x{height}"
                )
            return {"validated": True, "exact": None, "psnr_db": None}

        if task.op == "seam_carving":
            try:
                pam_img = quality.parse_pam(output)
            except Exception as exc:
                raise quality.ValidationError(f"seam_carving não devolveu PAM válido: {exc}") from exc
            expected_w = task.target_w or 350
            expected_h = task.target_h or 300
            if (pam_img.width, pam_img.height) != (expected_w, expected_h):
                raise quality.ValidationError(
                    f"seam_carving produziu {pam_img.width}x{pam_img.height}, esperado {expected_w}x{expected_h}"
                )
            return {"validated": True, "exact": None, "psnr_db": None}

        if task.op == "resize":
            try:
                pam_img = quality.parse_pam(output)
            except Exception as exc:
                raise quality.ValidationError(f"resize não devolveu PAM válido: {exc}") from exc
            expected_w = task.target_w or 256
            expected_h = task.target_h or 256
            if (pam_img.width, pam_img.height) != (expected_w, expected_h):
                raise quality.ValidationError(
                    f"resize produziu {pam_img.width}x{pam_img.height}, esperado {expected_w}x{expected_h}"
                )
            if quality.Image is not None:
                got = quality.pam_to_image(pam_img)
                orig = self.reference_image(task.input_file)
                filter_name = task.filter_name or "lanczos3"
                score = quality.validate_resize(orig, got, expected_w, expected_h, filter_name)
                return {"validated": True, "exact": None, "psnr_db": None if math.isinf(score) else round(score, 3)}
            return {"validated": True, "exact": None, "psnr_db": None}

        if task.op == "filter":
            try:
                pam_img = quality.parse_pam(output)
            except Exception as exc:
                raise quality.ValidationError(f"filter não devolveu PAM válido: {exc}") from exc
            orig_w, orig_h, _ = read_pam_dims(task.input_file)
            if (pam_img.width, pam_img.height) != (orig_w, orig_h):
                raise quality.ValidationError(
                    f"filter produziu {pam_img.width}x{pam_img.height}, esperado {orig_w}x{orig_h}"
                )
            return {"validated": True, "exact": None, "psnr_db": None}

        original = self.reference_image(task.input_file)
        floor = quality.min_psnr_for(task.input_file)
        if task.op == "encode":
            got = quality.reference_decode(task.fmt, output)
            return self.judge(original, got, task.lossless_output, floor)
        if task.op == "decode":
            got = quality.pam_to_image(quality.parse_pam(output))
            # PNG tem decodificação exata; nos demais, dois decoders só diferem por arredondamento.
            return self.judge(original, got, task.fmt == "png", quality.MIN_DECODE_PSNR)
        got = quality.reference_decode(task.target_format, output)
        # Um destino lossless só acrescenta o arredondamento do decoder sob teste; um lossy, a perda do encode.
        floor = quality.MIN_DECODE_PSNR if task.lossless_output else floor
        return self.judge(original, got, task.fmt == "png" and task.lossless_output, floor)

    # ------------------------------------------------------------------ tarefas

    def benchmark_task(
        self, task: Task, q_by_engine: Optional[Dict[str, int]] = None, engines: Optional[List[Engine]] = None
    ) -> Dict[str, Any]:
        """Mede a tarefa em `engines` (padrão: todos, com as variantes). Falha de Go ou Rust derruba a tarefa; a de
        um engine extra ou de uma variante é registrada e o duelo segue."""
        engines = engines or self.engines + self.variants
        width, height = self.task_dims(task)
        mp = (width * height) / 1e6
        effort = self.params["effort_default"]
        qs = {e.key: (q_by_engine or {}).get(e.key, self.params["q_default"]) for e in engines}
        for q in qs.values():
            if not self.params["q_min"] <= q <= self.params["q_max"]:
                raise ValueError(f"q={q} fora do contrato [{self.params['q_min']}, {self.params['q_max']}]")
        if not self.params["effort_min"] <= effort <= self.params["effort_max"]:
            raise ValueError(f"effort={effort} fora do contrato [{self.params['effort_min']}, {self.params['effort_max']}]")

        out_ext = {"decode": "pam", "analyze": "json", "seam_carving": "pam", "resize": "pam", "filter": "pam"}.get(
            task.op, task.target_format
        )

        body = None
        if self.mode == "http":
            with open(task.input_file, "rb") as f:
                body = f.read()

        measured: Dict[str, Dict[str, Any]] = {}
        with self.workdir() as workdir:
            for engine in engines:
                if not self.engine_supports_op(engine.key, task.op) or not self.engine_supports_impl(engine.key, task):
                    measured[engine.key] = {
                        "supported": False,
                        "status": "unsupported",
                        "wall_ms": {"median": 0.0, "p25": 0.0, "p75": 0.0, "min": 0.0, "max": 0.0, "n": 0},
                        "codec_ms": {"median": 0.0, "p25": 0.0, "p75": 0.0, "min": 0.0, "max": 0.0, "n": 0},
                        "net_of_startup_ms": {"median": 0.0, "p25": 0.0, "p75": 0.0, "min": 0.0, "max": 0.0, "n": 0},
                        "out_bytes": 0,
                        "quality": {"validated": False, "exact": None, "psnr_db": None, "unsupported": True},
                    }
                    continue
                output_path = os.path.join(workdir, f"{engine.key}.{out_ext}")
                try:
                    stats, output = self.measure_engine(engine, task, qs[engine.key], effort, body, output_path)
                    stats["supported"] = True
                    stats["quality"] = self.validate_output(task, output)
                except Exception as exc:
                    refused = isinstance(exc, quality.ValidationError)
                    failure = TaskFailure(engine.key, f"saída recusada: {exc}" if refused else str(exc))
                    if engine in self.duel:
                        raise failure from exc
                    self.record_failure(task.name, failure)
                    stats = {"failed": True, "out_bytes": 0}
                measured[engine.key] = stats

        if task.op == "analyze":
            for engine_result in measured.values():
                engine_result["out_bytes"] = 0

        go_supported = measured["go"].get("supported", True)
        rust_supported = measured["rust"].get("supported", True)
        if go_supported and not rust_supported:
            winner, speedup = "Go", 1.0
        elif rust_supported and not go_supported:
            winner, speedup = "Rust", 1.0
        elif not go_supported and not rust_supported:
            winner, speedup = "Nenhum", 0.0
        else:
            go_primary = measured["go"][self.metric]
            rust_primary = measured["rust"][self.metric]
            winner, speedup = decide_winner(go_primary, rust_primary)

        for engine_result in measured.values():
            if was_measured(engine_result):
                primary = engine_result[self.metric]
                engine_result["throughput_mp_s"] = (
                    mp / (primary["median"] / 1000.0) if self.mode == "http" and primary["median"] > 0 else None
                )
            else:
                engine_result["throughput_mp_s"] = None

        return {
            "task": task.name,
            "op": task.op,
            "format": task.fmt,
            "mode": task.mode,
            "image": os.path.basename(task.input_file),
            "mp": mp,
            "metric": self.metric,
            "q": qs,
            **measured,
            "bytes_ratio": bytes_ratio(measured["go"]["out_bytes"], measured["rust"]["out_bytes"]),
            "winner": winner,
            "speedup": speedup,
        }

    def task_dims(self, task: Task) -> Tuple[int, int]:
        """Dimensões da imagem da tarefa. Entradas comprimidas (photo.png) têm o PAM de mesmo nome no
        corpus; sem ele a tarefa falha, em vez de assumir um tamanho."""
        path = task.input_file
        if not path.endswith(".pam"):
            path = os.path.splitext(path)[0] + ".pam"
        try:
            width, height, _ = read_pam_dims(path)
        except (OSError, ValueError) as exc:
            raise TaskFailure(None, f"dimensões da imagem indisponíveis: {exc}") from exc
        return width, height

    def build_tasks(self) -> List[Task]:
        if "seam_carving" in self.corpus_dir:
            tasks: List[Task] = []
            for name in ["photo", "screenshot", "illustration"]:
                pam_file = self.corpus(f"{name}.pam")
                if os.path.exists(pam_file):
                    w, h, _ = read_pam_dims(pam_file)
                    target_w = max(1, w - 50) if w > 50 else w
                    tasks.append(
                        Task(
                            f"Seam Carving [{name}.pam]",
                            "seam_carving",
                            "pam",
                            "lossless",
                            pam_file,
                            target_w=target_w,
                            target_h=h,
                        )
                    )
            return tasks

        names = ["photo", "screenshot", "illustration", "alpha"]
        pams = [self.corpus(f"{n}.pam") for n in names]
        base = lambda p: os.path.basename(p)  # noqa: E731
        tasks: List[Task] = []
        webp_impl = "gowebp" if self.tier == "portable" else None

        # 1. ANALYZE (16 métricas formais)
        for img in pams:
            tasks.append(Task(f"Analyze [{base(img)}]", "analyze", "pam", "lossless", img))
        # 2. ENCODE PNG
        for img in pams:
            tasks.append(Task(f"Encode PNG [{base(img)}]", "encode", "png", "lossless", img))
        # 3. ENCODE JPEG (exceto alpha: o JPEG não tem canal alpha)
        for img in pams[:3]:
            tasks.append(Task(f"Encode JPEG [{base(img)}]", "encode", "jpeg", "lossy", img))
        # 4. ENCODE WebP Lossy & Lossless
        for img in pams:
            tasks.append(Task(f"Encode WebP Lossy [{base(img)}]", "encode", "webp", "lossy", img, impl=webp_impl))
            tasks.append(Task(f"Encode WebP Lossless [{base(img)}]", "encode", "webp", "lossless", img, impl=webp_impl))
        # 5. ENCODE AVIF Lossy (lossless é recusado: nenhuma biblioteca pura o implementa)
        for img in pams[:2]:
            tasks.append(Task(f"Encode AVIF Lossy [{base(img)}]", "encode", "avif", "lossy", img))
        # 6. ENCODE JPEG XL Lossy & Lossless
        for img in pams[:2]:
            tasks.append(Task(f"Encode JXL Lossy [{base(img)}]", "encode", "jxl", "lossy", img))
            tasks.append(Task(f"Encode JXL Lossless [{base(img)}]", "encode", "jxl", "lossless", img))
        # 7. DECODE (PNG, JPEG, WebP, AVIF, JXL)
        photo = {"png": "photo.png", "jpeg": "photo.jpg", "webp": "photo.webp", "avif": "photo.avif", "jxl": "photo.jxl"}
        for fmt, filename in photo.items():
            mode = "lossless" if fmt == "png" else "lossy"
            dec_impl = webp_impl if fmt == "webp" else None
            tasks.append(Task(f"Decode {fmt.upper()} [{filename}]", "decode", fmt, mode, self.corpus(filename), impl=dec_impl))
        # 8. TRANSCODE
        tasks.append(Task("Transcode PNG -> WebP", "transcode", "png", "lossy", self.corpus("photo.png"), "webp"))
        tasks.append(Task("Transcode PNG -> AVIF", "transcode", "png", "lossy", self.corpus("photo.png"), "avif"))
        tasks.append(Task("Transcode JPEG -> WebP", "transcode", "jpeg", "lossy", self.corpus("photo.jpg"), "webp"))
        tasks.append(Task("Transcode JXL -> PNG", "transcode", "jxl", "lossless", self.corpus("photo.jxl"), "png"))

        # 9. MULTI-BIBLIOTECA (--all-impls)
        if self.all_impls:
            photo_pam = self.corpus("photo.pam")
            photo_webp = self.corpus("photo.webp")
            if os.path.exists(photo_pam):
                tasks.append(Task("Encode WebP Lossy [photo.pam] (deepteams)", "encode", "webp", "lossy", photo_pam, impl="deepteams"))
                tasks.append(Task("Encode WebP Lossy [photo.pam] (gowebp)", "encode", "webp", "lossy", photo_pam, impl="gowebp"))
                tasks.append(Task("Resize Lanczos3 [photo.pam] (xdraw)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="xdraw"))
                tasks.append(Task("Resize Lanczos3 [photo.pam] (imaging)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="imaging"))
                tasks.append(Task("Resize Lanczos3 [photo.pam] (fast_image_resize)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="fast_image_resize"))
                tasks.append(Task("Resize Lanczos3 [photo.pam] (image)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="image"))
                for name in ("photo", "screenshot"):
                    for impl in ("gowebp", "deepteams"):
                        tasks.append(Task(f"Encode WebP Lossless [{name}.pam] ({impl})", "encode", "webp", "lossless", self.corpus(f"{name}.pam"), impl=impl))
                for impl in ("stdlib", "jpegn"):
                    tasks.append(Task(f"Encode JPEG [photo.pam] ({impl})", "encode", "jpeg", "lossy", photo_pam, impl=impl))
                    tasks.append(Task(f"Decode JPEG [photo.jpg] ({impl})", "decode", "jpeg", "lossy", self.corpus("photo.jpg"), impl=impl))
            if os.path.exists(photo_webp):
                tasks.append(Task("Decode WebP [photo.webp] (ximage)", "decode", "webp", "lossy", photo_webp, impl="ximage"))
                tasks.append(Task("Decode WebP [photo.webp] (gowebp)", "decode", "webp", "lossy", photo_webp, impl="gowebp"))

        return tasks

    def banner(self) -> None:
        print("=" * 80)
        print("          ARENA DE PROCESSAMENTO DE IMAGENS — BATERIA DE BENCHMARK")
        print(f"Modo: {self.mode.upper()} | Tier: {self.tier.upper()} | Iterações: {self.iterations} | Warmup: {self.warmup} | "
              f"Validação das saídas: {'ligada' if self.validate else 'DESLIGADA'}")
        print("=" * 80)

    def record_failure(self, task_name: str, failure: TaskFailure) -> None:
        self.failures.append({"task": task_name, "engine": failure.engine, "error": failure.message})
        who = f"[{failure.engine}] " if failure.engine else ""
        print(f"FALHA: {who}{failure.message}")

    def run_suite(self) -> List[Dict[str, Any]]:
        tasks = self.build_tasks()
        self.banner()

        if self.mode == "batch":
            self.measure_startup()
            for engine in self.engines:
                print(f"Startup {engine.key:6s}: {format_stats(self.startup_ms[engine.key])} ms")

        results = []
        for i, task in enumerate(tasks, start=1):
            print(f"[{i:02d}/{len(tasks):02d}] Executando: {task.name:35s} ... ", end="", flush=True)
            try:
                res = self.benchmark_task(task)
            except TaskFailure as failure:
                self.record_failure(task.name, failure)
                continue
            results.append(res)
            print(f"Vencedor: {res['winner']} ({res['speedup']:.2f}x) "
                  f"[Go: {format_stats(res['go'][res['metric']])} ms | Rust: {format_stats(res['rust'][res['metric']])} ms]")
        self.results = results

        if self.equal_quality_enabled and self.validate:
            self.run_equal_quality(tasks)
        if self.all_impls:
            self.run_intra_language()
        return results

    # ------------------------------------------------------------------ qualidade equivalente

    def run_equal_quality(self, tasks: List[Task]) -> None:
        """AVIF e JXL lossy não têm o mesmo q equivalente nos dois engines (o gav1d grava 4:2:0 e o ravif
        4:4:4, os mapeamentos de q são nativos). O alvo é o PSNR do Go no q padrão; o Rust busca o menor q
        que o alcança. Tamanho e tempo são então comparados a qualidade equivalente."""
        candidates = [t for t in tasks if t.op == "encode" and t.fmt in EQUAL_QUALITY_FORMATS and t.mode == "lossy"]
        print("\n" + "-" * 80)
        print("Comparação a qualidade equivalente (alvo: PSNR do Go no q padrão)")
        go, rust = self.duel
        effort = self.params["effort_default"]
        q_default = self.params["q_default"]

        for task in candidates:
            print(f"  {task.name:35s} ... ", end="", flush=True)
            try:
                original = self.reference_image(task.input_file)

                def psnr_of(engine: Engine, q: int) -> float:
                    got = quality.reference_decode(task.fmt, self.encode_once(engine, task, q, effort))
                    return quality.rgb_psnr(original, got)

                target = psnr_of(go, q_default)
                rust_q = quality.find_matching_q(
                    lambda q: psnr_of(rust, q), target, self.params["q_min"], self.params["q_max"]
                )
                res = self.benchmark_task(task, {"go": q_default, "rust": rust_q}, self.duel)
            except (TaskFailure, quality.ValidationError) as failure:
                message = failure.message if isinstance(failure, TaskFailure) else str(failure)
                self.failures.append({"task": f"{task.name} (qualidade equivalente)", "engine": None, "error": message})
                print(f"FALHA: {message}")
                continue

            row = {
                "task": task.name,
                "format": task.fmt,
                "image": res["image"],
                "target_psnr_db": round(target, 3),
                "go_q": q_default,
                "rust_q": rust_q,
                "go_psnr_db": res["go"]["quality"]["psnr_db"],
                "rust_psnr_db": res["rust"]["quality"]["psnr_db"],
                "go_bytes": res["go"]["out_bytes"],
                "rust_bytes": res["rust"]["out_bytes"],
                "bytes_ratio": res["bytes_ratio"],
                "metric": res["metric"],
                "go_time_ms": res["go"][res["metric"]],
                "rust_time_ms": res["rust"][res["metric"]],
                "winner": res["winner"],
                "speedup": res["speedup"],
            }
            self.equal_quality.append(row)
            print(f"Rust q={rust_q} (PSNR {row['rust_psnr_db']} dB, alvo {row['target_psnr_db']} dB) "
                  f"-> Go/Rust bytes {format_ratio(row['bytes_ratio'])}, vencedor {row['winner']} ({row['speedup']:.2f}x)")

    def run_intra_language(self) -> List[Dict[str, Any]]:
        """Comparações intra-linguagem para formatos com múltiplos codecs registrados (--all-impls)."""
        print("\n" + "=" * 80)
        print("          COMPARAÇÕES INTRA-LINGUAGEM (--all-impls)")
        print("=" * 80)
        photo_pam = self.corpus("photo.pam")
        photo_webp = self.corpus("photo.webp")
        intra: List[Dict[str, Any]] = []

        # 1. Go: WebP Lossy Encode (deepteams vs gowebp)
        if os.path.exists(photo_pam):
            try:
                t_deep = Task("WebP Encode (deepteams)", "encode", "webp", "lossy", photo_pam, impl="deepteams")
                t_gow = Task("WebP Encode (gowebp)", "encode", "webp", "lossy", photo_pam, impl="gowebp")
                res_deep = self.benchmark_task(t_deep, engines=self.duel)
                res_gow = self.benchmark_task(t_gow, engines=self.duel)
                time_deep = res_deep["go"][self.metric]["median"]
                time_gow = res_gow["go"][self.metric]["median"]
                winner = "deepteams" if time_deep < time_gow else "gowebp"
                speedup = max(time_deep, time_gow) / min(time_deep, time_gow) if min(time_deep, time_gow) > 0 else 1.0
                row = {
                    "language": "Go",
                    "operation": "WebP Lossy Encode [photo.pam]",
                    "impl_a": "deepteams",
                    "impl_b": "gowebp",
                    "time_a_ms": time_deep,
                    "time_b_ms": time_gow,
                    "winner": winner,
                    "speedup": speedup,
                }
                intra.append(row)
                print(f"[Go] WebP Lossy Encode: deepteams ({time_deep:.2f} ms) vs gowebp ({time_gow:.2f} ms) -> Vencedor: {winner} ({speedup:.2f}x)")
            except Exception as e:
                print(f"[!] Falha na comparação intra-linguagem Go WebP encode: {e}")

        # 2. Go: WebP Decode (ximage vs gowebp)
        if os.path.exists(photo_webp):
            try:
                t_xim = Task("WebP Decode (ximage)", "decode", "webp", "lossy", photo_webp, impl="ximage")
                t_gow = Task("WebP Decode (gowebp)", "decode", "webp", "lossy", photo_webp, impl="gowebp")
                res_xim = self.benchmark_task(t_xim, engines=self.duel)
                res_gow = self.benchmark_task(t_gow, engines=self.duel)
                time_xim = res_xim["go"][self.metric]["median"]
                time_gow = res_gow["go"][self.metric]["median"]
                winner = "ximage" if time_xim < time_gow else "gowebp"
                speedup = max(time_xim, time_gow) / min(time_xim, time_gow) if min(time_xim, time_gow) > 0 else 1.0
                row = {
                    "language": "Go",
                    "operation": "WebP Decode [photo.webp]",
                    "impl_a": "ximage",
                    "impl_b": "gowebp",
                    "time_a_ms": time_xim,
                    "time_b_ms": time_gow,
                    "winner": winner,
                    "speedup": speedup,
                }
                intra.append(row)
                print(f"[Go] WebP Decode: ximage ({time_xim:.2f} ms) vs gowebp ({time_gow:.2f} ms) -> Vencedor: {winner} ({speedup:.2f}x)")
            except Exception as e:
                print(f"[!] Falha na comparação intra-linguagem Go WebP decode: {e}")

        # 3. Go: Resize Lanczos3 (xdraw vs imaging)
        if os.path.exists(photo_pam):
            try:
                t_xdr = Task("Resize Lanczos3 (xdraw)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="xdraw")
                t_img = Task("Resize Lanczos3 (imaging)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="imaging")
                res_xdr = self.benchmark_task(t_xdr, engines=self.duel)
                res_img = self.benchmark_task(t_img, engines=self.duel)
                time_xdr = res_xdr["go"][self.metric]["median"]
                time_img = res_img["go"][self.metric]["median"]
                winner = "xdraw" if time_xdr < time_img else "imaging"
                speedup = max(time_xdr, time_img) / min(time_xdr, time_img) if min(time_xdr, time_img) > 0 else 1.0
                row = {
                    "language": "Go",
                    "operation": "Resize Lanczos3 [photo.pam]",
                    "impl_a": "xdraw",
                    "impl_b": "imaging",
                    "time_a_ms": time_xdr,
                    "time_b_ms": time_img,
                    "winner": winner,
                    "speedup": speedup,
                }
                intra.append(row)
                print(f"[Go] Resize Lanczos3: xdraw ({time_xdr:.2f} ms) vs imaging ({time_img:.2f} ms) -> Vencedor: {winner} ({speedup:.2f}x)")
            except Exception as e:
                print(f"[!] Falha na comparação intra-linguagem Go Resize: {e}")

        # 4. Rust: Resize Lanczos3 (fast_image_resize vs image)
        if os.path.exists(photo_pam):
            try:
                t_fir = Task("Resize Lanczos3 (fast_image_resize)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="fast_image_resize")
                t_imr = Task("Resize Lanczos3 (image)", "resize", "pam", "lossless", photo_pam, target_w=256, target_h=256, filter_name="lanczos3", impl="image")
                res_fir = self.benchmark_task(t_fir, engines=self.duel)
                res_imr = self.benchmark_task(t_imr, engines=self.duel)
                time_fir = res_fir["rust"][self.metric]["median"]
                time_imr = res_imr["rust"][self.metric]["median"]
                winner = "fast_image_resize" if time_fir < time_imr else "image"
                speedup = max(time_fir, time_imr) / min(time_fir, time_imr) if min(time_fir, time_imr) > 0 else 1.0
                row = {
                    "language": "Rust",
                    "operation": "Resize Lanczos3 [photo.pam]",
                    "impl_a": "fast_image_resize",
                    "impl_b": "image",
                    "time_a_ms": time_fir,
                    "time_b_ms": time_imr,
                    "winner": winner,
                    "speedup": speedup,
                }
                intra.append(row)
                print(f"[Rust] Resize Lanczos3: fast_image_resize ({time_fir:.2f} ms) vs image ({time_imr:.2f} ms) -> Vencedor: {winner} ({speedup:.2f}x)")
            except Exception as e:
                print(f"[!] Falha na comparação intra-linguagem Rust Resize: {e}")

        self.intra_results = intra
        return intra

    # ------------------------------------------------------------------ relatórios (pódio)

    def metric_labels(self) -> Dict[str, str]:
        if self.mode == "http":
            return {
                "column": "codec (servidor, X-Arena-*-Ns)",
                "winner": "Vencedor (codec)",
                "verdict": "Vitórias em tempo de codec",
            }
        return {
            "column": "processo completo (startup + codec + I/O)",
            "winner": "Vencedor (processo completo)",
            "verdict": "Vitórias em tempo de processo completo (NÃO é velocidade de codec)",
        }

    def notes(self) -> List[str]:
        common = [
            TIE_RULE,
            RATIO_NOTE,
            "Cada saída é decodificada por um decoder de referência (Pillow/libjxl/libavif) antes de o tempo ser "
            "aceito; lossless exige igualdade exata e lossy um PSNR mínimo por classe de imagem. "
            "PSNR RGB sobre os pixels opacos do original. O tempo só é comparável junto do tamanho e da qualidade."
            if self.validate
            else "ATENÇÃO: a validação das saídas foi desligada (--no-validate); os tempos não foram conferidos.",
        ]
        if self.extras:
            names = " e ".join(ENGINE_LABELS[e.key] for e in self.extras)
            common.append(
                f"{names}: fora do duelo Go × Rust. Os codecs são bibliotecas nativas em C/C++ (só PNG, sem elas, no "
                "tier portable), e a política de pureza da arena vale só para Go e Rust. "
                "Os servidores desses engines fecham a conexão a cada resposta, o que só afeta o tempo de parede."
            )
        if self.mode == "http":
            return [
                "Métrica primária: tempo de codec reportado pelo servidor nos headers X-Arena-*-Ns "
                "(transcode = decode + encode; analyze = só a análise nos dois servidores). A coluna de parede "
                "do cliente inclui rede, PAM e serialização. Requisições sequenciais em conexão persistente.",
                *common,
            ]
        return [
            "Modo batch cronometra o processo inteiro, incluindo o startup do binário. "
            "Ele NÃO mede velocidade de codec; para isso use --mode http.",
            "Startup medido executando cada binário com entrada vazia/inválida (--op analyze --input /dev/null).",
            "Coluna 'líquido de startup' = tempo de parede de cada amostra menos a mediana do startup do binário; "
            "é uma aproximação, não um tempo de codec isolado.",
            *common,
        ]

    def quality_cell(self, engine_result: Dict[str, Any]) -> str:
        if not engine_result.get("supported", True):
            return "não suportado"
        if engine_result.get("failed"):
            return "falhou"
        q = engine_result["quality"]
        if not q.get("validated", False):
            return "n/v"
        if q.get("exact"):
            return "exato"
        return "-" if q.get("psnr_db") is None else f"{q['psnr_db']:.2f} dB"

    def time_cell(self, result: Dict[str, Any], key: str) -> str:
        if not was_measured(result[key]):
            return self.quality_cell(result[key])
        return format_stats(result[key][result["metric"]])

    def all_engines_markdown(self) -> List[str]:
        keys = [e.key for e in self.engines]
        labels = [ENGINE_LABELS[k] for k in keys]
        md = [f"\n## 🌐 Todos os Engines ({', '.join(labels)})\n"]
        ranking = rank_engines(self.results, keys)
        if ranking:
            md.append(f"Classificação sobre as {ranking[0]['tasks']} tarefas que todos completaram. Distância = média "
                      "geométrica de (tempo do engine ÷ tempo do mais rápido na tarefa); 1.00x seria o mais rápido em todas.\n")
            md.append("| # | Engine | Distância ao mais rápido | Tarefas vencidas (sem empate) |")
            md.append("|---|---|---|---|")
            for position, row in enumerate(ranking, start=1):
                md.append(f"| {position} | {ENGINE_LABELS[row['engine']]} | {format_ratio(row['geomean_slowdown'])} "
                          f"| {row['wins']}/{row['tasks']} |")
            md.append("")
        md.append("| Tarefa / Operação | " + " | ".join(f"{name} (ms)" for name in labels) + " | "
                  + " | ".join(f"{name} (bytes) | PSNR {name}" for name in labels) + " | 🥇 Mais rápido |")
        md.append("|---" * (2 + 3 * len(keys)) + "|")
        for r in self.results:
            best = fastest_engine(r, keys)
            times = " | ".join(self.time_cell(r, k) for k in keys)
            outputs = " | ".join(f"{r[k]['out_bytes']} | {self.quality_cell(r[k])}" for k in keys)
            md.append(f"| {r['task']} | {times} | {outputs} | {ENGINE_LABELS[best] if best else 'Empate'} |")
        return md

    def print_podium(self) -> None:
        if not self.results and not self.failures:
            print("Nenhum resultado para exibir.")
            return

        labels = self.metric_labels()
        go_wins, rust_wins, ties = standings(self.results)
        total = len(self.results)
        overall = per_operation(self.results)[-1] if self.results else None

        print("\n" + "=" * 140)
        print("                      PÓDIO DA ARENA: GO PURO × RUST PURO")
        print("=" * 140)
        print(f"Métrica primária: {labels['column']}")
        if overall:
            print(f"{labels['verdict']}: Go {go_wins}/{total} | Rust {rust_wins}/{total} | Empates estatísticos {ties}/{total}")
            print(f"Razão geométrica Go/Rust (tempo): {format_ratio(overall['geomean_go_over_rust'])} -> "
                  f"{describe_ratio(overall['geomean_go_over_rust'])}")

        if self.startup_ms:
            print("\nCusto de startup do binário (processo com entrada inválida, ms):")
            for engine in self.engines:
                s = self.startup_ms[engine.key]
                print(f"  {engine.key:6s} {format_stats(s)}  (min {s['min']:.2f} / max {s['max']:.2f})")

        if self.results:
            print("\nPor operação:")
            print(f"  {'Operação':10s} | {'Tarefas':7s} | {'Go':3s} | {'Rust':4s} | {'Emp.':4s} | Razão geométrica Go/Rust")
            for row in per_operation(self.results):
                print(f"  {row['op']:10s} | {row['tasks']:7d} | {row['go_wins']:3d} | {row['rust_wins']:4d} | "
                      f"{row['ties']:4d} | {format_ratio(row['geomean_go_over_rust'])} ({describe_ratio(row['geomean_go_over_rust'])})")

            print("\n" + "-" * 140)
            print(f"Tempos: mediana [p25-p75] em ms, {self.iterations} iterações medidas")
            print(f"{'Tarefa':34s} | {'Go':22s} | {'Rust':22s} | {'Go (B)':9s} | {'Rust (B)':9s} | {'Go/Rust':7s} | "
                  f"{'PSNR Go':9s} | {'PSNR Rust':9s} | {'Vencedor':8s} | {'Vantagem':8s}")
            print("-" * 140)
            for r in self.results:
                go_time = format_stats(r['go'][r['metric']]) if r['go'].get('supported', True) else "não suportado"
                rust_time = format_stats(r['rust'][r['metric']]) if r['rust'].get('supported', True) else "não suportado"
                print(f"{r['task']:34s} | {go_time:22s} | {rust_time:22s} | "
                      f"{r['go']['out_bytes']:9d} | {r['rust']['out_bytes']:9d} | {format_ratio(r['bytes_ratio']):7s} | "
                      f"{self.quality_cell(r['go']):9s} | {self.quality_cell(r['rust']):9s} | {r['winner']:8s} | {r['speedup']:.2f}x")
            print("=" * 140)

        if self.extras and self.results:
            print("\nTodos os engines (distância geométrica ao mais rápido, tarefas que todos completaram):")
            for position, row in enumerate(rank_engines(self.results, [e.key for e in self.engines]), start=1):
                print(f"  {position}. {ENGINE_LABELS[row['engine']]:6s} {format_ratio(row['geomean_slowdown'])}  "
                      f"(vence {row['wins']}/{row['tasks']})")

        if self.equal_quality:
            print("\nQualidade equivalente (alvo = PSNR do Go no q padrão; Rust busca o menor q que o alcança):")
            for row in self.equal_quality:
                print(f"  {row['task']:30s} Go q={row['go_q']} / Rust q={row['rust_q']} | "
                      f"{row['go_bytes']} B vs {row['rust_bytes']} B ({format_ratio(row['bytes_ratio'])}) | "
                      f"vencedor {row['winner']} ({row['speedup']:.2f}x)")

        if self.failures:
            print("\n" + "!" * 100)
            print(f"FALHAS ({len(self.failures)}): estas tarefas NÃO entram no placar")
            for f in self.failures:
                print(f"  - {f['task']}" + (f" [{f['engine']}]" if f["engine"] else "") + f": {f['error']}")
            print("!" * 100)
        for note in self.notes():
            print(f"* {note}")

    def export_reports(self, output_dir: str = "./results") -> None:
        os.makedirs(output_dir, exist_ok=True)
        json_path = os.path.join(output_dir, "benchmark_results.json")
        md_path = os.path.join(output_dir, "PODIUM.md")
        labels = self.metric_labels()
        collected_at = time.strftime("%Y-%m-%d %H:%M:%S")
        operations = per_operation(self.results) if self.results else []

        metadata = {
            "mode": self.mode,
            "primary_metric": self.metric,
            "primary_metric_description": labels["column"],
            "iterations": self.iterations,
            "warmup": self.warmup,
            "collected_at": collected_at,
            "startup_ms": self.startup_ms or None,
            "validated": self.validate,
            "tie_rule": TIE_RULE,
            "environment": environment(),
            "notes": self.notes(),
            "tier": self.tier,
            "all_impls": self.all_impls,
        }
        scorecard_matrix = {}
        routes = self.arena.get("ops", {}).get(
            "routes", ["analyze", "encode", "decode", "transcode", "resize", "filter", "seam_carving"]
        )
        for op in routes:
            scorecard_matrix[op] = {
                "go": "supported" if self.engine_supports_op("go", op) else "unsupported",
                "rust": "supported" if self.engine_supports_op("rust", op) else "unsupported",
            }

        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "metadata": metadata,
                    "per_operation": operations,
                    "engine_ranking": rank_engines(self.results, [e.key for e in self.engines]) if self.extras else [],
                    "results": self.results,
                    "equal_quality": self.equal_quality,
                    "failures": self.failures,
                    "scorecard": scorecard_matrix,
                    "intra_language_comparisons": self.intra_results,
                },
                f,
                indent=2,
                allow_nan=False,
            )

        go_wins, rust_wins, ties = standings(self.results)
        total = len(self.results)
        overall = operations[-1] if operations else None
        env = metadata["environment"]

        md = []
        md.append("# 🏆 Pódio da Arena: Go Puro × Rust Puro\n")
        md.append(f"**Modo de Execução**: `{self.mode.upper()}`  ")
        md.append(f"**Tier de Execução**: `{self.tier.upper()}`  ")
        md.append(f"**Métrica primária**: {labels['column']}  ")
        md.append(f"**Iterações por teste**: {self.iterations} medidas (+ {self.warmup} warmup); tempos como mediana [p25-p75]  ")
        md.append(f"**Máquina**: {env['cpu']} ({env['cpu_count']} CPUs lógicas), {env['platform']}  ")
        md.append(f"**Data da Coleta**: {collected_at}\n")
        md.append("## Notas de Medição\n")
        for note in self.notes():
            md.append(f"- {note}")
        md.append("")

        md.append("## 📋 Matriz de Suporte por Operação\n")
        md.append("| Operação | Suporte em Go | Suporte em Rust |")
        md.append("|---|---|---|")
        for op, st in scorecard_matrix.items():
            go_st = "✅ Suportado" if st["go"] == "supported" else "❌ Não suportado"
            rust_st = "✅ Suportado" if st["rust"] == "supported" else "❌ Não suportado"
            md.append(f"| {op} | {go_st} | {rust_st} |")
        md.append("")

        if self.failures:
            md.append("## ❌ Falhas (estas tarefas não entram no placar)\n")
            md.append("| Tarefa | Engine | Erro |")
            md.append("|---|---|---|")
            for f in self.failures:
                error = f["error"].replace("|", "\\|").replace("\n", " ")
                md.append(f"| {f['task']} | {f['engine'] or '-'} | {error} |")
            md.append("")

        if self.startup_ms:
            md.append("## ⏱️ Custo de Startup do Binário (não é custo de codec)\n")
            md.append("| Binário | Startup mediana [p25-p75] | Mín | Máx |")
            md.append("|---|---|---|---|")
            for engine in self.engines:
                s = self.startup_ms[engine.key]
                md.append(f"| {ENGINE_LABELS[engine.key]} | {format_stats(s)} ms | {s['min']:.2f} ms | {s['max']:.2f} ms |")
            md.append("")

        if overall:
            md.append("## 🥇 Classificação Geral\n")
            md.append(f"**Razão geométrica Go/Rust (tempo): {format_ratio(overall['geomean_go_over_rust'])}** "
                      f"({describe_ratio(overall['geomean_go_over_rust'])}).\n")
            md.append(f"{labels['verdict']} (empate estatístico quando os intervalos p25-p75 se sobrepõem):\n")
            md.append(f"- Go Puro: {go_wins}/{total} ({go_wins/total*100:.1f}%)")
            md.append(f"- Rust Puro: {rust_wins}/{total} ({rust_wins/total*100:.1f}%)")
            md.append(f"- Empates estatísticos: {ties}/{total} ({ties/total*100:.1f}%)\n")

            md.append("## 🧮 Por Operação\n")
            md.append("| Operação | Tarefas | Go | Rust | Empates | Razão geométrica Go/Rust | Leitura |")
            md.append("|---|---|---|---|---|---|---|")
            for row in operations:
                md.append(f"| {row['op']} | {row['tasks']} | {row['go_wins']} | {row['rust_wins']} | {row['ties']} "
                          f"| {format_ratio(row['geomean_go_over_rust'])} | {describe_ratio(row['geomean_go_over_rust'])} |")
            md.append("")

        md.append("## 📊 Tabela Completa de Resultados\n")
        md.append(f"Parâmetros (arena.toml `[params]`): q={self.params['q_default']}, effort={self.params['effort_default']}, mode padrão `{self.params['mode_default']}`. "
                  "Go/Rust acima de 1 significa saída maior no Go; o tempo só é comparável junto do tamanho e da "
                  "qualidade (PSNR RGB contra o original, decodificado pela referência; `exato` = idêntico bit a bit).\n")
        if self.mode == "http":
            md.append("| Tarefa / Operação | Go codec (ms) | Go MP/s | Rust codec (ms) | Rust MP/s | Go parede cliente (ms) | Rust parede cliente (ms) | Go (bytes) | Rust (bytes) | Go/Rust | PSNR Go | PSNR Rust | 🥇 Vencedor (codec) | Vantagem |")
            md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
            for r in self.results:
                go_codec = format_stats(r['go']['codec_ms']) if r['go'].get('supported', True) else "não suportado"
                go_mp = f"{r['go']['throughput_mp_s']:.2f}" if r['go']['throughput_mp_s'] is not None else "-"
                rust_codec = format_stats(r['rust']['codec_ms']) if r['rust'].get('supported', True) else "não suportado"
                rust_mp = f"{r['rust']['throughput_mp_s']:.2f}" if r['rust']['throughput_mp_s'] is not None else "-"
                go_wall = f"{r['go']['wall_ms']['median']:.2f}" if r['go'].get('supported', True) else "-"
                rust_wall = f"{r['rust']['wall_ms']['median']:.2f}" if r['rust'].get('supported', True) else "-"
                md.append(
                    f"| {r['task']} | {go_codec} | {go_mp} "
                    f"| {rust_codec} | {rust_mp} "
                    f"| {go_wall} | {rust_wall} "
                    f"| {r['go']['out_bytes']} | {r['rust']['out_bytes']} | {format_ratio(r['bytes_ratio'])} "
                    f"| {self.quality_cell(r['go'])} | {self.quality_cell(r['rust'])} "
                    f"| {r['winner']} | **{r['speedup']:.2f}x** |"
                )
        else:
            md.append("| Tarefa / Operação | Go processo completo (ms) | Rust processo completo (ms) | Go líquido de startup (ms) | Rust líquido de startup (ms) | Go (bytes) | Rust (bytes) | Go/Rust | PSNR Go | PSNR Rust | 🥇 Vencedor (processo completo) | Vantagem |")
            md.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
            for r in self.results:
                go_wall = format_stats(r['go']['wall_ms']) if r['go'].get('supported', True) else "não suportado"
                rust_wall = format_stats(r['rust']['wall_ms']) if r['rust'].get('supported', True) else "não suportado"
                go_net = format_stats(r['go']['net_of_startup_ms']) if r['go'].get('supported', True) else "-"
                rust_net = format_stats(r['rust']['net_of_startup_ms']) if r['rust'].get('supported', True) else "-"
                md.append(
                    f"| {r['task']} | {go_wall} | {rust_wall} "
                    f"| {go_net} | {rust_net} "
                    f"| {r['go']['out_bytes']} | {r['rust']['out_bytes']} | {format_ratio(r['bytes_ratio'])} "
                    f"| {self.quality_cell(r['go'])} | {self.quality_cell(r['rust'])} "
                    f"| {r['winner']} | **{r['speedup']:.2f}x** |"
                )

        if self.extras and self.results:
            md.extend(self.all_engines_markdown())

        if self.equal_quality:
            md.append("\n## ⚖️ Comparação a Qualidade Equivalente (AVIF e JXL lossy)\n")
            md.append("O mesmo `q` não dá a mesma qualidade nos dois engines (o gav1d grava AVIF 4:2:0 e o ravif 4:4:4; "
                      "os mapeamentos de `q` são nativos de cada biblioteca). Alvo = PSNR do Go no `q` padrão; o Rust "
                      "usa o menor `q` que alcança esse PSNR. Tamanho e tempo abaixo são medidos nesses `q`.\n")
            md.append("| Tarefa | Alvo (dB) | Go q | Rust q | PSNR Go | PSNR Rust | Go (bytes) | Rust (bytes) | Go/Rust | Go tempo (ms) | Rust tempo (ms) | 🥇 Vencedor | Vantagem |")
            md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
            for row in self.equal_quality:
                md.append(
                    f"| {row['task']} | {row['target_psnr_db']:.2f} | {row['go_q']} | {row['rust_q']} "
                    f"| {row['go_psnr_db']} | {row['rust_psnr_db']} | {row['go_bytes']} | {row['rust_bytes']} "
                    f"| {format_ratio(row['bytes_ratio'])} | {format_stats(row['go_time_ms'])} | {format_stats(row['rust_time_ms'])} "
                    f"| {row['winner']} | **{row['speedup']:.2f}x** |"
                )

        if self.intra_results:
            md.append("\n## 🔄 Comparações Intra-Linguagem (--all-impls)\n")
            md.append("| Linguagem | Operação / Formato | Implementação A | Implementação B | Tempo A (ms) | Tempo B (ms) | 🥇 Vencedor | Vantagem |")
            md.append("|---|---|---|---|---|---|---|---|")
            for ir in self.intra_results:
                md.append(
                    f"| {ir['language']} | {ir['operation']} | `{ir['impl_a']}` | `{ir['impl_b']}` | "
                    f"{ir['time_a_ms']:.2f} | {ir['time_b_ms']:.2f} | **{ir['winner']}** | **{ir['speedup']:.2f}x** |"
                )

        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(md) + "\n")
        scorecard_path = scorecard.generate_scorecard(output_dir, self.arena, self.tier, self.intra_results)
        print(f"\n[✓] Relatórios exportados para:")
        print(f"    - JSON: {json_path}")
        print(f"    - Markdown: {md_path}")
        print(f"    - Scorecard: {scorecard_path}")

    # ------------------------------------------------------------------ modo load

    def load_tasks(self) -> List[Task]:
        photo = self.corpus("photo.pam")
        return [
            Task("Analyze [photo.pam]", "analyze", "pam", "lossless", photo),
            Task("Encode PNG [photo.pam]", "encode", "png", "lossless", photo),
            Task("Encode JPEG [photo.pam]", "encode", "jpeg", "lossy", photo),
            Task("Encode WebP Lossy [photo.pam]", "encode", "webp", "lossy", photo),
            Task("Encode AVIF Lossy [photo.pam]", "encode", "avif", "lossy", photo),
            Task("Encode JXL Lossy [photo.pam]", "encode", "jxl", "lossy", photo),
            Task("Decode PNG [photo.png]", "decode", "png", "lossless", self.corpus("photo.png")),
            Task("Decode JPEG [photo.jpg]", "decode", "jpeg", "lossy", self.corpus("photo.jpg")),
            Task("Decode WebP [photo.webp]", "decode", "webp", "lossy", self.corpus("photo.webp")),
            Task("Decode AVIF [photo.avif]", "decode", "avif", "lossy", self.corpus("photo.avif")),
            Task("Decode JXL [photo.jxl]", "decode", "jxl", "lossy", self.corpus("photo.jxl")),
            Task("Transcode PNG -> WebP", "transcode", "png", "lossy", self.corpus("photo.png"), "webp"),
            Task("Transcode JXL -> PNG", "transcode", "jxl", "lossless", self.corpus("photo.jxl"), "png"),
        ]

    def load_engine(
        self, engine: Engine, task: Task, q: int, effort: int, duration_s: float, concurrency: int, oha_bin: str
    ) -> Dict[str, Any]:
        _, query = self.engine_request_args(engine, task, q, effort)
        with open(task.input_file, "rb") as f:
            body = f.read()
        try:
            output = self.clients[engine.key].post(query, body)[2]
            self.validate_output(task, output)
        except quality.ValidationError as exc:
            raise TaskFailure(engine.key, f"saída recusada: {exc}") from exc
        except Exception as exc:
            raise TaskFailure(engine.key, str(exc)) from exc

        url = f"{engine.url}?{urllib.parse.urlencode(query)}"
        try:
            stats = load.run_oha(url, task.input_file, duration_s, concurrency, oha_bin=oha_bin)
        except load.LoadError as exc:
            raise TaskFailure(engine.key, str(exc)) from exc
        if stats.success_rate < 1.0:
            raise TaskFailure(
                engine.key,
                f"{stats.requests - stats.ok_requests} de {stats.requests} requisições sem 2xx "
                f"(status {stats.status_codes}, erros {stats.errors})",
            )
        return stats.to_dict()

    def run_load_suite(self, duration_s: float, concurrency: int, oha_bin: str) -> List[Dict[str, Any]]:
        """Carga concorrente (oha) contra os dois servidores, um de cada vez. Antes de cada carga uma
        requisição isolada é validada contra a referência: medir vazão de uma resposta errada não vale."""
        oha_path = load.require_oha(oha_bin)
        tasks = self.load_tasks()
        print("=" * 80)
        print("          ARENA DE PROCESSAMENTO DE IMAGENS — CARGA CONCORRENTE (oha)")
        print(f"Duração por engine: {duration_s:g}s | Concorrência: {concurrency} | oha: {oha_path}")
        print("=" * 80)

        effort = self.params["effort_default"]
        q = self.params["q_default"]
        results = []
        for i, task in enumerate(tasks, start=1):
            print(f"[{i:02d}/{len(tasks):02d}] {task.name:35s} ... ", end="", flush=True)
            row: Dict[str, Any] = {"task": task.name, "op": task.op, "format": task.fmt}
            try:
                for engine in self.duel:
                    row[engine.key] = self.load_engine(engine, task, q, effort, duration_s, concurrency, oha_bin)
            except TaskFailure as failure:
                self.record_failure(task.name, failure)
                continue

            go_rps, rust_rps = row["go"]["requests_per_sec"], row["rust"]["requests_per_sec"]
            row["throughput_ratio_rust_over_go"] = rust_rps / go_rps if go_rps > 0 else None
            row["p99_ratio_go_over_rust"] = (
                row["go"]["latency_ms"]["p99"] / row["rust"]["latency_ms"]["p99"] if row["rust"]["latency_ms"]["p99"] > 0 else None
            )
            ratio = row["throughput_ratio_rust_over_go"] or 1.0
            row["winner"] = "Empate" if abs(ratio - 1.0) <= LOAD_TIE_TOLERANCE else ("Rust" if ratio > 1 else "Go")
            for engine in self.extras:
                if not self.engine_supports_impl(engine.key, task):
                    continue
                try:
                    row[engine.key] = self.load_engine(engine, task, q, effort, duration_s, concurrency, oha_bin)
                except TaskFailure as failure:
                    self.record_failure(task.name, failure)
            results.append(row)
            print(f"Go {go_rps:7.1f} req/s (p99 {row['go']['latency_ms']['p99']:.1f} ms) | "
                  f"Rust {rust_rps:7.1f} req/s (p99 {row['rust']['latency_ms']['p99']:.1f} ms) | {row['winner']}")
        self.load_results = results
        self.load_meta = {"duration_s": duration_s, "concurrency": concurrency, "oha": oha_path}
        return results

    def export_load_reports(self, output_dir: str) -> None:
        os.makedirs(output_dir, exist_ok=True)
        results = self.load_results
        collected_at = time.strftime("%Y-%m-%d %H:%M:%S")
        ratios = [r["throughput_ratio_rust_over_go"] for r in results if r["throughput_ratio_rust_over_go"]]
        geo = geometric_mean(ratios)
        env = environment()

        with open(os.path.join(output_dir, "benchmark_load.json"), "w", encoding="utf-8") as f:
            json.dump(
                {
                    "metadata": {**self.load_meta, "collected_at": collected_at, "environment": env,
                                 "tie_tolerance": LOAD_TIE_TOLERANCE, "validated": self.validate},
                    "geomean_throughput_rust_over_go": geo,
                    "results": results,
                    "failures": self.failures,
                },
                f,
                indent=2,
                allow_nan=False,
            )

        md = ["# 🔥 Carga Concorrente: Go Puro × Rust Puro\n"]
        md.append(f"**Carga**: `oha`, {self.load_meta['duration_s']:g}s por engine, concorrência {self.load_meta['concurrency']}  ")
        md.append(f"**Máquina**: {env['cpu']} ({env['cpu_count']} CPUs lógicas), {env['platform']}  ")
        md.append(f"**Data da Coleta**: {collected_at}\n")
        md.append("## Notas\n")
        md.append(f"- Os servidores rodam um de cada vez; cada tarefa só entra depois de uma requisição isolada ser validada contra o decoder de referência e de a carga terminar com 100% de respostas 2xx.")
        md.append(f"- Vencedor por vazão (req/s); empate quando as vazões diferem menos de {LOAD_TIE_TOLERANCE:.0%}. Sem repetições por tarefa não há p25-p75, então esta é a regra do modo load.")
        md.append("- Latências em ms (p50/p95/p99 por requisição, medidas pelo cliente `oha`); MP/s = megapixels da imagem de entrada por segundo de vazão.")
        if geo:
            md.append(f"- Razão geométrica de vazão Rust ÷ Go: **{geo:.2f}x**.")
        md.append("")
        if self.failures:
            md.append("## ❌ Falhas\n")
            md.append("| Tarefa | Engine | Erro |")
            md.append("|---|---|---|")
            for f in self.failures:
                error = f["error"].replace("|", "\\|").replace("\n", " ")
                md.append(f"| {f['task']} | {f['engine'] or '-'} | {error} |")
            md.append("")
        md.append("## Resultados\n")
        md.append("| Tarefa | Go req/s | Go p50 | Go p95 | Go p99 | Rust req/s | Rust p50 | Rust p95 | Rust p99 | Rust/Go vazão | 🥇 Vencedor |")
        md.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in results:
            g, u = r["go"], r["rust"]
            md.append(
                f"| {r['task']} | {g['requests_per_sec']:.1f} | {g['latency_ms']['p50']:.1f} | {g['latency_ms']['p95']:.1f} | {g['latency_ms']['p99']:.1f} "
                f"| {u['requests_per_sec']:.1f} | {u['latency_ms']['p50']:.1f} | {u['latency_ms']['p95']:.1f} | {u['latency_ms']['p99']:.1f} "
                f"| {r['throughput_ratio_rust_over_go']:.2f}x | {r['winner']} |"
            )
        for engine in self.extras:
            label = ENGINE_LABELS[engine.key]
            md.append(f"\n## {label} (fora do duelo)\n")
            md.append(f"| Tarefa | {label} req/s | p50 | p95 | p99 |")
            md.append("|---|---|---|---|---|")
            for r in results:
                if engine.key in r:
                    x = r[engine.key]
                    md.append(f"| {r['task']} | {x['requests_per_sec']:.1f} | {x['latency_ms']['p50']:.1f} "
                              f"| {x['latency_ms']['p95']:.1f} | {x['latency_ms']['p99']:.1f} |")
        with open(os.path.join(output_dir, "LOAD.md"), "w", encoding="utf-8") as f:
            f.write("\n".join(md) + "\n")
        print(f"\n[✓] Relatórios de carga exportados para {output_dir} (LOAD.md, benchmark_load.json)")

    def print_failures_summary(self) -> None:
        if self.failures:
            print("\n" + "!" * 100)
            print(f"FALHAS ({len(self.failures)}):")
            for f in self.failures:
                print(f"  - {f['task']}" + (f" [{f['engine']}]" if f["engine"] else "") + f": {f['error']}")
            print("!" * 100)


def default_tmp_dir(arena: Dict[str, Any]) -> Optional[str]:
    """ARENA_TMPDIR, senão o `tmpfs_path` de arena.toml quando existir (o ramdisk do compose), senão o
    diretório temporário do sistema. Arquivos de saída em disco lento distorcem o tempo de parede do batch."""
    explicit = os.environ.get("ARENA_TMPDIR")
    if explicit:
        return explicit
    tmpfs = arena.get("benchmarks", {}).get("tmpfs_path")
    return tmpfs if tmpfs and os.path.isdir(tmpfs) and os.access(tmpfs, os.W_OK) else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Arena Benchmark Runner & Podium Builder")
    parser.add_argument("--mode", choices=["batch", "http", "load"], default="batch",
                        help="batch (processo inteiro), http (tempo de codec do servidor) ou load (carga concorrente com oha)")
    parser.add_argument("--go-bin", default="./go/bin/arena-batch", help="Caminho do binário Go arena-batch")
    parser.add_argument("--rust-bin", default="./rust/target/release/arena-batch", help="Caminho do binário Rust arena-batch")
    parser.add_argument("--go-url", default="http://localhost:8080/run", help="URL do endpoint Go")
    parser.add_argument("--rust-url", default="http://localhost:8081/run", help="URL do endpoint Rust")
    parser.add_argument("--extra-engines", nargs="+", choices=EXTRA_ENGINES, default=[],
                        help="Mede também estes engines, numa classificação separada do duelo Go × Rust")
    parser.add_argument("--cpp-bin", default="./cpp/bin/arena-batch", help="Caminho do binário C++ arena-batch")
    parser.add_argument("--python-bin", default="./python/bin/arena-batch", help="Caminho do arena-batch Python")
    parser.add_argument("--cpp-url", default="http://localhost:8082/run", help="URL do endpoint C++")
    parser.add_argument("--python-url", default="http://localhost:8083/run", help="URL do endpoint Python")
    parser.add_argument("--variants", nargs="+", default=[], metavar="ID=URL",
                        help=f"[http] Mede também estas variantes ({', '.join(VARIANTS)})")
    parser.add_argument("--corpus-dir", default="./harness/fixtures/corpus", help="Diretório do corpus de imagens PAM")
    parser.add_argument("--iterations", type=int, default=MIN_ITERATIONS, help=f"Número de iterações medidas por teste (mínimo {MIN_ITERATIONS})")
    parser.add_argument("--warmup", type=int, default=2, help="Número de iterações de warmup descartadas")
    parser.add_argument("--output-dir", default="./results", help="Diretório para salvar os resultados")
    parser.add_argument("--arena-toml", default=ARENA_TOML, help="arena.toml com a tabela [params] (q, effort e mode padrão)")
    parser.add_argument("--no-validate", action="store_true", help="NÃO validar as saídas contra o decoder de referência (não recomendado)")
    parser.add_argument("--no-equal-quality", action="store_true", help="Pular a comparação a qualidade equivalente (AVIF e JXL lossy)")
    parser.add_argument("--allow-failures", action="store_true", help="Terminar com código 0 mesmo que alguma tarefa tenha falhado (as falhas continuam nos relatórios)")
    parser.add_argument("--tmp-dir", default=None, help="Diretório dos arquivos temporários (padrão: ARENA_TMPDIR ou o tmpfs_path de arena.toml)")
    parser.add_argument("--tier", choices=["portable", "accelerated", "hybrid"], default="accelerated",
                        help="Tier de pureza da arena (padrão: accelerated)")
    parser.add_argument("--all-impls", action="store_true",
                        help="Executa comparações multi-biblioteca e intra-linguagem")
    parser.add_argument("--duration", type=float, default=10.0, help="[load] segundos de carga por engine e tarefa")
    parser.add_argument("--concurrency", type=int, default=os.cpu_count() or 4, help="[load] conexões concorrentes do oha")
    parser.add_argument("--oha-bin", default="oha", help="[load] caminho do binário oha")
    args = parser.parse_args()
    if args.iterations < MIN_ITERATIONS:
        parser.error(f"--iterations deve ser >= {MIN_ITERATIONS} para reportar mediana e dispersão")
    variants = dict(v.split("=", 1) for v in args.variants if "=" in v)
    if len(variants) != len(args.variants) or not variants.keys() <= VARIANTS.keys():
        parser.error(f"--variants espera ID=URL, sem repetir, com ID entre {', '.join(VARIANTS)}")
    if variants and (args.mode != "http" or args.tier != "accelerated" or args.all_impls):
        parser.error("--variants só vale com --mode http, no tier accelerated e sem --all-impls")

    arena = load_arena_toml(args.arena_toml)
    try:
        bench = ArenaBenchmark(
            mode=args.mode,
            go_bin=args.go_bin,
            rust_bin=args.rust_bin,
            go_url=args.go_url,
            rust_url=args.rust_url,
            corpus_dir=args.corpus_dir,
            iterations=args.iterations,
            warmup=args.warmup,
            params=arena["params"],
            validate=not args.no_validate,
            equal_quality=not args.no_equal_quality,
            tmp_dir=args.tmp_dir or default_tmp_dir(arena),
            tier=args.tier,
            all_impls=args.all_impls,
            cpp_bin=args.cpp_bin,
            python_bin=args.python_bin,
            cpp_url=args.cpp_url,
            python_url=args.python_url,
            extra_engines=args.extra_engines,
            variants=variants,
        )
    except quality.ReferenceUnavailable as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2

    if args.mode == "load":
        try:
            bench.run_load_suite(args.duration, args.concurrency, args.oha_bin)
        except load.LoadError as exc:
            print(f"ERRO: {exc}", file=sys.stderr)
            return 2
        bench.export_load_reports(args.output_dir)
        bench.print_failures_summary()
    else:
        bench.run_suite()
        bench.print_podium()
        bench.export_reports(args.output_dir)

    if bench.failures and not args.allow_failures:
        print(f"\nTerminando com código 1: {len(bench.failures)} falha(s). Use --allow-failures para ignorar.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
