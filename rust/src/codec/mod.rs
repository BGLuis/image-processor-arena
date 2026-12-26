// rust/src/codec/mod.rs
// Adaptadores de codecs puros e despacho centralizado para encode, decode e transcode.

pub mod avif;
#[cfg(feature = "hybrid")]
pub mod hybrid;
pub mod jpeg;
pub mod jxl;
pub mod params;
pub mod png;
pub mod webp;

use crate::pam::PamImage;
use std::fmt;
use std::str::FromStr;
use std::time::Instant;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ImageFormat {
    Png,
    Jpeg,
    Webp,
    Avif,
    Jxl,
}

impl ImageFormat {
    pub fn as_str(&self) -> &'static str {
        match self {
            Self::Png => "png",
            Self::Jpeg => "jpeg",
            Self::Webp => "webp",
            Self::Avif => "avif",
            Self::Jxl => "jxl",
        }
    }

    pub fn mime_type(&self) -> &'static str {
        match self {
            Self::Png => "image/png",
            Self::Jpeg => "image/jpeg",
            Self::Webp => "image/webp",
            Self::Avif => "image/avif",
            Self::Jxl => "image/jxl",
        }
    }
}

impl FromStr for ImageFormat {
    type Err = CodecError;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.to_ascii_lowercase().as_str() {
            "png" => Ok(Self::Png),
            "jpeg" | "jpg" => Ok(Self::Jpeg),
            "webp" => Ok(Self::Webp),
            "avif" => Ok(Self::Avif),
            "jxl" => Ok(Self::Jxl),
            _ => Err(CodecError::UnsupportedFormat(format!(
                "Formato desconhecido: '{s}'"
            ))),
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CodecMode {
    Lossy,
    Lossless,
}

impl FromStr for CodecMode {
    type Err = CodecError;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.to_ascii_lowercase().as_str() {
            "lossy" => Ok(Self::Lossy),
            "lossless" => Ok(Self::Lossless),
            _ => Err(CodecError::InvalidParam(format!(
                "Modo inválido: '{s}', esperado 'lossy' ou 'lossless'"
            ))),
        }
    }
}

#[derive(Debug, Clone)]
pub struct EncodeParams {
    pub format: ImageFormat,
    pub mode: CodecMode,
    pub quality: u8,
    pub effort: u8,
    pub implementation: Option<String>,
}

impl Default for EncodeParams {
    fn default() -> Self {
        Self {
            format: ImageFormat::Png,
            mode: params::DEFAULT_MODE,
            quality: params::DEFAULT_Q,
            effort: params::DEFAULT_EFFORT,
            implementation: None,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CodecError {
    Encode(String),
    Decode(String),
    UnsupportedFormat(String),
    InvalidParam(String),
    /// A imagem de entrada é válida como PAM, mas o formato de destino não a comporta
    /// (dimensões acima do limite do formato). É erro do cliente, não do encoder.
    InvalidInput(String),
}

impl fmt::Display for CodecError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Encode(msg) => write!(f, "Erro de codificação: {msg}"),
            Self::Decode(msg) => write!(f, "Erro de decodificação: {msg}"),
            Self::UnsupportedFormat(msg) => write!(f, "Formato não suportado: {msg}"),
            Self::InvalidParam(msg) => write!(f, "Parâmetro inválido: {msg}"),
            Self::InvalidInput(msg) => write!(f, "Entrada inválida: {msg}"),
        }
    }
}

impl std::error::Error for CodecError {}

impl CodecError {
    /// Erros causados pela requisição (formato, parâmetro, entrada ou arquivo corrompido)
    /// em oposição a uma falha interna do encoder.
    pub fn is_client_error(&self) -> bool {
        !matches!(self, Self::Encode(_))
    }
}

/// Lado máximo suportado pelo JPEG (campos de 16 bits no quadro) e pelo WebP (14 bits).
/// O Go aplica os mesmos tetos, para que a recusa seja igual nos dois engines.
pub const JPEG_MAX_SIDE: u32 = 65_535;
pub const WEBP_MAX_SIDE: u32 = 16_383;

pub(crate) fn check_side(pam: &PamImage, format: &str, max: u32) -> Result<(), CodecError> {
    if pam.width > max || pam.height > max {
        return Err(CodecError::InvalidInput(format!(
            "{format} suporta no máximo {max} pixels por lado, recebido {}x{}",
            pam.width, pam.height
        )));
    }
    Ok(())
}

/// Reduz uma amostra de 16 bits para 8 com arredondamento, `round(v / 257)`, a inversa exata da
/// expansão `v8 * 257`. O engine Go aplica a mesma conta em `pam.FromImage`; a truncagem
/// `v >> 8` perdia até um nível e dava resultados diferentes dos decoders de outras ferramentas.
pub(crate) fn u16_to_u8(v: u16) -> u8 {
    ((u32::from(v) + 128) / 257) as u8
}

/// Tamanho em bytes de um buffer decodificado `width * height * channels`, recusando imagens
/// acima do teto de pixels do processo e contas que estourem `usize`. Os decoders chamam isto
/// antes de alocar, com as dimensões declaradas pelo arquivo.
pub(crate) fn checked_len(width: u32, height: u32, channels: u32) -> Result<usize, CodecError> {
    let pixels = u64::from(width) * u64::from(height);
    let max = crate::limits::max_pixels();
    if pixels > max as u64 {
        return Err(CodecError::Decode(format!(
            "imagem de {width}x{height} excede o limite de {max} pixels"
        )));
    }
    usize::try_from(pixels * u64::from(channels))
        .map_err(|_| CodecError::Decode(format!("imagem de {width}x{height} grande demais")))
}

/// Codifica uma imagem PAM no formato desejado
pub fn encode(pam: &PamImage, params: &EncodeParams) -> Result<Vec<u8>, CodecError> {
    params.validate()?;
    match params.format {
        ImageFormat::Png => png::encode(pam, params),
        ImageFormat::Jpeg => jpeg::encode(pam, params),
        ImageFormat::Webp => webp::encode(pam, params),
        ImageFormat::Avif => avif::encode(pam, params),
        ImageFormat::Jxl => jxl::encode(pam, params),
    }
}

/// Decodifica um arquivo compactado para imagem PAM
pub fn decode(data: &[u8], format: ImageFormat) -> Result<PamImage, CodecError> {
    decode_with_impl(data, format, None)
}

/// Decodifica um arquivo compactado para imagem PAM com suporte a implementação
pub fn decode_with_impl(
    data: &[u8],
    format: ImageFormat,
    implementation: Option<&str>,
) -> Result<PamImage, CodecError> {
    if let Some(imp) = implementation.filter(|s| !s.is_empty()) {
        params::validate_decode_impl(format, imp)?;
    }
    match format {
        ImageFormat::Png => png::decode(data, implementation),
        ImageFormat::Jpeg => jpeg::decode(data, implementation),
        ImageFormat::Webp => webp::decode(data, implementation),
        ImageFormat::Avif => avif::decode(data, implementation),
        ImageFormat::Jxl => jxl::decode(data, implementation),
    }
}

/// Transcodifica entre dois formatos com medição nanosegundo de decode e encode
pub fn transcode(
    data: &[u8],
    from_format: ImageFormat,
    params: &EncodeParams,
) -> Result<(Vec<u8>, u128, u128), CodecError> {
    transcode_with_impl(data, from_format, None, params)
}

/// Transcodifica entre dois formatos com implementações explícitas de decode e encode
pub fn transcode_with_impl(
    data: &[u8],
    from_format: ImageFormat,
    from_impl: Option<&str>,
    params: &EncodeParams,
) -> Result<(Vec<u8>, u128, u128), CodecError> {
    let t0 = Instant::now();
    let pam = decode_with_impl(data, from_format, from_impl)?;
    let decode_ns = t0.elapsed().as_nanos();

    let t1 = Instant::now();
    let encoded = encode(&pam, params)?;
    let encode_ns = t1.elapsed().as_nanos();

    Ok((encoded, decode_ns, encode_ns))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn create_test_pam(width: u32, height: u32) -> PamImage {
        let mut data = Vec::with_capacity((width * height * 3) as usize);
        for y in 0..height {
            for x in 0..width {
                data.push((x * 255 / width) as u8);
                data.push((y * 255 / height) as u8);
                data.push(128u8);
            }
        }
        PamImage::new_rgb(width, height, data).unwrap()
    }

    #[test]
    fn test_codec_roundtrip_all() {
        let pam = create_test_pam(32, 32);

        // Test PNG
        let params_png = EncodeParams {
            format: ImageFormat::Png,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 4,
            implementation: None,
        };
        let png_bytes = encode(&pam, &params_png).expect("PNG encode falhou");
        let decoded_png = decode(&png_bytes, ImageFormat::Png).expect("PNG decode falhou");
        assert_eq!(decoded_png.width, 32);
        assert_eq!(decoded_png.height, 32);
        assert_eq!(decoded_png.data, pam.data);

        // Test JPEG
        let params_jpeg = EncodeParams {
            format: ImageFormat::Jpeg,
            mode: CodecMode::Lossy,
            quality: 85,
            effort: 4,
            implementation: None,
        };
        let jpeg_bytes = encode(&pam, &params_jpeg).expect("JPEG encode falhou");
        let decoded_jpeg = decode(&jpeg_bytes, ImageFormat::Jpeg).expect("JPEG decode falhou");
        assert_eq!(decoded_jpeg.width, 32);
        assert_eq!(decoded_jpeg.height, 32);

        // Test WebP Lossless
        let params_webp_lossless = EncodeParams {
            format: ImageFormat::Webp,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 4,
            implementation: None,
        };
        let webp_lossless_bytes =
            encode(&pam, &params_webp_lossless).expect("WebP lossless encode falhou");
        let decoded_webp_ll =
            decode(&webp_lossless_bytes, ImageFormat::Webp).expect("WebP lossless decode falhou");
        assert_eq!(decoded_webp_ll.width, 32);
        assert_eq!(decoded_webp_ll.height, 32);
        assert_eq!(decoded_webp_ll.data, pam.data);

        // Test WebP Lossy
        let params_webp_lossy = EncodeParams {
            format: ImageFormat::Webp,
            mode: CodecMode::Lossy,
            quality: 80,
            effort: 4,
            implementation: None,
        };
        let webp_lossy_bytes = encode(&pam, &params_webp_lossy).expect("WebP lossy encode falhou");
        let decoded_webp_lossy =
            decode(&webp_lossy_bytes, ImageFormat::Webp).expect("WebP lossy decode falhou");
        assert_eq!(decoded_webp_lossy.width, 32);
        assert_eq!(decoded_webp_lossy.height, 32);

        // Test JXL Lossless
        let params_jxl = EncodeParams {
            format: ImageFormat::Jxl,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 3,
            implementation: None,
        };
        let jxl_bytes = encode(&pam, &params_jxl).expect("JXL encode falhou");
        let decoded_jxl = decode(&jxl_bytes, ImageFormat::Jxl).expect("JXL decode falhou");
        assert_eq!(decoded_jxl.width, 32);
        assert_eq!(decoded_jxl.height, 32);
        assert_eq!(decoded_jxl.data, pam.data);

        // Test AVIF Lossy
        let params_avif = EncodeParams {
            format: ImageFormat::Avif,
            mode: CodecMode::Lossy,
            quality: 60,
            effort: 10,
            implementation: None,
        };
        let avif_bytes = encode(&pam, &params_avif).expect("AVIF encode falhou");
        let decoded_avif = decode(&avif_bytes, ImageFormat::Avif).expect("AVIF decode falhou");
        assert_eq!(decoded_avif.width, 32);
        assert_eq!(decoded_avif.height, 32);
    }

    #[test]
    fn test_image_rs_codecs() {
        let pam = create_test_pam(32, 32);

        // 1. PNG roundtrip
        let params_png = EncodeParams {
            format: ImageFormat::Png,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 4,
            implementation: Some("image-rs".into()),
        };
        let png_bytes = encode(&pam, &params_png).expect("PNG image-rs encode falhou");
        let decoded_png = decode_with_impl(&png_bytes, ImageFormat::Png, Some("image-rs"))
            .expect("PNG image-rs decode falhou");
        assert_eq!(decoded_png.width, 32);
        assert_eq!(decoded_png.height, 32);
        assert_eq!(decoded_png.data, pam.data);

        // 2. JPEG roundtrip
        let params_jpeg = EncodeParams {
            format: ImageFormat::Jpeg,
            mode: CodecMode::Lossy,
            quality: 85,
            effort: 4,
            implementation: Some("image-rs".into()),
        };
        let jpeg_bytes = encode(&pam, &params_jpeg).expect("JPEG image-rs encode falhou");
        let decoded_jpeg = decode_with_impl(&jpeg_bytes, ImageFormat::Jpeg, Some("image-rs"))
            .expect("JPEG image-rs decode falhou");
        assert_eq!(decoded_jpeg.width, 32);
        assert_eq!(decoded_jpeg.height, 32);

        // 3. WebP lossless roundtrip
        let params_webp = EncodeParams {
            format: ImageFormat::Webp,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 4,
            implementation: Some("image-rs".into()),
        };
        let webp_bytes = encode(&pam, &params_webp).expect("WebP image-rs lossless encode falhou");
        let decoded_webp = decode_with_impl(&webp_bytes, ImageFormat::Webp, Some("image-rs"))
            .expect("WebP image-rs lossless decode falhou");
        assert_eq!(decoded_webp.width, 32);
        assert_eq!(decoded_webp.height, 32);
        assert_eq!(decoded_webp.data, pam.data);

        // 4. WebP lossy encode refusal
        let params_webp_lossy = EncodeParams {
            format: ImageFormat::Webp,
            mode: CodecMode::Lossy,
            quality: 75,
            effort: 4,
            implementation: Some("image-rs".into()),
        };
        let res = encode(&pam, &params_webp_lossy);
        assert!(
            matches!(res, Err(CodecError::UnsupportedFormat(_))),
            "res: {res:?}"
        );

        // 5. AVIF encode
        let params_avif = EncodeParams {
            format: ImageFormat::Avif,
            mode: CodecMode::Lossy,
            quality: 60,
            effort: 10,
            implementation: Some("image-rs".into()),
        };
        let avif_bytes = encode(&pam, &params_avif).expect("AVIF image-rs encode falhou");
        assert!(!avif_bytes.is_empty());
        let decoded_avif = decode_with_impl(&avif_bytes, ImageFormat::Avif, Some("image-rs"))
            .expect("AVIF image-rs decode falhou");
        assert_eq!(decoded_avif.width, 32);
        assert_eq!(decoded_avif.height, 32);
    }

    #[cfg(feature = "hybrid")]
    #[test]
    fn test_hybrid_codecs() {
        let pam = create_test_pam(32, 32);

        // 1. JPEG roundtrip via libturbojpeg
        let params_jpeg = EncodeParams {
            format: ImageFormat::Jpeg,
            mode: CodecMode::Lossy,
            quality: 85,
            effort: 4,
            implementation: Some("hybrid".into()),
        };
        let jpeg_bytes = encode(&pam, &params_jpeg).expect("JPEG hybrid encode falhou");
        let decoded_jpeg = decode_with_impl(&jpeg_bytes, ImageFormat::Jpeg, Some("hybrid"))
            .expect("JPEG hybrid decode falhou");
        assert_eq!(decoded_jpeg.width, 32);
        assert_eq!(decoded_jpeg.height, 32);

        // 2. WebP lossy roundtrip via libwebp
        let params_webp_lossy = EncodeParams {
            format: ImageFormat::Webp,
            mode: CodecMode::Lossy,
            quality: 80,
            effort: 4,
            implementation: Some("hybrid".into()),
        };
        let webp_lossy_bytes =
            encode(&pam, &params_webp_lossy).expect("WebP hybrid lossy encode falhou");
        let decoded_webp_lossy =
            decode_with_impl(&webp_lossy_bytes, ImageFormat::Webp, Some("hybrid"))
                .expect("WebP hybrid lossy decode falhou");
        assert_eq!(decoded_webp_lossy.width, 32);
        assert_eq!(decoded_webp_lossy.height, 32);

        // 3. WebP lossless roundtrip via libwebp
        let params_webp_lossless = EncodeParams {
            format: ImageFormat::Webp,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 4,
            implementation: Some("hybrid".into()),
        };
        let webp_ll_bytes =
            encode(&pam, &params_webp_lossless).expect("WebP hybrid lossless encode falhou");
        let decoded_webp_ll = decode_with_impl(&webp_ll_bytes, ImageFormat::Webp, Some("hybrid"))
            .expect("WebP hybrid lossless decode falhou");
        assert_eq!(decoded_webp_ll.width, 32);
        assert_eq!(decoded_webp_ll.height, 32);
        assert_eq!(decoded_webp_ll.data, pam.data);

        // 4. PNG via hybrid delegation
        let params_png = EncodeParams {
            format: ImageFormat::Png,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 4,
            implementation: Some("hybrid".into()),
        };
        let png_bytes = encode(&pam, &params_png).expect("PNG hybrid encode falhou");
        let decoded_png = decode_with_impl(&png_bytes, ImageFormat::Png, Some("hybrid"))
            .expect("PNG hybrid decode falhou");
        assert_eq!(decoded_png.width, 32);
        assert_eq!(decoded_png.height, 32);
    }

    #[cfg(feature = "hybrid")]
    #[test]
    fn test_hybrid_webp_lossless_keeps_transparent_colors() {
        let data = (0..32 * 32u32)
            .flat_map(|i| {
                [
                    i as u8,
                    (i / 4) as u8,
                    128,
                    if i % 2 == 0 { 0 } else { 255 },
                ]
            })
            .collect();
        let pam = PamImage::new_rgba(32, 32, data).unwrap();
        let params = EncodeParams {
            format: ImageFormat::Webp,
            mode: CodecMode::Lossless,
            quality: 75,
            effort: 4,
            implementation: Some("hybrid".into()),
        };
        let bytes = encode(&pam, &params).unwrap();
        let decoded = decode_with_impl(&bytes, ImageFormat::Webp, Some("hybrid")).unwrap();
        assert_eq!(decoded.data, pam.data);
    }

    // zenrav1e nunca entra no modo lossless do AV1, então o modo é recusado em vez de
    // gerar um arquivo com perdas rotulado como lossless.
    #[test]
    fn test_avif_lossless_is_refused() {
        let pam = create_test_pam(512, 512);
        let params = EncodeParams {
            format: ImageFormat::Avif,
            mode: CodecMode::Lossless,
            quality: 100,
            effort: 4,
            implementation: None,
        };

        let result = encode(&pam, &params);

        assert!(
            matches!(result, Err(CodecError::UnsupportedFormat(_))),
            "AVIF lossless deveria ser recusado, obtido: {:?}",
            result.map(|bytes| bytes.len())
        );
    }

    #[test]
    fn test_lossless_roundtrip_is_pixel_exact_512() {
        let pam = create_test_pam(512, 512);

        for format in [ImageFormat::Png, ImageFormat::Webp] {
            let params = EncodeParams {
                format,
                mode: CodecMode::Lossless,
                quality: 100,
                effort: 4,
                implementation: None,
            };
            let bytes = encode(&pam, &params).expect("encode lossless falhou");
            let decoded = decode(&bytes, format).expect("decode lossless falhou");
            assert_eq!(
                decoded.data,
                pam.data,
                "{} lossless divergiu",
                format.as_str()
            );
        }
    }
}

#[cfg(test)]
mod sample_tests {
    use super::u16_to_u8;

    /// A conta é round(v / 257): conferida contra `(v * 255 + 32767) / 65535` para todo u16,
    /// a mesma verificação independente do teste do engine Go.
    #[test]
    fn u16_to_u8_rounds_every_sample() {
        for v in 0..=u16::MAX {
            let want = ((u32::from(v) * 255 + 32767) / 65535) as u8;
            assert_eq!(u16_to_u8(v), want, "v = {v:#06x}");
        }
    }

    #[test]
    fn u16_to_u8_inverts_the_8_bit_expansion() {
        for v in 0..=u8::MAX {
            assert_eq!(u16_to_u8(u16::from(v) * 257), v);
        }
    }
}

#[cfg(test)]
mod contract_tests {
    use super::*;

    fn gradient(depth: u8) -> PamImage {
        let (w, h) = (32u32, 32u32);
        let mut data = Vec::new();
        for y in 0..h {
            for x in 0..w {
                data.push((x * 255 / w) as u8);
                data.push((y * 255 / h) as u8);
                data.push(128);
                if depth == 4 {
                    data.push(if (x / 8 + y / 8) % 2 == 0 { 255 } else { 64 });
                }
            }
        }
        if depth == 4 {
            PamImage::new_rgba(w, h, data).unwrap()
        } else {
            PamImage::new_rgb(w, h, data).unwrap()
        }
    }

    fn round_trip_depth(format: ImageFormat, mode: CodecMode, depth: u8) -> u8 {
        let params = EncodeParams {
            format,
            mode,
            ..EncodeParams::default()
        };
        let encoded = encode(&gradient(depth), &params).expect("encode");
        decode(&encoded, format).expect("decode").depth
    }

    #[test]
    fn rgb_in_rgb_out() {
        let cases = [
            (ImageFormat::Png, CodecMode::Lossless),
            (ImageFormat::Jpeg, CodecMode::Lossy),
            (ImageFormat::Webp, CodecMode::Lossy),
            (ImageFormat::Webp, CodecMode::Lossless),
            (ImageFormat::Avif, CodecMode::Lossy),
            (ImageFormat::Jxl, CodecMode::Lossy),
            (ImageFormat::Jxl, CodecMode::Lossless),
        ];
        for (format, mode) in cases {
            assert_eq!(round_trip_depth(format, mode, 3), 3, "{format:?} {mode:?}");
        }
    }

    #[test]
    fn rgba_in_rgba_out() {
        let cases = [
            (ImageFormat::Png, CodecMode::Lossless),
            (ImageFormat::Webp, CodecMode::Lossy),
            (ImageFormat::Webp, CodecMode::Lossless),
            (ImageFormat::Avif, CodecMode::Lossy),
            (ImageFormat::Jxl, CodecMode::Lossless),
        ];
        for (format, mode) in cases {
            assert_eq!(round_trip_depth(format, mode, 4), 4, "{format:?} {mode:?}");
        }
    }

    #[test]
    fn encode_rejects_params_outside_the_contract() {
        let pam = gradient(3);
        for (quality, effort) in [(0, 4), (101, 4), (75, 0), (75, 11)] {
            let params = EncodeParams {
                format: ImageFormat::Webp,
                quality,
                effort,
                ..EncodeParams::default()
            };
            assert!(
                matches!(encode(&pam, &params), Err(CodecError::InvalidParam(_))),
                "q={quality} effort={effort}"
            );
        }
    }

    #[test]
    fn default_params_are_the_contract_defaults() {
        let params = EncodeParams::default();
        assert_eq!(
            (params.mode, params.quality, params.effort),
            (CodecMode::Lossy, 75, 4)
        );
    }

    #[test]
    fn parsed_defaults_encode_like_explicit_values() {
        let pam = gradient(3);
        for format in ["png", "jpeg", "webp", "jxl"] {
            let implicit = EncodeParams::parse(format, None, None, None).unwrap();
            let explicit =
                EncodeParams::parse(format, Some("lossy"), Some("75"), Some("4")).unwrap();
            assert_eq!(
                encode(&pam, &implicit).unwrap(),
                encode(&pam, &explicit).unwrap(),
                "{format}"
            );
        }
    }
}
