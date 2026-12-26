package codec

import (
	"bytes"
	"encoding/binary"
	"errors"
	"image"
	"os"
	"slices"
	"testing"

	goavif "github.com/KarpelesLab/goavif"
	"github.com/KarpelesLab/goavif/isobmff"
	"github.com/gen2brain/gav1d/av1"
	genjxl "github.com/gen2brain/jxl"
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

// shrinkISPE rewrites every declared width x height of an AVIF to side x side, leaving the coded frames alone.
func shrinkISPE(t *testing.T, data []byte, width, height, side uint32) []byte {
	t.Helper()
	box := func(w, h uint32) []byte {
		b := append([]byte("ispe"), 0, 0, 0, 0)
		return binary.BigEndian.AppendUint32(binary.BigEndian.AppendUint32(b, w), h)
	}
	if !bytes.Contains(data, box(width, height)) {
		t.Fatalf("no ispe of %dx%d", width, height)
	}
	return bytes.ReplaceAll(data, box(width, height), box(side, side))
}

func TestDecodeLimitIgnoresAnAVIFDeclaredSizeSmallerThanTheFrames(t *testing.T) {
	const side = 16
	photo, err := os.ReadFile("../../../harness/fixtures/corpus/photo.avif")
	if err != nil {
		t.Fatal(err)
	}
	tile := image.NewNRGBA(image.Rect(0, 0, 64, 64))
	var frame bytes.Buffer
	if err := goavif.Encode(&frame, tile, &goavif.Options{Quality: 50}); err != nil {
		t.Fatal(err)
	}
	var grid bytes.Buffer
	if err := goavif.EncodeGrid(&grid, []image.Image{tile, tile, tile, tile}, 2, 2, 128, 128, &goavif.Options{Quality: 50}); err != nil {
		t.Fatal(err)
	}

	for name, tc := range map[string]struct {
		data      []byte
		maxPixels int
		impls     []string
	}{
		// gav1d and goavif reject each other's single-frame files, so each one gets its own.
		"gav1d frame":  {shrinkISPE(t, photo, 512, 512, side), 512*512 - 1, []string{"default", "gav1d"}},
		"goavif frame": {shrinkISPE(t, frame.Bytes(), 64, 64, side), 64*64 - 1, []string{"default", "goavif"}},
		"grid":         {shrinkISPE(t, grid.Bytes(), 128, 128, side), 128*128 - 1, []string{"default", "gav1d", "goavif"}},
	} {
		if err := checkPixels(tc.data, "avif", tc.maxPixels); err != nil {
			t.Fatalf("%s: the header check alone should not see the real size: %v", name, err)
		}
		for _, impl := range tc.impls {
			t.Run(name+"/"+impl, func(t *testing.T) {
				_, err := DecodeLimit(bytes.NewReader(tc.data), "avif", tc.maxPixels, impl)
				if !errors.Is(err, pam.ErrTooLarge) && !errors.Is(err, av1.ErrFrameTooLarge) {
					t.Errorf("above the limit: got %v, want a size error", err)
				}
				if _, err := DecodeLimit(bytes.NewReader(tc.data), "avif", tc.maxPixels+1, impl); err != nil {
					t.Errorf("exactly at the limit: %v", err)
				}
			})
		}
	}
}

type bitWriter struct {
	out  []byte
	bits int
}

func (w *bitWriter) put(value uint32, n int) {
	for i := range n {
		if w.bits%8 == 0 {
			w.out = append(w.out, 0)
		}
		w.out[len(w.out)-1] |= byte(value>>i&1) << (w.bits % 8)
		w.bits++
	}
}

func TestDecodeLimitIgnoresAJXLImageSmallerThanItsFrame(t *testing.T) {
	const frameSide = 16384
	w := &bitWriter{out: []byte{0xff, 0x0a}, bits: 16}
	w.put(1, 1) // SizeHeader: small, 8x8 with ratio 1:1
	w.put(0, 5)
	w.put(1, 3)
	w.put(1, 1) // default ImageMetadata
	w.put(1, 1) // default CustomTransformData
	w.put(0, (8-w.bits%8)%8)
	w.put(0, 1+2+1+2+2) // FrameHeader: not default, regular, VarDCT, no flags, no upsampling
	w.put(3, 3)         // default quantisation matrix scales
	w.put(2, 3)
	w.put(0, 2) // one pass
	w.put(1, 1) // have_crop
	w.put(0, 2*(2+8))
	for range 2 {
		w.put(2, 2)
		w.put(frameSide-2304, 14)
	}
	data := append(w.out, make([]byte, 64)...)

	if err := checkPixels(data, "jxl", pam.DefaultMaxPixels); err != nil {
		t.Fatalf("the header check alone should not see the frame size: %v", err)
	}
	if _, err := Decode(bytes.NewReader(data), "jxl"); !errors.Is(err, genjxl.ErrFrameTooLarge) {
		t.Fatalf("got %v, want genjxl.ErrFrameTooLarge", err)
	}
}

func TestDecodeLimitCountsEveryFrameOfAnAVIFItem(t *testing.T) {
	const pixels = 512 * 512
	photo, err := os.ReadFile("../../../harness/fixtures/corpus/photo.avif")
	if err != nil {
		t.Fatal(err)
	}
	// Each copy of the coded data is one more shown key frame.
	repeat := func(frames int) []byte {
		return editAVIF(t, photo, func(ct *isobmff.Container, iloc *isobmff.Iloc) {
			ct.Mdat.Data = bytes.Repeat(ct.Mdat.Data, frames)
			iloc.Items[0].Extents[0].Length *= uint64(frames)
		})
	}
	data := repeat(3)
	if _, err := DecodeLimit(bytes.NewReader(data), "avif", 3*pixels-1); !errors.Is(err, av1.ErrFrameTooLarge) {
		t.Errorf("three frames above the limit: got %v, want av1.ErrFrameTooLarge", err)
	}
	if _, err := DecodeLimit(bytes.NewReader(data), "avif", 3*pixels); err != nil {
		t.Errorf("three frames exactly at the limit: %v", err)
	}
	if _, err := Decode(bytes.NewReader(repeat(avifFrameCap+1)), "avif"); !errors.Is(err, pam.ErrTooLarge) {
		t.Errorf("more frames than AV1 layers: got %v, want pam.ErrTooLarge", err)
	}
}

func TestAVIFReadBudgetCountsTheAlphaOfRepeatedTiles(t *testing.T) {
	const alphaSize, repeats = 1 << 20, avifMinReadBudget >> 20
	tile := image.NewNRGBA(image.Rect(0, 0, 64, 64))
	var grid bytes.Buffer
	if err := goavif.EncodeGrid(&grid, []image.Image{tile}, 1, 1, 64, 64, &goavif.Options{Quality: 50}); err != nil {
		t.Fatal(err)
	}
	build := func(withAlpha bool) []byte {
		return editAVIF(t, grid.Bytes(), func(ct *isobmff.Container, iloc *isobmff.Iloc) {
			const alphaID = 999
			alpha := isobmff.IlocExtent{Offset: uint64(len(ct.Mdat.Data)), Length: alphaSize}
			ct.Mdat.Data = append(ct.Mdat.Data, make([]byte, alphaSize)...)
			iloc.Items = append(iloc.Items, isobmff.IlocItem{ItemID: alphaID, Extents: []isobmff.IlocExtent{alpha}})
			for _, child := range ct.Meta.Children {
				if iref, ok := child.(*isobmff.Iref); ok {
					tileID := iref.Entries[0].ToIDs[0]
					iref.Entries[0].ToIDs = slices.Repeat([]uint32{tileID}, repeats)
					if withAlpha {
						iref.Entries = append(iref.Entries, isobmff.IrefEntry{Type: isobmff.TypeAuxl, FromID: alphaID, ToIDs: []uint32{tileID}})
					}
				}
			}
		})
	}
	if _, err := avifMaxFrames(build(false)); err != nil {
		t.Errorf("small repeated tile: %v", err)
	}
	if _, err := avifMaxFrames(build(true)); !errors.Is(err, errAVIFReadBudget) {
		t.Errorf("repeated tile with a large alpha: got %v, want errAVIFReadBudget", err)
	}
}

func TestDecodeRefusesAVIFItemsThatReuseTheFileOverAndOver(t *testing.T) {
	photo, err := os.ReadFile("../../../harness/fixtures/corpus/photo.avif")
	if err != nil {
		t.Fatal(err)
	}
	data := editAVIF(t, photo, func(_ *isobmff.Container, iloc *isobmff.Iloc) {
		extent := iloc.Items[0].Extents[0]
		for id := uint32(2); uint64(id)*extent.Length <= avifMinReadBudget+uint64(2*len(photo)); id++ {
			iloc.Items = append(iloc.Items, isobmff.IlocItem{ItemID: id, Extents: []isobmff.IlocExtent{extent}})
		}
	})
	for _, impl := range []string{"default", "gav1d", "goavif"} {
		if _, err := Decode(bytes.NewReader(data), "avif", impl); !errors.Is(err, errAVIFReadBudget) {
			t.Errorf("%s: got %v, want errAVIFReadBudget", impl, err)
		}
	}
}

func TestCheckGoavifFramesStopsAtAnUnreadableTile(t *testing.T) {
	tile := image.NewNRGBA(image.Rect(0, 0, 64, 64))
	var grid bytes.Buffer
	if err := goavif.EncodeGrid(&grid, []image.Image{tile, tile}, 1, 2, 128, 64, &goavif.Options{Quality: 50}); err != nil {
		t.Fatal(err)
	}
	if err := checkGoavifFrames(grid.Bytes(), pam.DefaultMaxPixels); err != nil {
		t.Fatalf("valid grid: %v", err)
	}
	data := editAVIF(t, grid.Bytes(), func(ct *isobmff.Container, _ *isobmff.Iloc) {
		for _, child := range ct.Meta.Children {
			if iref, ok := child.(*isobmff.Iref); ok {
				iref.Entries[0].ToIDs[1] = 999
			}
		}
	})
	if err := checkGoavifFrames(data, pam.DefaultMaxPixels); err == nil {
		t.Error("a grid with a missing tile passed the check")
	}
}

func editAVIF(t *testing.T, data []byte, edit func(*isobmff.Container, *isobmff.Iloc)) []byte {
	t.Helper()
	ct, err := isobmff.ParseContainer(data)
	if err != nil {
		t.Fatal(err)
	}
	ct.ResetIlocOffsets() // Encode expects offsets relative to mdat
	for _, child := range ct.Meta.Children {
		if iloc, ok := child.(*isobmff.Iloc); ok {
			edit(ct, iloc)
		}
	}
	out, err := ct.Encode()
	if err != nil {
		t.Fatal(err)
	}
	return out
}
