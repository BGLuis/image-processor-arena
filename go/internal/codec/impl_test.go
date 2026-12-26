package codec

import (
	"bytes"
	"math"
	"testing"
)

// The alternative implementations are compared against the default ones in the benchmark, which is
// only fair when both deliver the same quality.
func TestJPEGNMatchesTheStdlibQuality(t *testing.T) {
	for name := range minPSNR {
		t.Run(name, func(t *testing.T) {
			img := loadCorpusPAM(t, name)
			psnr := map[string]float64{}
			for _, impl := range []string{"stdlib", "jpegn"} {
				var buf bytes.Buffer
				if err := Encode(&buf, img, Params{Format: "jpeg", Q: 75, Impl: impl}); err != nil {
					t.Fatalf("%s encode: %v", impl, err)
				}
				decoded, err := Decode(bytes.NewReader(buf.Bytes()), "jpeg", "stdlib")
				if err != nil {
					t.Fatalf("%s decode: %v", impl, err)
				}
				psnr[impl] = rgbPSNR(img, decoded)

				alternative, err := Decode(bytes.NewReader(buf.Bytes()), "jpeg", "jpegn")
				if err != nil {
					t.Fatalf("jpegn decode of the %s file: %v", impl, err)
				}
				if p := rgbPSNR(decoded, alternative); p < 40 {
					t.Errorf("the decoders disagree on the %s file: %.2f dB", impl, p)
				}
			}
			if math.Abs(psnr["stdlib"]-psnr["jpegn"]) > 0.5 {
				t.Errorf("PSNR: stdlib %.2f dB, jpegn %.2f dB", psnr["stdlib"], psnr["jpegn"])
			}
		})
	}
}

func TestDeepteamsLosslessIsPixelExact(t *testing.T) {
	for _, name := range []string{"photo", "screenshot", "illustration", "alpha"} {
		t.Run(name, func(t *testing.T) {
			img := loadCorpusPAM(t, name)
			var buf bytes.Buffer
			if err := Encode(&buf, img, Params{Format: "webp", Mode: ModeLossless, Impl: "deepteams"}); err != nil {
				t.Fatal(err)
			}
			for _, impl := range []string{"deepteams", "ximage"} {
				decoded, err := Decode(bytes.NewReader(buf.Bytes()), "webp", impl)
				if err != nil {
					t.Fatalf("%s decode: %v", impl, err)
				}
				if diff := countChannelDiffs(t, img, decoded); diff != 0 {
					t.Errorf("%s: %d channel bytes differ", impl, diff)
				}
			}
		})
	}
}
