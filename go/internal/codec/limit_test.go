package codec

import (
	"bytes"
	"encoding/binary"
	"errors"
	"os"
	"testing"

	"github.com/image-processor-arena/go/internal/pam"
)

// A few hundred KB of PNG can declare hundreds of megapixels, so the ceiling has to hold for
// compressed input too, not only for PAM.
func TestDecodeLimitAppliesToEveryCompressedFormat(t *testing.T) {
	const pixels = 512 * 512
	for format, file := range map[string]string{
		"png": "photo.png", "jpeg": "photo.jpg", "webp": "photo.webp", "avif": "photo.avif", "jxl": "photo.jxl",
	} {
		t.Run(format, func(t *testing.T) {
			data, err := os.ReadFile("../../../harness/fixtures/corpus/" + file)
			if err != nil {
				t.Fatal(err)
			}
			if _, err := DecodeLimit(bytes.NewReader(data), format, pixels-1); !errors.Is(err, pam.ErrTooLarge) {
				t.Errorf("one pixel above the limit: got %v, want pam.ErrTooLarge", err)
			}
			if _, err := DecodeLimit(bytes.NewReader(data), format, pixels); err != nil {
				t.Errorf("exactly at the limit: %v", err)
			}
		})
	}
}

func riffChunk(id string, body []byte) []byte {
	out := binary.LittleEndian.AppendUint32([]byte(id), uint32(len(body)))
	out = append(out, body...)
	if len(body)%2 == 1 {
		out = append(out, 0)
	}
	return out
}

func TestDecodeLimitIgnoresAWebPCanvasSmallerThanTheBitstream(t *testing.T) {
	const side = 16383
	canvas1x1 := riffChunk("VP8X", make([]byte, 10))
	vp8l := binary.LittleEndian.AppendUint32([]byte{0x2f}, (side-1)|(side-1)<<14)
	vp8 := []byte{0, 0, 0, 0x9d, 0x01, 0x2a}
	vp8 = binary.LittleEndian.AppendUint16(vp8, side)
	vp8 = binary.LittleEndian.AppendUint16(vp8, side)

	for name, bitstream := range map[string][]byte{"VP8L": vp8l, "VP8 ": vp8} {
		t.Run(name, func(t *testing.T) {
			payload := append([]byte("WEBP"), canvas1x1...)
			payload = append(payload, riffChunk(name, bitstream)...)
			if _, err := Decode(bytes.NewReader(riffChunk("RIFF", payload)), "webp"); !errors.Is(err, pam.ErrTooLarge) {
				t.Fatalf("got %v, want pam.ErrTooLarge", err)
			}
		})
	}
}
