// rust/src/codec/hybrid.rs
// Codecs híbridos FFI (Tier 3: hybrid) usando libturbojpeg e libwebp do sistema.

#[cfg(feature = "hybrid")]
#[allow(non_camel_case_types, non_snake_case)]
pub mod ffi {
    use libc::{c_char, c_int, c_uchar, c_ulong, c_void, size_t};

    pub type tjhandle = *mut c_void;

    pub const TJSAMP_420: c_int = 2;
    pub const TJPF_RGB: c_int = 0;
    pub const TJPF_RGBA: c_int = 7;

    #[repr(C)]
    pub struct WebPBitstreamFeatures {
        pub width: c_int,
        pub height: c_int,
        pub has_alpha: c_int,
        pub has_animation: c_int,
        pub format: c_int,
        pub pad: [u32; 5],
    }

    #[link(name = "turbojpeg")]
    extern "C" {
        pub fn tjInitCompress() -> tjhandle;
        pub fn tjInitDecompress() -> tjhandle;
        pub fn tjDestroy(handle: tjhandle) -> c_int;
        pub fn tjGetErrorStr2(handle: tjhandle) -> *const c_char;
        pub fn tjFree(buffer: *mut c_uchar);
        pub fn tjCompress2(
            handle: tjhandle,
            srcBuf: *const c_uchar,
            width: c_int,
            pitch: c_int,
            height: c_int,
            pixelFormat: c_int,
            jpegBuf: *mut *mut c_uchar,
            jpegSize: *mut c_ulong,
            jpegSubsamp: c_int,
            jpegQual: c_int,
            flags: c_int,
        ) -> c_int;
        pub fn tjDecompressHeader2(
            handle: tjhandle,
            jpegBuf: *const c_uchar,
            jpegSize: c_ulong,
            width: *mut c_int,
            height: *mut c_int,
            jpegSubsamp: *mut c_int,
        ) -> c_int;
        pub fn tjDecompress2(
            handle: tjhandle,
            jpegBuf: *const c_uchar,
            jpegSize: c_ulong,
            dstBuf: *mut c_uchar,
            width: c_int,
            pitch: c_int,
            height: c_int,
            pixelFormat: c_int,
            flags: c_int,
        ) -> c_int;
    }

    /// `WebPConfig` de webp/encode.h (ABI 0x02xx).
    #[repr(C)]
    pub struct WebPConfig {
        pub lossless: c_int,
        pub quality: f32,
        pub method: c_int,
        pub image_hint: c_int,
        pub target_size: c_int,
        pub target_psnr: f32,
        pub segments: c_int,
        pub sns_strength: c_int,
        pub filter_strength: c_int,
        pub filter_sharpness: c_int,
        pub filter_type: c_int,
        pub autofilter: c_int,
        pub alpha_compression: c_int,
        pub alpha_filtering: c_int,
        pub alpha_quality: c_int,
        pub pass: c_int,
        pub show_compressed: c_int,
        pub preprocessing: c_int,
        pub partitions: c_int,
        pub partition_limit: c_int,
        pub emulate_jpeg_size: c_int,
        pub thread_level: c_int,
        pub low_memory: c_int,
        pub near_lossless: c_int,
        pub exact: c_int,
        pub use_delta_palette: c_int,
        pub use_sharp_yuv: c_int,
        pub qmin: c_int,
        pub qmax: c_int,
    }

    pub type WebPWriterFunction = unsafe extern "C" fn(
        data: *const u8,
        data_size: size_t,
        picture: *const WebPPicture,
    ) -> c_int;

    /// `WebPPicture` de webp/encode.h (ABI 0x02xx).
    #[repr(C)]
    pub struct WebPPicture {
        pub use_argb: c_int,
        pub colorspace: c_int,
        pub width: c_int,
        pub height: c_int,
        pub y: *mut u8,
        pub u: *mut u8,
        pub v: *mut u8,
        pub y_stride: c_int,
        pub uv_stride: c_int,
        pub a: *mut u8,
        pub a_stride: c_int,
        pub pad1: [u32; 2],
        pub argb: *mut u32,
        pub argb_stride: c_int,
        pub pad2: [u32; 3],
        pub writer: Option<WebPWriterFunction>,
        pub custom_ptr: *mut c_void,
        pub extra_info_type: c_int,
        pub extra_info: *mut u8,
        pub stats: *mut c_void,
        pub error_code: c_int,
        pub progress_hook: *mut c_void,
        pub user_data: *mut c_void,
        pub pad3: [u32; 3],
        pub pad4: *mut u8,
        pub pad5: *mut u8,
        pub pad6: [u32; 8],
        pub memory_: *mut c_void,
        pub memory_argb_: *mut c_void,
        pub pad7: [*mut c_void; 2],
    }

    pub const WEBP_ENCODER_ABI_VERSION: c_int = 0x020f;

    #[link(name = "webp")]
    extern "C" {
        pub fn WebPConfigInitInternal(
            config: *mut WebPConfig,
            preset: c_int,
            quality: f32,
            abi_version: c_int,
        ) -> c_int;
        pub fn WebPPictureInitInternal(picture: *mut WebPPicture, abi_version: c_int) -> c_int;
        pub fn WebPPictureImportRGBA(
            picture: *mut WebPPicture,
            rgba: *const u8,
            stride: c_int,
        ) -> c_int;
        pub fn WebPEncode(config: *const WebPConfig, picture: *mut WebPPicture) -> c_int;
        pub fn WebPPictureFree(picture: *mut WebPPicture);
        pub fn WebPEncodeRGB(
            rgb: *const u8,
            width: c_int,
            height: c_int,
            stride: c_int,
            quality_factor: f32,
            output: *mut *mut u8,
        ) -> size_t;
        pub fn WebPEncodeRGBA(
            rgba: *const u8,
            width: c_int,
            height: c_int,
            stride: c_int,
            quality_factor: f32,
            output: *mut *mut u8,
        ) -> size_t;
        pub fn WebPEncodeLosslessRGB(
            rgb: *const u8,
            width: c_int,
            height: c_int,
            stride: c_int,
            output: *mut *mut u8,
        ) -> size_t;
        pub fn WebPDecodeRGB(
            data: *const u8,
            data_size: size_t,
            width: *mut c_int,
            height: *mut c_int,
        ) -> *mut u8;
        pub fn WebPDecodeRGBA(
            data: *const u8,
            data_size: size_t,
            width: *mut c_int,
            height: *mut c_int,
        ) -> *mut u8;
        pub fn WebPGetFeaturesInternal(
            data: *const u8,
            data_size: size_t,
            features: *mut WebPBitstreamFeatures,
            abi_version: c_int,
        ) -> c_int;
        pub fn WebPFree(ptr: *mut c_void);
    }
}

#[cfg(feature = "hybrid")]
use super::{
    check_side, checked_len, CodecError, CodecMode, EncodeParams, JPEG_MAX_SIDE, WEBP_MAX_SIDE,
};
#[cfg(feature = "hybrid")]
use crate::pam::PamImage;

#[cfg(feature = "hybrid")]
pub fn jpeg_encode(pam: &PamImage, params: &EncodeParams) -> Result<Vec<u8>, CodecError> {
    check_side(pam, "JPEG", JPEG_MAX_SIDE)?;
    unsafe {
        let handle = ffi::tjInitCompress();
        if handle.is_null() {
            return Err(CodecError::Encode(
                "Falha ao inicializar tjInitCompress".into(),
            ));
        }
        let (src_ptr, pixel_format) = if pam.depth == 4 {
            (pam.data.as_ptr(), ffi::TJPF_RGBA)
        } else {
            (pam.data.as_ptr(), ffi::TJPF_RGB)
        };
        let mut jpeg_buf: *mut libc::c_uchar = std::ptr::null_mut();
        let mut jpeg_size: libc::c_ulong = 0;
        let quality = params.quality.clamp(1, 100) as libc::c_int;
        let ret = ffi::tjCompress2(
            handle,
            src_ptr,
            pam.width as libc::c_int,
            0,
            pam.height as libc::c_int,
            pixel_format,
            &mut jpeg_buf,
            &mut jpeg_size,
            ffi::TJSAMP_420,
            quality,
            0,
        );
        if ret != 0 {
            let err_c = ffi::tjGetErrorStr2(handle);
            let err_msg = if !err_c.is_null() {
                std::ffi::CStr::from_ptr(err_c)
                    .to_string_lossy()
                    .to_string()
            } else {
                "tjCompress2 falhou".into()
            };
            ffi::tjDestroy(handle);
            return Err(CodecError::Encode(err_msg));
        }
        ffi::tjDestroy(handle);
        let out_bytes = std::slice::from_raw_parts(jpeg_buf, jpeg_size as usize).to_vec();
        ffi::tjFree(jpeg_buf);
        Ok(out_bytes)
    }
}

#[cfg(feature = "hybrid")]
pub fn jpeg_decode(data: &[u8]) -> Result<PamImage, CodecError> {
    unsafe {
        let handle = ffi::tjInitDecompress();
        if handle.is_null() {
            return Err(CodecError::Decode(
                "Falha ao inicializar tjInitDecompress".into(),
            ));
        }
        let mut width: libc::c_int = 0;
        let mut height: libc::c_int = 0;
        let mut subsamp: libc::c_int = 0;
        let ret_hdr = ffi::tjDecompressHeader2(
            handle,
            data.as_ptr(),
            data.len() as libc::c_ulong,
            &mut width,
            &mut height,
            &mut subsamp,
        );
        if ret_hdr != 0 {
            let err_c = ffi::tjGetErrorStr2(handle);
            let err_msg = if !err_c.is_null() {
                std::ffi::CStr::from_ptr(err_c)
                    .to_string_lossy()
                    .to_string()
            } else {
                "tjDecompressHeader2 falhou".into()
            };
            ffi::tjDestroy(handle);
            return Err(CodecError::Decode(err_msg));
        }
        let w = width as u32;
        let h = height as u32;
        let len = checked_len(w, h, 3)?;
        let mut dst_buf = vec![0u8; len];
        let ret_dec = ffi::tjDecompress2(
            handle,
            data.as_ptr(),
            data.len() as libc::c_ulong,
            dst_buf.as_mut_ptr(),
            width,
            0,
            height,
            ffi::TJPF_RGB,
            0,
        );
        if ret_dec != 0 {
            let err_c = ffi::tjGetErrorStr2(handle);
            let err_msg = if !err_c.is_null() {
                std::ffi::CStr::from_ptr(err_c)
                    .to_string_lossy()
                    .to_string()
            } else {
                "tjDecompress2 falhou".into()
            };
            ffi::tjDestroy(handle);
            return Err(CodecError::Decode(err_msg));
        }
        ffi::tjDestroy(handle);
        PamImage::new_rgb(w, h, dst_buf).map_err(|e| CodecError::Decode(e.to_string()))
    }
}

#[cfg(feature = "hybrid")]
unsafe extern "C" fn append_to_vec(
    data: *const u8,
    data_size: libc::size_t,
    picture: *const ffi::WebPPicture,
) -> libc::c_int {
    let out = &mut *((*picture).custom_ptr as *mut Vec<u8>);
    out.extend_from_slice(std::slice::from_raw_parts(data, data_size));
    1
}

/// `WebPEncodeLosslessRGBA` apaga a cor dos pixels transparentes; só `WebPEncode` com `exact` preserva
/// todos os bytes.
#[cfg(feature = "hybrid")]
fn webp_encode_lossless_rgba(pam: &PamImage) -> Result<Vec<u8>, CodecError> {
    let mut out: Vec<u8> = Vec::new();
    let ok = unsafe {
        let mut config: ffi::WebPConfig = std::mem::zeroed();
        let mut pic: ffi::WebPPicture = std::mem::zeroed();
        if ffi::WebPConfigInitInternal(&mut config, 0, 70.0, ffi::WEBP_ENCODER_ABI_VERSION) == 0
            || ffi::WebPPictureInitInternal(&mut pic, ffi::WEBP_ENCODER_ABI_VERSION) == 0
        {
            return Err(CodecError::Encode("versão incompatível da libwebp".into()));
        }
        config.lossless = 1;
        config.exact = 1;
        pic.use_argb = 1;
        pic.width = pam.width as libc::c_int;
        pic.height = pam.height as libc::c_int;
        pic.writer = Some(append_to_vec);
        pic.custom_ptr = &mut out as *mut Vec<u8> as *mut libc::c_void;
        let ok = ffi::WebPPictureImportRGBA(&mut pic, pam.data.as_ptr(), pic.width * 4) != 0
            && ffi::WebPEncode(&config, &mut pic) != 0;
        ffi::WebPPictureFree(&mut pic);
        ok
    };
    if ok {
        Ok(out)
    } else {
        Err(CodecError::Encode("WebP encode via libwebp falhou".into()))
    }
}

#[cfg(feature = "hybrid")]
pub fn webp_encode(pam: &PamImage, params: &EncodeParams) -> Result<Vec<u8>, CodecError> {
    check_side(pam, "WebP", WEBP_MAX_SIDE)?;
    if params.mode == CodecMode::Lossless && pam.depth == 4 {
        return webp_encode_lossless_rgba(pam);
    }
    let w = pam.width as libc::c_int;
    let h = pam.height as libc::c_int;
    let stride = (pam.width * pam.depth as u32) as libc::c_int;
    let mut out_ptr: *mut u8 = std::ptr::null_mut();
    let size = unsafe {
        match params.mode {
            CodecMode::Lossless => {
                ffi::WebPEncodeLosslessRGB(pam.data.as_ptr(), w, h, stride, &mut out_ptr)
            }
            CodecMode::Lossy => {
                let q = params.quality.clamp(1, 100) as f32;
                if pam.depth == 4 {
                    ffi::WebPEncodeRGBA(pam.data.as_ptr(), w, h, stride, q, &mut out_ptr)
                } else {
                    ffi::WebPEncodeRGB(pam.data.as_ptr(), w, h, stride, q, &mut out_ptr)
                }
            }
        }
    };
    if size == 0 || out_ptr.is_null() {
        return Err(CodecError::Encode("WebP encode via libwebp falhou".into()));
    }
    let out_vec = unsafe {
        let slice = std::slice::from_raw_parts(out_ptr, size);
        let vec = slice.to_vec();
        ffi::WebPFree(out_ptr as *mut libc::c_void);
        vec
    };
    Ok(out_vec)
}

#[cfg(feature = "hybrid")]
pub fn webp_decode(data: &[u8]) -> Result<PamImage, CodecError> {
    let mut features: ffi::WebPBitstreamFeatures = unsafe { std::mem::zeroed() };
    let status =
        unsafe { ffi::WebPGetFeaturesInternal(data.as_ptr(), data.len(), &mut features, 0x0210) };
    if status != 0 {
        return Err(CodecError::Decode(
            "WebPGetFeatures falhou: cabeçalho inválido".into(),
        ));
    }
    if features.has_animation != 0 {
        return Err(CodecError::Decode("WebP animado não é suportado".into()));
    }
    let mut width: libc::c_int = 0;
    let mut height: libc::c_int = 0;
    let has_alpha = features.has_alpha != 0;
    let ptr = unsafe {
        if has_alpha {
            ffi::WebPDecodeRGBA(data.as_ptr(), data.len(), &mut width, &mut height)
        } else {
            ffi::WebPDecodeRGB(data.as_ptr(), data.len(), &mut width, &mut height)
        }
    };
    if ptr.is_null() {
        return Err(CodecError::Decode("WebPDecode falhou".into()));
    }
    let w = width as u32;
    let h = height as u32;
    let total_bytes = checked_len(w, h, if has_alpha { 4 } else { 3 })?;
    let pam_res = unsafe {
        let slice = std::slice::from_raw_parts(ptr, total_bytes);
        let bytes = slice.to_vec();
        ffi::WebPFree(ptr as *mut libc::c_void);
        if has_alpha {
            PamImage::new_rgba(w, h, bytes)
        } else {
            PamImage::new_rgb(w, h, bytes)
        }
    };
    pam_res.map_err(|e| CodecError::Decode(e.to_string()))
}
