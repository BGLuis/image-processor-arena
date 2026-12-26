//go:build !noasm && !portable

package codec

import (
	"image"
	"io"

	deepwebp "github.com/deepteams/webp"
	"github.com/image-processor-arena/go/internal/pam"
)

func init() {
	RegisterEncoder("webp", "deepteams", func(w io.Writer, pamImg *pam.Image, params Params) error {
		if err := checkSide(pamImg, "webp", webpMaxSide); err != nil {
			return err
		}
		src := encoderInput(pamImg)
		opts := deepwebp.DefaultOptions()
		if params.Mode == ModeLossless {
			opts.Lossless = true
			// Without Exact the encoder rewrites the RGB of fully transparent pixels.
			opts.Exact = true
		} else {
			opts.Quality = float32(params.Q)
		}
		opts.Method = webpMethod(params.Effort)
		return deepwebp.Encode(w, src, opts)
	})

	RegisterDecoder("webp", "deepteams", func(r io.Reader, _ int) (image.Image, error) {
		return deepwebp.Decode(r)
	})
}
