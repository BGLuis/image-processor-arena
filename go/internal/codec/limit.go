package codec

import (
	"bytes"
	"encoding/binary"
	"errors"
	"fmt"
	"image"
	"image/jpeg"
	"image/png"
	"io"
	"maps"
	"slices"

	goavif "github.com/KarpelesLab/goavif"
	"github.com/KarpelesLab/goavif/av1/obu"
	"github.com/KarpelesLab/goavif/isobmff"
	gav1davif "github.com/gen2brain/gav1d/avif"
	genjxl "github.com/gen2brain/jxl"
	"github.com/image-processor-arena/go/internal/pam"
)

var configReaders = map[string][]func(io.Reader) (image.Config, error){
	"png":  {png.DecodeConfig},
	"jpeg": {jpeg.DecodeConfig},
	"webp": {webpConfig},
	"avif": {gav1davif.DecodeConfig, goavif.DecodeConfig},
	"jxl":  {genjxl.DecodeConfig},
}

// checkPixels refuses an image whose header declares more than maxPixels, before any decoder
// allocates the raster. A header nobody can read is refused too.
func checkPixels(data []byte, format string, maxPixels int) error {
	var cfg image.Config
	err := error(ErrUnsupportedFormat)
	for _, read := range configReaders[format] {
		if cfg, err = read(bytes.NewReader(data)); err == nil {
			break
		}
	}
	if err != nil {
		return err
	}
	// Dividing instead of multiplying keeps the check itself free of int overflow.
	if cfg.Height > 0 && cfg.Width > maxPixels/cfg.Height {
		return fmt.Errorf("%w: %dx%d exceeds %d pixels", pam.ErrTooLarge, cfg.Width, cfg.Height, maxPixels)
	}
	return nil
}

// webpConfig returns the largest size declared by the VP8X canvas and by the VP8/VP8L bitstreams.
// The library DecodeConfig functions report only the canvas, but deepteams allocates from the
// bitstream, so a file with a small canvas and a huge bitstream would pass the limit.
func webpConfig(r io.Reader) (image.Config, error) {
	data, err := io.ReadAll(r)
	if err != nil {
		return image.Config{}, err
	}
	if len(data) < 12 || string(data[:4]) != "RIFF" || string(data[8:12]) != "WEBP" {
		return image.Config{}, errors.New("not a WebP file")
	}

	var cfg image.Config
	grow := func(w, h int) {
		cfg.Width, cfg.Height = max(cfg.Width, w), max(cfg.Height, h)
	}
	for rest := data[12:]; len(rest) >= 8; {
		size := int64(binary.LittleEndian.Uint32(rest[4:8]))
		body := rest[8:]
		switch string(rest[:4]) {
		case "VP8X":
			if len(body) >= 10 {
				grow(1+int(uint24(body[4:])), 1+int(uint24(body[7:])))
			}
		case "VP8 ":
			if len(body) >= 10 {
				grow(int(binary.LittleEndian.Uint16(body[6:])&0x3fff), int(binary.LittleEndian.Uint16(body[8:])&0x3fff))
			}
		case "VP8L":
			if len(body) >= 5 {
				dims := binary.LittleEndian.Uint32(body[1:])
				grow(1+int(dims&0x3fff), 1+int(dims>>14&0x3fff))
			}
		}
		next := size + size&1
		if next > int64(len(body)) {
			break
		}
		rest = body[next:]
	}
	if cfg.Width == 0 || cfg.Height == 0 {
		return image.Config{}, errors.New("WebP without image dimensions")
	}
	return cfg, nil
}

func uint24(b []byte) uint32 {
	return uint32(b[0]) | uint32(b[1])<<8 | uint32(b[2])<<16
}

// avifMinReadBudget lets small files repeat items, as a grid of identical tiles does.
const avifMinReadBudget = 64 << 20

// avifFrameCap is the most layers an AV1 image can have: 8 temporal times 4 spatial.
const avifFrameCap = 32

// avifMaxFrames returns the largest number of AV1 frames coded in one item, at least 1. It also
// refuses files whose items add up to far more bytes than the file has, because overlapping items
// make the decoders copy the same data over and over.
func avifMaxFrames(data []byte) (int, error) {
	ct, err := isobmff.ParseContainer(data)
	if err != nil {
		return 0, err
	}
	if ct.Meta == nil {
		return 0, errors.New("AVIF without a meta box")
	}

	var idat []byte
	var locations []isobmff.IlocItem
	var refs []isobmff.IrefEntry
	coded := make(map[uint32]bool)
	for _, child := range ct.Meta.Children {
		switch box := child.(type) {
		case *isobmff.Iloc:
			locations = append(locations, box.Items...)
		case *isobmff.Iinf:
			for _, entry := range box.Entries {
				if entry.ItemType == isobmff.FourCCOf("av01") {
					coded[entry.ItemID] = true
				}
			}
		case *isobmff.Iref:
			refs = append(refs, box.Entries...)
		case *isobmff.RawBox:
			if string(box.Type[:]) == "idat" {
				idat = box.Payload
			}
		}
	}
	for _, ref := range refs {
		// The decoders do not check the item type of an alpha plane.
		if ref.Type == isobmff.TypeAuxl {
			coded[ref.FromID] = true
		}
	}

	budget := max(4*uint64(len(data)), avifMinReadBudget)
	sizes := make(map[uint32]uint64, len(locations))
	frames := 1
	for _, item := range locations {
		if _, repeated := sizes[item.ItemID]; repeated {
			return 0, fmt.Errorf("AVIF item %d has two locations", item.ItemID)
		}
		source := data
		if item.ConstructionMethod != isobmff.ConstructionFileOffset {
			source = idat
		}
		var parts [][]byte
		var size uint64
		for _, extent := range item.Extents {
			start := item.BaseOffset + extent.Offset
			if start < item.BaseOffset || start > uint64(len(source)) || extent.Length > uint64(len(source))-start {
				return 0, fmt.Errorf("AVIF item %d is outside the file", item.ItemID)
			}
			part := source[start:]
			if extent.Length > 0 { // zero means up to the end
				part = part[:extent.Length]
			}
			if size += uint64(len(part)); size > budget {
				return 0, errAVIFReadBudget
			}
			parts = append(parts, part)
		}
		budget -= size
		sizes[item.ItemID] = size
		if coded[item.ItemID] {
			frames = max(frames, countAV1Frames(bytes.Join(parts, nil)))
		}
	}
	if frames > avifFrameCap {
		return 0, fmt.Errorf("%w: AVIF item with %d frames", pam.ErrTooLarge, frames)
	}

	// A tile is read again each time a grid repeats it, and so is its alpha plane.
	tileSizes := maps.Clone(sizes)
	for _, ref := range refs {
		if ref.Type == isobmff.TypeAuxl {
			for _, id := range ref.ToIDs {
				tileSizes[id] += sizes[ref.FromID]
			}
		}
	}
	for _, ref := range refs {
		if ref.Type != isobmff.TypeDimg {
			continue
		}
		for _, id := range ref.ToIDs {
			if tileSizes[id] > budget {
				return 0, errAVIFReadBudget
			}
			budget -= tileSizes[id]
		}
	}
	return frames, nil
}

var errAVIFReadBudget = errors.New("AVIF items overlap too much")

// countAV1Frames counts the frame headers in a sequence of OBUs, stopping where a decoder would fail.
func countAV1Frames(data []byte) int {
	frames := 0
	for len(data) > 0 {
		header := data[0]
		body := data[1:]
		if header&0x04 != 0 { // extension byte
			if len(body) == 0 {
				break
			}
			body = body[1:]
		}
		size := uint64(len(body))
		if header&0x02 != 0 { // explicit size
			value, n := binary.Uvarint(body)
			if n <= 0 || value > uint64(len(body)-n) {
				break
			}
			size, body = value, body[n:]
		}
		switch obu.Type(header >> 3 & 0x0f) {
		case obu.TypeFrame, obu.TypeFrameHeader, obu.TypeRedundantFrameHeader:
			frames++
		}
		data = body[size:]
	}
	return frames
}

// checkGoavifFrames bounds the frames goavif allocates, because the library has no limit of its own
// and the coded frames can be far larger than the size declared by the container. It covers what
// goavif.Decode reads: the primary image, its alpha plane and the grid tiles.
func checkGoavifFrames(data []byte, maxPixels int) error {
	if _, err := avifMaxFrames(data); err != nil {
		return err
	}
	ct, err := isobmff.ParseContainer(data)
	if err != nil {
		return err
	}
	primary := ct.PrimaryItemID()
	limit := uint64(maxPixels)

	if ct.ItemType(primary) != isobmff.TypeGridItem {
		area, err := goavifFrameArea(ct, primary)
		if err != nil {
			return err
		}
		// goavif ignores an auxiliary image that is not alpha, so failing to read it is not an error.
		if id, ok := firstAuxiliary(ct, primary); ok {
			if auxArea, err := goavifFrameArea(ct, id); err == nil {
				area = max(area, auxArea)
			}
		}
		if area > limit {
			return fmt.Errorf("%w: AVIF frame exceeds %d pixels", pam.ErrTooLarge, maxPixels)
		}
		return nil
	}

	gridData, err := ct.ItemData(primary)
	if err != nil {
		return err
	}
	grid, err := isobmff.ParseImageGrid(gridData)
	if err != nil {
		return err
	}
	if uint64(grid.OutputWidth)*uint64(grid.OutputHeight) > limit {
		return fmt.Errorf("%w: AVIF grid of %dx%d", pam.ErrTooLarge, grid.OutputWidth, grid.OutputHeight)
	}
	tiles := ct.FindDimgTargets(primary)
	if len(tiles) != int(grid.Rows)*int(grid.Columns) {
		return fmt.Errorf("AVIF grid of %dx%d references %d tiles", grid.Columns, grid.Rows, len(tiles))
	}
	// goavif keeps every decoded tile in memory, and tiles may share one item, so the sum counts.
	areas := make(map[uint32]uint64)
	var total uint64
	for _, id := range tiles {
		area, ok := areas[id]
		if !ok {
			if area, err = goavifFrameArea(ct, id); err != nil {
				return err
			}
			areas[id] = area
		}
		if total += area; total > limit {
			return fmt.Errorf("%w: AVIF grid tiles exceed %d pixels", pam.ErrTooLarge, maxPixels)
		}
	}
	return nil
}

// firstAuxiliary returns the only auxiliary item goavif considers as the alpha plane.
func firstAuxiliary(ct *isobmff.Container, primary uint32) (uint32, bool) {
	for _, child := range ct.Meta.Children {
		iref, ok := child.(*isobmff.Iref)
		if !ok {
			continue
		}
		for _, ref := range iref.Entries {
			if ref.Type == isobmff.TypeAuxl && slices.Contains(ref.ToIDs, primary) {
				return ref.FromID, true
			}
		}
		break
	}
	return 0, false
}

// goavifFrameArea returns the largest frame area coded in an item, reading it as goavif does.
func goavifFrameArea(ct *isobmff.Container, id uint32) (uint64, error) {
	seq := av1ConfigSequence(ct, id)
	if seq == nil {
		return 0, fmt.Errorf("AVIF item %d has no AV1 sequence header", id)
	}
	data, err := ct.ItemData(id)
	if err != nil {
		return 0, err
	}
	units, err := obu.Split(data)
	if err != nil {
		return 0, err
	}
	var area uint64
	for _, u := range units {
		switch u.Header.Type {
		case obu.TypeSequenceHeader:
			if seq, err = obu.ParseSequenceHeader(u.Payload); err != nil {
				return 0, err
			}
		case obu.TypeFrame, obu.TypeFrameHeader, obu.TypeRedundantFrameHeader:
			frame, err := obu.ParseFrameHeader(u.Payload, seq, nil)
			if err != nil {
				return 0, err
			}
			area = max(area, uint64(frame.UpscaledWidth)*uint64(frame.FrameHeight))
		}
	}
	return area, nil
}

// av1ConfigSequence returns the sequence header of the last av1C property of an item, the one goavif uses.
func av1ConfigSequence(ct *isobmff.Container, id uint32) *obu.SequenceHeader {
	i := slices.IndexFunc(ct.Meta.Children, func(b isobmff.Box) bool { _, ok := b.(*isobmff.Iprp); return ok })
	if i < 0 {
		return nil
	}
	iprp := ct.Meta.Children[i].(*isobmff.Iprp)
	if iprp.Ipco == nil {
		return nil
	}
	var config *isobmff.Av1C
	for _, ipma := range iprp.Ipma {
		for _, entry := range ipma.Entries {
			if entry.ItemID != id {
				continue
			}
			for _, a := range entry.Associations {
				if a.PropertyIndex == 0 || int(a.PropertyIndex) > len(iprp.Ipco.Properties) {
					continue
				}
				if c, ok := iprp.Ipco.Properties[a.PropertyIndex-1].(*isobmff.Av1C); ok {
					config = c
				}
			}
		}
	}
	if config == nil {
		return nil
	}
	units, err := obu.Split(config.ConfigOBUs)
	if err != nil {
		return nil
	}
	for _, u := range units {
		if u.Header.Type == obu.TypeSequenceHeader {
			seq, err := obu.ParseSequenceHeader(u.Payload)
			if err != nil {
				return nil
			}
			return seq
		}
	}
	return nil
}
