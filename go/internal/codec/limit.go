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

	goavif "github.com/KarpelesLab/goavif"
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
	if maxPixels <= 0 {
		maxPixels = pam.DefaultMaxPixels
	}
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
