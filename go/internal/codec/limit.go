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

// checkGoavifFrames bounds the frames goavif allocates, because the library has no limit of its own
// and the coded frames can be far larger than the size declared by the container. It covers the
// items goavif.Decode reads: the primary image, its auxiliary images and the grid tiles. Malformed
// data is left for the decoder, which reads the same headers and fails before allocating.
func checkGoavifFrames(data []byte, maxPixels int) error {
	ct, err := isobmff.ParseContainer(data)
	if err != nil {
		return err
	}
	primary := ct.PrimaryItemID()
	limit := uint64(maxPixels)

	if ct.ItemType(primary) == isobmff.TypeGridItem {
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
		// goavif keeps every decoded tile in memory, and tiles may share one item, so the sum counts.
		areas := make(map[uint32]uint64)
		var total uint64
		for _, id := range ct.FindDimgTargets(primary) {
			area, ok := areas[id]
			if !ok {
				area = goavifFrameArea(ct, id)
				areas[id] = area
			}
			if total += area; total > limit {
				return fmt.Errorf("%w: AVIF grid tiles exceed %d pixels", pam.ErrTooLarge, maxPixels)
			}
		}
		return nil
	}

	items := map[uint32]bool{primary: true}
	if ct.Meta != nil {
		for _, child := range ct.Meta.Children {
			iref, ok := child.(*isobmff.Iref)
			if !ok {
				continue
			}
			for _, ref := range iref.Entries {
				if ref.Type == isobmff.TypeAuxl && slices.Contains(ref.ToIDs, primary) {
					items[ref.FromID] = true
				}
			}
		}
	}
	for id := range items {
		if goavifFrameArea(ct, id) > limit {
			return fmt.Errorf("%w: AVIF frame exceeds %d pixels", pam.ErrTooLarge, maxPixels)
		}
	}
	return nil
}

// goavifFrameArea returns the largest frame area coded in an item, or 0 if goavif cannot read it.
func goavifFrameArea(ct *isobmff.Container, id uint32) uint64 {
	seq := av1ConfigSequence(ct, id)
	data, err := ct.ItemData(id)
	if seq == nil || err != nil {
		return 0
	}
	units, err := obu.Split(data)
	if err != nil {
		return 0
	}
	var area uint64
	for _, u := range units {
		switch u.Header.Type {
		case obu.TypeSequenceHeader:
			if seq, err = obu.ParseSequenceHeader(u.Payload); err != nil {
				return 0
			}
		case obu.TypeFrame, obu.TypeFrameHeader, obu.TypeRedundantFrameHeader:
			frame, err := obu.ParseFrameHeader(u.Payload, seq, nil)
			if err != nil {
				return 0
			}
			area = max(area, uint64(frame.UpscaledWidth)*uint64(frame.FrameHeight))
		}
	}
	return area
}

// av1ConfigSequence returns the sequence header of the last av1C property of an item, the one goavif uses.
func av1ConfigSequence(ct *isobmff.Container, id uint32) *obu.SequenceHeader {
	if ct.Meta == nil {
		return nil
	}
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
