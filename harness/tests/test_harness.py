"""Testes unitários do harness (sem pytest): python3 -m unittest discover harness/tests

Os testes que precisam do decoder de referência são pulados quando o Pillow não está instalado;
no CI ele é instalado a partir de harness/requirements.txt."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

HARNESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, HARNESS)

import arena_load as load  # noqa: E402
import arena_quality as quality  # noqa: E402
import benchmark_arena as bench  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CORPUS = os.path.join(HARNESS, "fixtures", "corpus")
PREPARE_DASHBOARD = os.path.join(HARNESS, "..", "scripts", "prepare_dashboard_data.py")
HAS_PILLOW = quality.Image is not None


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def stats(median, p25=None, p75=None):
    return {"median": median, "p25": median if p25 is None else p25, "p75": median if p75 is None else p75}


def fake_result(op, go_ms, rust_ms, winner):
    return {
        "op": op,
        "metric": "wall_ms",
        "go": {"wall_ms": stats(go_ms)},
        "rust": {"wall_ms": stats(rust_ms)},
        "winner": winner,
    }


class ScoreboardTests(unittest.TestCase):
    def test_overlapping_quartiles_are_a_tie(self):
        go, rust = stats(10, 9, 12), stats(11, 10, 13)
        self.assertEqual(bench.decide_winner(go, rust)[0], "Empate")
        # a regra é simétrica: a ordem dos argumentos não muda o veredito
        self.assertEqual(bench.decide_winner(rust, go)[0], "Empate")

    def test_separated_quartiles_have_a_winner_and_a_speedup(self):
        winner, speedup = bench.decide_winner(stats(10, 9, 11), stats(20, 19, 21))
        self.assertEqual(winner, "Go")
        self.assertAlmostEqual(speedup, 2.0)
        self.assertEqual(bench.decide_winner(stats(20, 19, 21), stats(10, 9, 11))[0], "Rust")

    def test_geometric_mean_weighs_magnitude_not_count(self):
        # Rust vence 2 tarefas por 2x e o Go 1 por 10x: a contagem diz Rust, a razão diz o contrário.
        results = [
            fake_result("encode", 20, 10, "Rust"),
            fake_result("encode", 20, 10, "Rust"),
            fake_result("encode", 10, 100, "Go"),
        ]
        row = bench.per_operation(results)[-1]
        self.assertEqual((row["go_wins"], row["rust_wins"]), (1, 2))
        self.assertLess(row["geomean_go_over_rust"], 1.0)  # Go mais rápido no agregado
        self.assertAlmostEqual(row["geomean_go_over_rust"], (2 * 2 * 0.1) ** (1 / 3))

    def test_per_operation_groups_and_totals(self):
        results = [
            fake_result("analyze", 40, 10, "Rust"),
            fake_result("decode", 10, 10, "Empate"),
            fake_result("decode", 30, 10, "Rust"),
        ]
        rows = {r["op"]: r for r in bench.per_operation(results)}
        self.assertEqual(rows["analyze"]["tasks"], 1)
        self.assertEqual(rows["decode"]["ties"], 1)
        self.assertEqual(rows["total"]["tasks"], 3)
        self.assertAlmostEqual(rows["decode"]["geomean_go_over_rust"], (1 * 3) ** 0.5)

    def test_describe_ratio(self):
        self.assertEqual(bench.describe_ratio(2.0), "Rust 2.00x mais rápido")
        self.assertEqual(bench.describe_ratio(0.5), "Go 2.00x mais rápido")
        self.assertEqual(bench.describe_ratio(1.001), "equivalentes")
        self.assertEqual(bench.describe_ratio(None), "-")


class PamTests(unittest.TestCase):
    def test_reads_the_corpus_header(self):
        self.assertEqual(bench.read_pam_dims(os.path.join(CORPUS, "photo.pam")), (512, 512, 3))
        self.assertEqual(bench.read_pam_dims(os.path.join(CORPUS, "alpha.pam"))[2], 4)

    def test_invalid_header_is_an_error_not_512x512(self):
        with tempfile.NamedTemporaryFile(suffix=".pam") as f:
            f.write(b"not a pam file")
            f.flush()
            with self.assertRaises(ValueError):
                bench.read_pam_dims(f.name)

    def test_missing_field_is_reported(self):
        with self.assertRaisesRegex(ValueError, "HEIGHT"):
            quality.parse_pam_header(b"P7\nWIDTH 2\nDEPTH 3\nMAXVAL 255\nENDHDR\n")

    def test_truncated_raster_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "truncado"):
            quality.parse_pam(b"P7\nWIDTH 2\nHEIGHT 2\nDEPTH 3\nMAXVAL 255\nENDHDR\n" + b"\x00" * 5)


class MatchingQTests(unittest.TestCase):
    def test_finds_the_smallest_q_that_reaches_the_target(self):
        psnr = lambda q: 20 + q / 5  # noqa: E731  crescente: q=50 dá 30 dB
        self.assertEqual(quality.find_matching_q(psnr, 30.0), 50)
        self.assertEqual(quality.find_matching_q(psnr, 30.1), 51)

    def test_target_out_of_reach_returns_the_bounds(self):
        psnr = lambda q: 20 + q / 5  # noqa: E731
        self.assertEqual(quality.find_matching_q(psnr, 99.0), 100)
        self.assertEqual(quality.find_matching_q(psnr, 1.0), 1)

    def test_each_q_is_evaluated_once_and_the_search_is_logarithmic(self):
        calls = []

        def psnr(q):
            calls.append(q)
            return 20 + q / 5

        quality.find_matching_q(psnr, 33.0)
        self.assertEqual(len(calls), len(set(calls)))
        self.assertLessEqual(len(calls), 9)


class LoadTests(unittest.TestCase):
    def sample(self):
        with open(os.path.join(DATA, "oha_1.16_sample.json")) as f:
            return f.read()

    def test_parses_a_real_oha_report(self):
        s = load.parse_oha_json(self.sample())
        self.assertEqual((s.requests, s.ok_requests), (40, 40))
        self.assertAlmostEqual(s.success_rate, 1.0)
        self.assertAlmostEqual(s.requests_per_sec, 167.3778, places=3)
        # o JSON do oha traz segundos; o harness reporta ms
        self.assertAlmostEqual(s.p50_ms, 21.497707, places=4)
        self.assertAlmostEqual(s.p95_ms, 37.084596, places=4)
        self.assertAlmostEqual(s.p99_ms, 44.433306, places=4)
        self.assertLess(s.p50_ms, s.p95_ms)
        self.assertLessEqual(s.p95_ms, s.p99_ms)

    def test_deadline_aborts_are_not_server_failures(self):
        doc = json.loads(self.sample())
        doc["errorDistribution"] = {"aborted due to deadline": 4}
        s = load.parse_oha_json(json.dumps(doc))
        self.assertEqual(s.aborted_at_deadline, 4)
        self.assertEqual(s.errors, {})
        self.assertEqual(s.success_rate, 1.0)

    def test_no_completed_request_is_reported_as_such(self):
        # Sem respostas o oha devolve null nos percentis.
        doc = json.loads(self.sample())
        doc.update(statusCodeDistribution={}, errorDistribution={"aborted due to deadline": 4})
        doc["latencyPercentiles"] = dict.fromkeys(doc["latencyPercentiles"])
        with self.assertRaisesRegex(load.LoadError, "nenhuma requisição"):
            load.parse_oha_json(json.dumps(doc))

    def test_real_errors_and_non_2xx_lower_the_success_rate(self):
        doc = json.loads(self.sample())
        doc["statusCodeDistribution"] = {"200": 30, "400": 8}
        doc["errorDistribution"] = {"connection reset": 2}
        s = load.parse_oha_json(json.dumps(doc))
        self.assertEqual((s.requests, s.ok_requests), (40, 30))
        self.assertAlmostEqual(s.success_rate, 0.75)

    def test_unexpected_output_raises(self):
        for text in ("", "{}", '{"summary": {}}', "not json"):
            with self.assertRaises(load.LoadError):
                load.parse_oha_json(text)

    def test_command_line(self):
        cmd = load.oha_command("http://x/run?op=analyze", "/tmp/body", 5, 8, oha_bin="oha")
        self.assertEqual(cmd[0], "oha")
        for flag, value in (("-z", "5s"), ("-c", "8"), ("-m", "POST"), ("-D", "/tmp/body")):
            self.assertEqual(cmd[cmd.index(flag) + 1], value)
        self.assertIn("--no-tui", cmd)
        self.assertEqual(cmd[-1], "http://x/run?op=analyze")


@unittest.skipUnless(HAS_PILLOW, "Pillow não instalado")
class ReferenceMetricTests(unittest.TestCase):
    def solid(self, rgb, mode="RGB"):
        img = quality.Image.new("RGB", (4, 4), rgb)
        return img.convert(mode)

    def test_psnr_of_a_one_level_error(self):
        psnr = quality.rgb_psnr(self.solid((10, 20, 30)), self.solid((10, 20, 31)))
        self.assertAlmostEqual(psnr, 10 * __import__("math").log10(255 * 255 * 3), places=2)

    def test_identical_images_have_infinite_psnr(self):
        self.assertEqual(quality.rgb_psnr(self.solid((1, 2, 3)), self.solid((1, 2, 3))), float("inf"))

    def test_exact_match_sees_rgb_differences_even_when_alpha_is_equal(self):
        # Regressão: o getbbox() padrão do Pillow olha só o alpha em RGBA e dava "idêntico" para tudo.
        a = self.solid((10, 20, 30), "RGBA")
        b = self.solid((10, 20, 31), "RGBA")
        self.assertTrue(quality.exact_match(a, a.copy()))
        self.assertFalse(quality.exact_match(a, b))

    def test_exact_match_compares_alpha_and_treats_missing_alpha_as_opaque(self):
        opaque = self.solid((10, 20, 30), "RGBA")
        translucent = opaque.copy()
        translucent.putalpha(128)
        self.assertFalse(quality.exact_match(opaque, translucent))
        self.assertTrue(quality.exact_match(opaque, self.solid((10, 20, 30))))

    def test_psnr_ignores_transparent_pixels(self):
        want = self.solid((10, 20, 30), "RGBA")
        got = self.solid((200, 200, 200), "RGBA")
        want.putpixel((0, 0), (10, 20, 30, 255))
        got.putpixel((0, 0), (10, 20, 30, 255))
        for x in range(4):
            for y in range(4):
                if (x, y) != (0, 0):
                    want.putpixel((x, y), (10, 20, 30, 0))  # transparente: a cor não conta
        self.assertEqual(quality.rgb_psnr(want, got), float("inf"))

    def test_dimension_mismatch_is_a_validation_error(self):
        with self.assertRaises(quality.ValidationError):
            quality.rgb_psnr(self.solid((0, 0, 0)), quality.Image.new("RGB", (5, 4)))

    def test_reference_decode_rejects_the_wrong_format(self):
        import io

        buf = io.BytesIO()
        self.solid((1, 2, 3)).save(buf, "PNG")
        self.assertEqual(quality.reference_decode("png", buf.getvalue()).size, (4, 4))
        with self.assertRaises(quality.ValidationError):
            quality.reference_decode("jpeg", buf.getvalue())
        with self.assertRaises(quality.ValidationError):
            quality.reference_decode("png", b"garbage")


FAKE_ENGINE = textwrap.dedent(
    """\
    #!{python}
    # Engine falso: grava em --output o arquivo indicado por FAKE_OUTPUT_<KEY>, ignorando a entrada.
    import os, shutil, sys
    args = sys.argv[1:]
    if args[args.index("--op") + 1] == "analyze" or "--output" not in args:
        sys.exit(0)
    shutil.copyfile(os.environ["FAKE_OUTPUT"], args[args.index("--output") + 1])
    """
)


@unittest.skipUnless(HAS_PILLOW, "Pillow não instalado")
class ValidationFlowTests(unittest.TestCase):
    """O harness só aceita um tempo depois de validar a saída: um engine que grava a imagem errada
    tem de virar falha, não vitória."""

    def make_engine(self, directory, name, output_path):
        path = os.path.join(directory, name)
        with open(path, "w") as f:
            f.write(FAKE_ENGINE.format(python=sys.executable))
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        # o FAKE_OUTPUT é fixado no próprio script para que cada engine grave um arquivo diferente
        with open(path) as f:
            body = f.read().replace('os.environ["FAKE_OUTPUT"]', repr(output_path))
        with open(path, "w") as f:
            f.write(body)
        return path

    def benchmark(self, directory, good_path, bad_path):
        b = bench.ArenaBenchmark(
            mode="batch",
            go_bin=self.make_engine(directory, "go", good_path),
            rust_bin=self.make_engine(directory, "rust", bad_path),
            corpus_dir=CORPUS,
            warmup=0,
            equal_quality=False,
            tmp_dir=directory,
        )
        b.startup_ms = {k: bench.summarize([1.0] * 5) for k in ("go", "rust")}
        return b

    def png_of(self, directory, name, pam_name, tweak=False):
        img = quality.pam_to_image(quality.parse_pam(read_bytes(os.path.join(CORPUS, pam_name))))
        if tweak:
            img.putpixel((3, 3), (255 - img.getpixel((3, 3))[0], 0, 0))
        path = os.path.join(directory, name)
        img.save(path, "PNG")
        return path

    def test_a_lossless_output_that_differs_by_one_pixel_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            good = self.png_of(d, "good.png", "photo.pam")
            bad = self.png_of(d, "bad.png", "photo.pam", tweak=True)
            b = self.benchmark(d, good, bad)
            task = bench.Task("Encode PNG [photo.pam]", "encode", "png", "lossless", os.path.join(CORPUS, "photo.pam"))
            with self.assertRaises(bench.TaskFailure) as ctx:
                b.benchmark_task(task)
            self.assertEqual(ctx.exception.engine, "rust")
            self.assertIn("recusada", ctx.exception.message)

    def test_a_lossy_output_of_the_wrong_picture_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            good = self.png_of(d, "good.png", "photo.pam")
            other = os.path.join(d, "other.png")
            quality.pam_to_image(quality.parse_pam(read_bytes(os.path.join(CORPUS, "screenshot.pam")))).save(other, "PNG")
            b = self.benchmark(d, good, other)
            # JPEG pedido, mas o engine falso devolve PNG: o decoder de referência recusa o formato
            task = bench.Task("Encode JPEG [photo.pam]", "encode", "jpeg", "lossy", os.path.join(CORPUS, "photo.pam"))
            with self.assertRaises(bench.TaskFailure):
                b.benchmark_task(task)

    def test_correct_outputs_are_accepted_and_report_exact(self):
        with tempfile.TemporaryDirectory() as d:
            good = self.png_of(d, "good.png", "photo.pam")
            b = self.benchmark(d, good, good)
            task = bench.Task("Encode PNG [photo.pam]", "encode", "png", "lossless", os.path.join(CORPUS, "photo.pam"))
            result = b.benchmark_task(task)
            self.assertTrue(result["go"]["quality"]["exact"])
            self.assertTrue(result["rust"]["quality"]["validated"])

    def test_a_failing_extra_engine_does_not_drop_the_duel(self):
        with tempfile.TemporaryDirectory() as d:
            good = self.png_of(d, "good.png", "photo.pam")
            bad = self.png_of(d, "bad.png", "photo.pam", tweak=True)
            b = self.benchmark(d, good, good)
            b.extras = [bench.Engine("cpp", self.make_engine(d, "cpp", bad), "http://localhost:1/run")]
            b.engines = b.duel + b.extras
            b.startup_ms["cpp"] = bench.summarize([1.0] * 5)
            task = bench.Task("Encode PNG [photo.pam]", "encode", "png", "lossless", os.path.join(CORPUS, "photo.pam"))
            b.results = [b.benchmark_task(task)]
            b.export_reports(d)
            markdown = read_bytes(os.path.join(d, "PODIUM.md")).decode()
        self.assertTrue(b.results[0]["rust"]["quality"]["exact"])
        self.assertEqual([f["engine"] for f in b.failures], ["cpp"])
        self.assertIn("falhou", markdown)


def engines_result(**medians):
    """Resultado de uma tarefa; None marca um engine que não suporta a tarefa."""
    result = {"op": "encode", "metric": "wall_ms"}
    for key, median in medians.items():
        result[key] = {"supported": False} if median is None else {"wall_ms": stats(median)}
    return result


class ExtraEngineTests(unittest.TestCase):
    KEYS = ["go", "rust", "cpp"]

    def test_ranking_only_uses_tasks_every_engine_completed(self):
        # Na segunda tarefa o C++ não participa; contá-la daria ao Rust uma vitória sem adversário.
        results = [engines_result(go=20, rust=10, cpp=5), engines_result(go=20, rust=10, cpp=None)]
        ranking = bench.rank_engines(results, self.KEYS)
        self.assertEqual([r["engine"] for r in ranking], ["cpp", "rust", "go"])
        self.assertEqual([r["tasks"] for r in ranking], [1, 1, 1])
        self.assertEqual([r["wins"] for r in ranking], [1, 0, 0])
        self.assertAlmostEqual(ranking[2]["geomean_slowdown"], 4.0)

    def test_a_tie_with_any_engine_is_not_a_win(self):
        result = engines_result(go=10, rust=30, cpp=11)
        result["go"]["wall_ms"] = stats(10, 9, 12)
        self.assertIsNone(bench.fastest_engine(result, self.KEYS))

    def test_extra_engines_never_enter_the_duel_scoreboard(self):
        b = bench.ArenaBenchmark(validate=False, equal_quality=False, extra_engines=["python", "cpp"])
        self.assertEqual([e.key for e in b.duel], ["go", "rust"])
        self.assertEqual([e.key for e in b.engines], ["go", "rust", "cpp", "python"])
        self.assertEqual([e.key for e in bench.ArenaBenchmark(validate=False).engines], ["go", "rust"])

    def test_portable_tier_only_asks_the_extras_for_png(self):
        b = bench.ArenaBenchmark(validate=False, tier="portable", extra_engines=["cpp", "python"])
        png = bench.Task("t", "encode", "png", "lossless", "x")
        to_webp = bench.Task("t", "transcode", "png", "lossy", "x", "webp")
        for key in bench.EXTRA_ENGINES:
            self.assertTrue(b.engine_supports_impl(key, png))
            self.assertFalse(b.engine_supports_impl(key, to_webp))
        python = b.engines[-1]
        self.assertEqual(b.engine_request_args(python, png, 75, 4)[1]["impl"], "pure")


class VariantTests(unittest.TestCase):
    def test_variants_request_their_own_codecs(self):
        b = bench.ArenaBenchmark(mode="http", validate=False, variants={k: "http://x/run" for k in bench.VARIANTS})
        jpeg = bench.Task("e", "encode", "jpeg", "lossy", "i.pam")
        analyze = bench.Task("a", "analyze", "pam", "lossless", "i.pam")
        impl = {
            e.key: [b.engine_request_args(e, t, 75, 4)[1].get("impl") for t in (jpeg, analyze)] for e in b.variants
        }
        self.assertEqual(impl["go-hybrid"], ["hybrid", None])
        self.assertEqual(impl["rust-hybrid"], ["hybrid", None])
        self.assertEqual(impl["go-nopgo"], [None, None])
        self.assertEqual(impl["python-pure"], ["pure", "pure"])

    def test_png_only_variants_skip_other_formats(self):
        b = bench.ArenaBenchmark(validate=False)
        png = bench.Task("e", "encode", "png", "lossless", "i.pam")
        to_webp = bench.Task("t", "transcode", "png", "lossy", "i.png", "webp")
        self.assertTrue(b.engine_supports_impl("cpp-portable", png))
        self.assertFalse(b.engine_supports_impl("cpp-portable", to_webp))
        self.assertTrue(b.engine_supports_impl("cpp-clang", to_webp))


class FailureReportingTests(unittest.TestCase):
    def make(self):
        b = bench.ArenaBenchmark(validate=False, equal_quality=False)
        b.results = []
        return b

    def test_failures_reach_the_json_and_markdown_reports(self):
        b = self.make()
        b.record_failure("Encode AVIF Lossy [photo.pam]", bench.TaskFailure("rust", "saída recusada: PSNR 12.00 dB | baixo"))
        with tempfile.TemporaryDirectory() as d:
            b.export_reports(d)
            with open(os.path.join(d, "benchmark_results.json")) as f:
                report = json.load(f)
            with open(os.path.join(d, "PODIUM.md")) as f:
                markdown = f.read()
        self.assertEqual(report["failures"][0]["engine"], "rust")
        self.assertIn("Falhas", markdown)
        self.assertIn("Encode AVIF Lossy [photo.pam]", markdown)
        self.assertIn("PSNR 12.00 dB \\| baixo", markdown)  # o pipe é escapado para não quebrar a tabela

    def test_exit_code_is_nonzero_when_a_task_failed(self):
        def fake_suite(self_):
            self_.record_failure("Decode JXL [photo.jxl]", bench.TaskFailure("go", "boom"))
            self_.results = []
            return []

        with tempfile.TemporaryDirectory() as d, mock.patch.object(bench.ArenaBenchmark, "run_suite", fake_suite):
            argv = ["benchmark_arena.py", "--no-validate", "--output-dir", d]
            with mock.patch.object(sys, "argv", argv):
                self.assertEqual(bench.main(), 1)
            with mock.patch.object(sys, "argv", argv + ["--allow-failures"]):
                self.assertEqual(bench.main(), 0)


class TmpDirTests(unittest.TestCase):
    def test_explicit_env_wins_then_tmpfs_then_default(self):
        with tempfile.TemporaryDirectory() as tmpfs:
            arena = {"benchmarks": {"tmpfs_path": tmpfs}}
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("ARENA_TMPDIR", None)
                self.assertEqual(bench.default_tmp_dir(arena), tmpfs)
                self.assertIsNone(bench.default_tmp_dir({"benchmarks": {"tmpfs_path": "/definitely/not/here"}}))
            with mock.patch.dict(os.environ, {"ARENA_TMPDIR": "/somewhere"}):
                self.assertEqual(bench.default_tmp_dir(arena), "/somewhere")


class ResizeValidationTests(unittest.TestCase):
    @unittest.skipUnless(HAS_PILLOW, "requer Pillow")
    def test_validate_resize_dimensions_and_psnr(self):
        from PIL import Image
        img = Image.new("RGB", (100, 100), color=(128, 64, 32))
        resized = img.resize((50, 50), Image.Resampling.LANCZOS)
        # Identical dimensions and identical oracle should pass with inf or very high PSNR
        score = quality.validate_resize(img, resized, 50, 50, "lanczos3", min_psnr=30.0)
        self.assertGreaterEqual(score, 30.0)

        # Wrong dimensions should raise ValidationError
        with self.assertRaises(quality.ValidationError):
            quality.validate_resize(img, resized, 60, 50, "lanczos3")

        # Heavily degraded should fail PSNR floor
        degraded = Image.new("RGB", (50, 50), color=(0, 0, 0))
        with self.assertRaises(quality.ValidationError):
            quality.validate_resize(img, degraded, 50, 50, "lanczos3", min_psnr=30.0)


class SeamCarvingTests(unittest.TestCase):
    def test_seam_carving_validation_accepts_expected_dims(self):
        b = bench.ArenaBenchmark(validate=False, equal_quality=False)
        b.validate = True
        # Create a valid 350x300 PAM
        header = b"P7\nWIDTH 350\nHEIGHT 300\nDEPTH 3\nMAXVAL 255\nTUPLTYPE RGB\nENDHDR\n"
        pam_data = header + (b"\x00" * (350 * 300 * 3))
        task = bench.Task("Seam Carving", "seam_carving", "pam", "lossless", "/fake", target_w=350, target_h=300)
        res = b.validate_output(task, pam_data)
        self.assertTrue(res["validated"])

    def test_seam_carving_validation_rejects_wrong_dims(self):
        b = bench.ArenaBenchmark(validate=False, equal_quality=False)
        b.validate = True
        header = b"P7\nWIDTH 400\nHEIGHT 300\nDEPTH 3\nMAXVAL 255\nTUPLTYPE RGB\nENDHDR\n"
        pam_data = header + (b"\x00" * (400 * 300 * 3))
        task = bench.Task("Seam Carving", "seam_carving", "pam", "lossless", "/fake", target_w=350, target_h=300)
        with self.assertRaises(quality.ValidationError):
            b.validate_output(task, pam_data)


class ScorecardStatusTests(unittest.TestCase):
    def test_operations_status_in_reports(self):
        b = bench.ArenaBenchmark(validate=False, equal_quality=False)
        self.assertTrue(b.engine_supports_op("go", "seam_carving"))
        self.assertFalse(b.engine_supports_op("rust", "seam_carving"))
        with tempfile.TemporaryDirectory() as d:
            b.export_reports(d)
            with open(os.path.join(d, "benchmark_results.json")) as f:
                report = json.load(f)
            self.assertIn("scorecard", report)
            self.assertEqual(report["scorecard"]["seam_carving"]["go"], "supported")
            self.assertEqual(report["scorecard"]["seam_carving"]["rust"], "unsupported")

            with open(os.path.join(d, "PODIUM.md")) as f:
                md = f.read()
            self.assertIn("Matriz de Suporte por Operação", md)
            self.assertIn("seam_carving", md)


class TierAndMultiImplTests(unittest.TestCase):
    def test_portable_tier_forces_gowebp(self):
        b_port = bench.ArenaBenchmark(tier="portable", validate=False, equal_quality=False)
        tasks = b_port.build_tasks()
        webp_tasks = [t for t in tasks if t.fmt == "webp"]
        self.assertGreater(len(webp_tasks), 0)
        for t in webp_tasks:
            self.assertEqual(t.impl, "gowebp")

        b_accel = bench.ArenaBenchmark(tier="accelerated", validate=False, equal_quality=False)
        tasks_accel = b_accel.build_tasks()
        webp_tasks_accel = [t for t in tasks_accel if t.fmt == "webp"]
        for t in webp_tasks_accel:
            self.assertIsNone(t.impl)

    def test_all_impls_adds_multi_impl_tasks(self):
        b = bench.ArenaBenchmark(all_impls=True, validate=False, equal_quality=False)
        tasks = b.build_tasks()
        impls = {t.impl for t in tasks if t.impl is not None}
        self.assertIn("deepteams", impls)
        self.assertIn("gowebp", impls)
        self.assertIn("jpegn", impls)
        self.assertIn("xdraw", impls)
        self.assertIn("imaging", impls)
        self.assertIn("fast_image_resize", impls)
        self.assertIn("image", impls)

    def test_scorecard_and_intra_results_in_reports(self):
        b = bench.ArenaBenchmark(tier="portable", all_impls=True, validate=False, equal_quality=False)
        b.intra_results = [
            {
                "language": "Go",
                "operation": "WebP Encode Lossy",
                "impl_a": "deepteams",
                "impl_b": "gowebp",
                "time_a_ms": 15.2,
                "time_b_ms": 28.4,
                "winner": "deepteams",
                "speedup": 1.87,
            }
        ]
        with tempfile.TemporaryDirectory() as d:
            b.export_reports(d)
            scorecard_path = os.path.join(d, "MATURITY_SCORECARD.md")
            self.assertTrue(os.path.exists(scorecard_path))
            with open(scorecard_path, "r", encoding="utf-8") as f:
                scorecard_content = f.read()

            self.assertIn("Matriz de Capacidades", scorecard_content)
            self.assertIn("Análise de Risco de Licenciamento", scorecard_content)
            self.assertIn("AGPL-3.0", scorecard_content)
            self.assertIn("Seção 13", scorecard_content)
            self.assertIn("Resiliência contra Arquivos Corrompidos", scorecard_content)
            self.assertIn("Tiers de Pureza e Maturidade", scorecard_content)
            self.assertIn("PORTABLE", scorecard_content)
            self.assertIn("Comparações Intra-Linguagem", scorecard_content)
            self.assertIn("deepteams", scorecard_content)

            with open(os.path.join(d, "benchmark_results.json")) as f:
                report = json.load(f)
            self.assertEqual(report["metadata"]["tier"], "portable")
            self.assertTrue(report["metadata"]["all_impls"])
            self.assertEqual(len(report["intra_language_comparisons"]), 1)
            self.assertEqual(report["intra_language_comparisons"][0]["winner"], "deepteams")

            with open(os.path.join(d, "PODIUM.md")) as f:
                podium_content = f.read()
            self.assertIn("Comparações Intra-Linguagem", podium_content)
            self.assertIn("deepteams", podium_content)

    def test_rust_supports_gowebp_for_decode(self):
        b = bench.ArenaBenchmark(validate=False, equal_quality=False)
        t = bench.Task("Decode WebP (gowebp)", "decode", "webp", "lossy", "dummy.webp", impl="gowebp")
        self.assertTrue(b.engine_supports_impl("rust", t))

    def test_validate_output_resize_and_filter(self):
        b = bench.ArenaBenchmark(validate=False, equal_quality=False)
        b.validate = True
        t_resize = bench.Task("Resize", "resize", "pam", "lossless", os.path.join(CORPUS, "photo.pam"), target_w=256, target_h=256)

        pam_header = b"P7\nWIDTH 256\nHEIGHT 256\nDEPTH 3\nMAXVAL 255\nTUPLTYPE RGB\nENDHDR\n"
        valid_pam = pam_header + bytes(256 * 256 * 3)
        with mock.patch.object(quality, "validate_resize", return_value=35.0):
            res = b.validate_output(t_resize, valid_pam)
            self.assertTrue(res["validated"])

        bad_pam = b"P7\nWIDTH 128\nHEIGHT 128\nDEPTH 3\nMAXVAL 255\nTUPLTYPE RGB\nENDHDR\n" + bytes(128 * 128 * 3)
        with self.assertRaises(quality.ValidationError):
            b.validate_output(t_resize, bad_pam)

        t_filter = bench.Task("Filter", "filter", "pam", "lossless", os.path.join(CORPUS, "photo.pam"), filter_name="blur")
        filter_header = b"P7\nWIDTH 512\nHEIGHT 512\nDEPTH 3\nMAXVAL 255\nTUPLTYPE RGB\nENDHDR\n"
        valid_filter_pam = filter_header + bytes(512 * 512 * 3)
        res_filter = b.validate_output(t_filter, valid_filter_pam)
        self.assertTrue(res_filter["validated"])

    def test_validate_resize_calls_rgb_psnr(self):
        class DummyImage:
            size = (50, 50)
            mode = "RGB"
            def resize(self, size, resample=None):
                return self
            def convert(self, mode):
                return self

        with mock.patch.object(quality, "Image", DummyImage):
            with mock.patch.object(quality, "rgb_psnr", return_value=35.0) as mock_psnr:
                score = quality.validate_resize(DummyImage(), DummyImage(), 50, 50, "lanczos3", min_psnr=30.0)
                self.assertEqual(score, 35.0)
                mock_psnr.assert_called_once()



class DashboardDataTests(unittest.TestCase):
    @staticmethod
    def task(**engines):
        return {"task": "t", "op": "encode", "format": "png", "mode": "lossless", "image": "i", "mp": 1.0,
                "metric": "codec_ms", **engines}

    @staticmethod
    def prepare(results, **metadata):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "benchmark_results.json")
            with open(src, "w") as f:
                json.dump({"metadata": metadata, "results": results}, f)
            subprocess.run([sys.executable, PREPARE_DASHBOARD, src, d + "/out"], check=True, stdout=subprocess.DEVNULL)
            return json.loads(read_bytes(d + "/out/metadata.json")), json.loads(read_bytes(d + "/out/results.json"))

    def test_variants_reach_the_site_and_do_not_tie_with_their_own_language(self):
        slow, fast, near = ({"codec_ms": stats(*t)} for t in ((20.0,), (5.0, 4.8, 5.2), (5.1, 4.9, 5.3)))
        _, rows = self.prepare([
            self.task(go=slow, rust=slow, cpp=near, **{"cpp-clang": fast, "cpp-portable": {"supported": False}}),
            self.task(go=slow, rust=slow, cpp=slow, **{"cpp-clang": near, "rust-hybrid": fast}),
        ])
        first, second = ([r for r in rows if r["task_id"] == i] for i in (1, 2))
        self.assertEqual([(r["impl_id"], r["lib"]) for r in first],
                         [("go:accelerated:stable:padrao", "PGO"), ("rust:accelerated:stable:padrao", "padrão"),
                          ("cpp:hybrid:stable:padrao", "GCC"), ("cpp:hybrid:stable:clang", "Clang")])
        self.assertEqual({r["winner"] for r in first}, {"cpp:hybrid:stable:clang"})
        self.assertEqual({r["winner"] for r in second}, {"empate"})

    def test_every_measured_engine_reaches_the_site(self):
        slow, fast = {"codec_ms": stats(20.0)}, {"codec_ms": stats(5.0)}
        metadata, rows = self.prepare([
            self.task(go=slow, rust=slow, cpp=fast, python={"supported": False}),
            self.task(go=slow, rust=fast, cpp=fast, python=slow),
        ])
        self.assertEqual([lang["id"] for lang in metadata["languages"]], ["go", "rust", "cpp", "python"])
        self.assertEqual([(r["task_id"], r["language"]) for r in rows],
                         [(1, "go"), (1, "rust"), (1, "cpp"), (2, "go"), (2, "rust"), (2, "cpp"), (2, "python")])
        self.assertEqual([r["winner"] for r in rows], ["cpp:hybrid:stable:padrao"] * 3 + ["empate"] * 4)
        self.assertEqual([r["rel_time"] for r in rows[:3]], [4.0, 4.0, 1.0])

    def test_summary_comes_from_the_results(self):
        results = [
            self.task(go={"codec_ms": stats(go_ms)}, rust={"codec_ms": stats(rust_ms)})
            for go_ms, rust_ms in ((80.0, 10.0), (10.0, 20.0))
        ]
        metadata, _ = self.prepare(results, iterations=7)
        self.assertEqual(metadata["summary"]["global_geomean"], 2.0)
        self.assertEqual(metadata["iterations"], 7)


if __name__ == "__main__":
    unittest.main()

