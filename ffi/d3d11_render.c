#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef COBJMACROS
#define COBJMACROS
#endif
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_5.h>
#include <d3dcompiler.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "ad_host.h"
#include "ui_font.h"

#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "dxgi.lib")
#pragma comment(lib, "d3dcompiler.lib")

#define AD_PI 3.14159265358979323846f
#define AD_SPHERE_SLICES 24
#define AD_SPHERE_STACKS 16
#define AD_MAX_2D_QUADS  16384
#define AD_MAX_2D_VERTS  (AD_MAX_2D_QUADS * 6)
#define AD_ATLAS_W 128
#define AD_ATLAS_H 64
#define AD_SAFE_RELEASE(p) do { if (p) { IUnknown_Release((IUnknown*)(p)); (p) = NULL; } } while (0)

static const GUID AD_IID_IDXGIDevice1  = {0x77db970f, 0x6276, 0x48ba, {0xba, 0x28, 0x07, 0x01, 0x43, 0xb4, 0x39, 0x2c}};
static const GUID AD_IID_IDXGIFactory2 = {0x50c83a1c, 0xe072, 0x4c48, {0x87, 0xb0, 0x36, 0x30, 0xfa, 0x36, 0xa6, 0xd0}};
static const GUID AD_IID_IDXGIFactory5 = {0x7632e1f5, 0xee65, 0x4dca, {0x87, 0xfd, 0x84, 0xcd, 0x75, 0xf8, 0x83, 0x8d}};
static const GUID AD_IID_ID3D11Tex2D   = {0x6f15aaf2, 0xd208, 0x4e89, {0x9a, 0xb4, 0x48, 0x95, 0x35, 0xd3, 0x4f, 0x9c}};

typedef struct AdVert3D { float px, py, pz, nx, ny, nz, u, v; } AdVert3D;
typedef struct AdVert2D { float x, y, u, v, r, g, b, a; } AdVert2D;
typedef struct AdCB2D { float screen_w, screen_h, pad[2]; } AdCB2D;
typedef struct AdCB3D {
    float eye[3], px, right[3], py, up[3], z_near, fwd[3], z_far;
    float obj_pos[3], obj_scale, obj_scale_xyz[3], mode;
    float base_col[3], flash, grid_col[3], grid_mode, wall_dim[2], pad[2];
} AdCB3D;

static ID3D11Device* g_dev = NULL;
static ID3D11DeviceContext* g_ctx = NULL;
static IDXGISwapChain1* g_swap = NULL;
static ID3D11RenderTargetView* g_rtv = NULL;
static ID3D11Texture2D *g_dsv_tex = NULL, *g_font_tex = NULL;
static ID3D11DepthStencilView* g_dsv = NULL;
static ID3D11DepthStencilState *g_dss_3d = NULL, *g_dss_2d = NULL;
static ID3D11RasterizerState *g_rs_3d = NULL, *g_rs_2d = NULL;
static ID3D11BlendState *g_bs_opaque = NULL, *g_bs_alpha = NULL;
static ID3D11VertexShader *g_vs_3d = NULL, *g_vs_2d = NULL;
static ID3D11PixelShader *g_ps_3d = NULL, *g_ps_2d = NULL;
static ID3D11InputLayout *g_il_3d = NULL, *g_il_2d = NULL;
static ID3D11Buffer *g_cb_3d = NULL, *g_cb_2d = NULL, *g_vb_2d = NULL;
static ID3D11Buffer *g_sphere_vb = NULL, *g_sphere_ib = NULL, *g_quad_vb = NULL, *g_quad_ib = NULL;
static ID3D11ShaderResourceView* g_font_srv = NULL;
static ID3D11SamplerState* g_font_samp = NULL;

static AdVert2D g_verts_2d[AD_MAX_2D_VERTS];
static UINT g_sphere_idx_count = 0;
static uint32_t g_quad_count = 0, g_d3d_errors = 0;
static int32_t g_w = 1280, g_h = 720, g_tearing = 0, g_debug_layer = 0;
static AdCB3D g_cam_cb;

static const char AD_HLSL_SRC[] =
"cbuffer CB3D : register(b0) {"
" float3 g_eye; float g_px; float3 g_right; float g_py;"
" float3 g_up; float g_zn; float3 g_fwd; float g_zf;"
" float3 g_pos; float g_scale; float3 g_sxyz; float g_mode;"
" float3 g_col; float g_flash; float3 g_gcol; float g_gmode;"
" float2 g_wdim; float2 g_pad; };\n"
"struct VS3In { float3 pos:POSITION; float3 norm:NORMAL; float2 uv:TEXCOORD0; };\n"
"struct VS3Out { float4 pos:SV_POSITION; float3 wpos:TEXCOORD0; float3 wnorm:TEXCOORD1; float2 uv:TEXCOORD2; };\n"
"VS3Out VS3D(VS3In i) { VS3Out o;"
" float3 wp; float3 wn;"
" if (g_mode > 1.5 && g_mode < 2.5) { wp = float3(i.pos.x*g_sxyz.x, 0.0, i.pos.y*g_sxyz.y) + g_pos; wn = float3(0,1,0); }"
" else { wp = i.pos * g_sxyz * g_scale + g_pos; wn = normalize(i.norm); }"
" float3 d = wp - g_eye; float vx = dot(d, g_right); float vy = dot(d, g_up); float vz = dot(d, g_fwd);"
" float a = g_zf / (g_zf - g_zn); float b = -a * g_zn;"
" o.pos = float4(vx*g_px, vy*g_py, vz*a+b, vz); o.wpos = wp; o.wnorm = wn; o.uv = i.uv; return o; }\n"
"float GridLine(float2 p, float w) {"
" float2 g = abs(frac(p - 0.5) - 0.5) / max(fwidth(p), 1e-4);"
" return 1.0 - saturate(min(g.x, g.y) / w); }\n"
"float4 PS3D(VS3Out i) : SV_TARGET {"
" if (g_mode > 2.5) {"
"  float3 N = normalize(i.wnorm); float3 V = normalize(g_eye - i.wpos);"
"  float3 L = normalize(float3(0.45, 0.72, -0.53));"
"  float ndl = max(dot(N, L), 0.0); float hemi = N.y * 0.5 + 0.5;"
"  float3 amb = lerp(float3(0.18,0.19,0.22), float3(0.42,0.45,0.50), hemi);"
"  float3 H = normalize(L + V);"
"  float spec = pow(max(dot(N, H), 0.0), 42.0) * 0.45;"
"  float rim = pow(1.0 - max(dot(N, V), 0.0), 2.8) * 0.32;"
"  float3 lit = g_col * (amb + ndl * 0.88) + float3(1,1,1) * (spec + rim * 0.6);"
"  return float4(saturate(lerp(lit, float3(1.0,0.96,0.86), saturate(g_flash))), 1.0); }\n"
" if (g_mode < 0.5) return float4(g_col, 1.0);\n"
" if (g_mode < 1.5) {"
"  float2 p = (i.uv - 0.5) * g_wdim;"
"  float3 c = g_col * (1.0 - saturate(length((i.uv - 0.5) * float2(1.45, 1.25)) * 0.22));"
"  if (g_gmode > 0.5) {"
"   float s = (g_gmode > 1.5) ? 0.58 : 0.26;"
"   c = lerp(c, g_gcol, saturate(GridLine(p, 1.0)*s*0.48 + GridLine(p/4.0, 1.35)*s*0.92)); }"
"  if (g_gmode > 1.5) {"
"   float r = length(p);"
"   float ring = 1.0 - saturate(abs(frac(r/3.0)-0.5) / max(fwidth(r/3.0), 1e-4) / 1.1);"
"   float tick = (abs(p.x)<0.045 && abs(p.y)<0.7) || (abs(p.y)<0.045 && abs(p.x)<0.7) ? 1.0 : 0.0;"
"   c = lerp(c, g_gcol, saturate(ring*0.22 + tick*0.55)); }"
"  return float4(saturate(c), 1.0); }\n"
" float fade = saturate(1.0 - length(i.wpos - g_eye) / 46.0);"
" float3 fc = g_col * 0.78;"
" if (g_gmode > 0.5) fc = lerp(fc, g_gcol, GridLine(i.wpos.xz/2.0, 1.1) * fade * ((g_gmode>1.5)?0.42:0.22));"
" return float4(saturate(fc), 1.0); }\n"
"cbuffer CB2D : register(b0) { float2 g_scr; float2 g_pad2; };\n"
"Texture2D g_tex : register(t0); SamplerState g_samp : register(s0);\n"
"struct VS2In { float2 pos:POSITION; float2 uv:TEXCOORD0; float4 col:COLOR0; };\n"
"struct VS2Out { float4 pos:SV_POSITION; float2 uv:TEXCOORD0; float4 col:COLOR0; };\n"
"VS2Out VS2D(VS2In i) { VS2Out o;"
" o.pos = float4((i.pos.x/max(g_scr.x,1.0))*2.0-1.0, 1.0-(i.pos.y/max(g_scr.y,1.0))*2.0, 0.0, 1.0);"
" o.uv = i.uv; o.col = i.col; return o; }\n"
"float4 PS2D(VS2Out i) : SV_TARGET { return float4(i.col.rgb, i.col.a * g_tex.Sample(g_samp, i.uv).r); }\n";

static int ad_check_hr(const char* op, HRESULT hr) {
    if (FAILED(hr)) { g_d3d_errors++; ad_internal_record_d3d_err(op, (int32_t)hr); return 0; }
    return 1;
}

static int ad_create_targets(int32_t w, int32_t h) {
    if (w < 1) w = 1;
    if (h < 1) h = 1;
    ID3D11Texture2D* back = NULL;
    if (!ad_check_hr("GetBuffer", IDXGISwapChain1_GetBuffer(g_swap, 0, &AD_IID_ID3D11Tex2D, (void**)&back))) return -1;
    HRESULT hr = ID3D11Device_CreateRenderTargetView(g_dev, (ID3D11Resource*)back, NULL, &g_rtv);
    IUnknown_Release((IUnknown*)back);
    if (!ad_check_hr("CreateRTV", hr)) return -1;
    D3D11_TEXTURE2D_DESC dd = { (UINT)w, (UINT)h, 1, 1, DXGI_FORMAT_D32_FLOAT, {1, 0},
                                D3D11_USAGE_DEFAULT, D3D11_BIND_DEPTH_STENCIL, 0, 0 };
    if (!ad_check_hr("CreateDepthTex", ID3D11Device_CreateTexture2D(g_dev, &dd, NULL, &g_dsv_tex))) return -1;
    if (!ad_check_hr("CreateDSV", ID3D11Device_CreateDepthStencilView(g_dev, (ID3D11Resource*)g_dsv_tex, NULL, &g_dsv))) return -1;
    D3D11_VIEWPORT vp = { 0.0f, 0.0f, (float)w, (float)h, 0.0f, 1.0f };
    ID3D11DeviceContext_RSSetViewports(g_ctx, 1, &vp);
    return 0;
}

static ID3DBlob* ad_compile_shader(const char* entry, const char* target) {
    ID3DBlob *blob = NULL, *err = NULL;
    HRESULT hr = D3DCompile(AD_HLSL_SRC, sizeof(AD_HLSL_SRC) - 1, "ad_hlsl", NULL, NULL,
                            entry, target, D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &blob, &err);
    if (FAILED(hr)) {
        g_d3d_errors++;
        ad_internal_logf(2, "D3D11", "Shader %s (%s) compile failed: %s", entry, target,
                         err ? (const char*)ID3D10Blob_GetBufferPointer(err) : "unknown");
        AD_SAFE_RELEASE(err); AD_SAFE_RELEASE(blob);
        return NULL;
    }
    AD_SAFE_RELEASE(err);
    return blob;
}

static int ad_create_states_and_shaders(void) {
    ID3DBlob *vs3 = ad_compile_shader("VS3D", "vs_5_0"), *ps3 = ad_compile_shader("PS3D", "ps_5_0");
    ID3DBlob *vs2 = ad_compile_shader("VS2D", "vs_5_0"), *ps2 = ad_compile_shader("PS2D", "ps_5_0");
    if (!vs3 || !ps3 || !vs2 || !ps2) {
        AD_SAFE_RELEASE(vs3); AD_SAFE_RELEASE(ps3); AD_SAFE_RELEASE(vs2); AD_SAFE_RELEASE(ps2);
        return -1;
    }
    int ok = 1;
    ok &= ad_check_hr("CreateVS3D", ID3D11Device_CreateVertexShader(g_dev, ID3D10Blob_GetBufferPointer(vs3), ID3D10Blob_GetBufferSize(vs3), NULL, &g_vs_3d));
    ok &= ad_check_hr("CreatePS3D", ID3D11Device_CreatePixelShader(g_dev, ID3D10Blob_GetBufferPointer(ps3), ID3D10Blob_GetBufferSize(ps3), NULL, &g_ps_3d));
    ok &= ad_check_hr("CreateVS2D", ID3D11Device_CreateVertexShader(g_dev, ID3D10Blob_GetBufferPointer(vs2), ID3D10Blob_GetBufferSize(vs2), NULL, &g_vs_2d));
    ok &= ad_check_hr("CreatePS2D", ID3D11Device_CreatePixelShader(g_dev, ID3D10Blob_GetBufferPointer(ps2), ID3D10Blob_GetBufferSize(ps2), NULL, &g_ps_2d));
    D3D11_INPUT_ELEMENT_DESC il3[] = {
        { "POSITION", 0, DXGI_FORMAT_R32G32B32_FLOAT, 0,  0, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "NORMAL",   0, DXGI_FORMAT_R32G32B32_FLOAT, 0, 12, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "TEXCOORD", 0, DXGI_FORMAT_R32G32_FLOAT,    0, 24, D3D11_INPUT_PER_VERTEX_DATA, 0 }
    };
    D3D11_INPUT_ELEMENT_DESC il2[] = {
        { "POSITION", 0, DXGI_FORMAT_R32G32_FLOAT,       0,  0, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "TEXCOORD", 0, DXGI_FORMAT_R32G32_FLOAT,       0,  8, D3D11_INPUT_PER_VERTEX_DATA, 0 },
        { "COLOR",    0, DXGI_FORMAT_R32G32B32A32_FLOAT, 0, 16, D3D11_INPUT_PER_VERTEX_DATA, 0 }
    };
    ok &= ad_check_hr("CreateIL3D", ID3D11Device_CreateInputLayout(g_dev, il3, 3, ID3D10Blob_GetBufferPointer(vs3), ID3D10Blob_GetBufferSize(vs3), &g_il_3d));
    ok &= ad_check_hr("CreateIL2D", ID3D11Device_CreateInputLayout(g_dev, il2, 3, ID3D10Blob_GetBufferPointer(vs2), ID3D10Blob_GetBufferSize(vs2), &g_il_2d));
    AD_SAFE_RELEASE(vs3); AD_SAFE_RELEASE(ps3); AD_SAFE_RELEASE(vs2); AD_SAFE_RELEASE(ps2);

    D3D11_BUFFER_DESC cbd = { (sizeof(AdCB3D) + 15u) & ~15u, D3D11_USAGE_DYNAMIC, D3D11_BIND_CONSTANT_BUFFER, D3D11_CPU_ACCESS_WRITE, 0, 0 };
    ok &= ad_check_hr("CreateCB3D", ID3D11Device_CreateBuffer(g_dev, &cbd, NULL, &g_cb_3d));
    cbd.ByteWidth = 16;
    ok &= ad_check_hr("CreateCB2D", ID3D11Device_CreateBuffer(g_dev, &cbd, NULL, &g_cb_2d));
    D3D11_BUFFER_DESC vbd = { sizeof(g_verts_2d), D3D11_USAGE_DYNAMIC, D3D11_BIND_VERTEX_BUFFER, D3D11_CPU_ACCESS_WRITE, 0, 0 };
    ok &= ad_check_hr("CreateVB2D", ID3D11Device_CreateBuffer(g_dev, &vbd, NULL, &g_vb_2d));

    D3D11_DEPTH_STENCIL_DESC dsd = { 0 };
    dsd.DepthEnable = TRUE; dsd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ALL; dsd.DepthFunc = D3D11_COMPARISON_LESS_EQUAL;
    ok &= ad_check_hr("CreateDSS3D", ID3D11Device_CreateDepthStencilState(g_dev, &dsd, &g_dss_3d));
    dsd.DepthEnable = FALSE; dsd.DepthWriteMask = D3D11_DEPTH_WRITE_MASK_ZERO;
    ok &= ad_check_hr("CreateDSS2D", ID3D11Device_CreateDepthStencilState(g_dev, &dsd, &g_dss_2d));

    D3D11_RASTERIZER_DESC rsd = { 0 };
    rsd.FillMode = D3D11_FILL_SOLID; rsd.CullMode = D3D11_CULL_BACK; rsd.DepthClipEnable = TRUE;
    ok &= ad_check_hr("CreateRS3D", ID3D11Device_CreateRasterizerState(g_dev, &rsd, &g_rs_3d));
    rsd.CullMode = D3D11_CULL_NONE;
    ok &= ad_check_hr("CreateRS2D", ID3D11Device_CreateRasterizerState(g_dev, &rsd, &g_rs_2d));

    D3D11_BLEND_DESC bd = { 0 };
    bd.RenderTarget[0].RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL;
    ok &= ad_check_hr("CreateBSOpaque", ID3D11Device_CreateBlendState(g_dev, &bd, &g_bs_opaque));
    bd.RenderTarget[0].BlendEnable = TRUE;
    bd.RenderTarget[0].SrcBlend = D3D11_BLEND_SRC_ALPHA; bd.RenderTarget[0].DestBlend = D3D11_BLEND_INV_SRC_ALPHA;
    bd.RenderTarget[0].BlendOp = D3D11_BLEND_OP_ADD; bd.RenderTarget[0].SrcBlendAlpha = D3D11_BLEND_ONE;
    bd.RenderTarget[0].DestBlendAlpha = D3D11_BLEND_INV_SRC_ALPHA; bd.RenderTarget[0].BlendOpAlpha = D3D11_BLEND_OP_ADD;
    ok &= ad_check_hr("CreateBSAlpha", ID3D11Device_CreateBlendState(g_dev, &bd, &g_bs_alpha));
    return ok ? 0 : -1;
}

static int ad_create_geometry_and_font(void) {
    const int n_v = (AD_SPHERE_STACKS + 1) * (AD_SPHERE_SLICES + 1);
    const int n_i = AD_SPHERE_STACKS * AD_SPHERE_SLICES * 6;
    AdVert3D sv[(AD_SPHERE_STACKS + 1) * (AD_SPHERE_SLICES + 1)];
    uint16_t si[AD_SPHERE_STACKS * AD_SPHERE_SLICES * 6];
    int vi = 0, ii = 0;
    for (int st = 0; st <= AD_SPHERE_STACKS; ++st) {
        float v = (float)st / (float)AD_SPHERE_STACKS, phi = v * AD_PI;
        float sp = sinf(phi), cp = cosf(phi);
        for (int sl = 0; sl <= AD_SPHERE_SLICES; ++sl) {
            float u = (float)sl / (float)AD_SPHERE_SLICES, th = u * 2.0f * AD_PI;
            float x = sp * sinf(th), y = cp, z = -sp * cosf(th);
            sv[vi++] = (AdVert3D){ x, y, z, x, y, z, u, v };
        }
    }
    for (int st = 0; st < AD_SPHERE_STACKS; ++st) {
        for (int sl = 0; sl < AD_SPHERE_SLICES; ++sl) {
            uint16_t a = (uint16_t)(st * (AD_SPHERE_SLICES + 1) + sl), b = (uint16_t)(a + 1);
            uint16_t c = (uint16_t)(a + AD_SPHERE_SLICES + 1), d = (uint16_t)(c + 1);
            si[ii++] = a; si[ii++] = b; si[ii++] = c; si[ii++] = b; si[ii++] = d; si[ii++] = c;
        }
    }
    g_sphere_idx_count = (UINT)n_i;

    int ok = 1;
    D3D11_BUFFER_DESC bd = { (UINT)(n_v * (int)sizeof(AdVert3D)), D3D11_USAGE_IMMUTABLE, D3D11_BIND_VERTEX_BUFFER, 0, 0, 0 };
    D3D11_SUBRESOURCE_DATA sd = { sv, 0, 0 };
    ok &= ad_check_hr("CreateSphereVB", ID3D11Device_CreateBuffer(g_dev, &bd, &sd, &g_sphere_vb));
    bd.ByteWidth = (UINT)(n_i * (int)sizeof(uint16_t)); bd.BindFlags = D3D11_BIND_INDEX_BUFFER; sd.pSysMem = si;
    ok &= ad_check_hr("CreateSphereIB", ID3D11Device_CreateBuffer(g_dev, &bd, &sd, &g_sphere_ib));

    AdVert3D qv[4] = {
        { -0.5f,  0.5f, 0.0f, 0.0f, 0.0f, -1.0f, 0.0f, 0.0f }, { 0.5f,  0.5f, 0.0f, 0.0f, 0.0f, -1.0f, 1.0f, 0.0f },
        { -0.5f, -0.5f, 0.0f, 0.0f, 0.0f, -1.0f, 0.0f, 1.0f }, { 0.5f, -0.5f, 0.0f, 0.0f, 0.0f, -1.0f, 1.0f, 1.0f }
    };
    uint16_t qi[6] = { 0, 1, 2, 1, 3, 2 };
    bd.ByteWidth = sizeof(qv); bd.BindFlags = D3D11_BIND_VERTEX_BUFFER; sd.pSysMem = qv;
    ok &= ad_check_hr("CreateQuadVB", ID3D11Device_CreateBuffer(g_dev, &bd, &sd, &g_quad_vb));
    bd.ByteWidth = sizeof(qi); bd.BindFlags = D3D11_BIND_INDEX_BUFFER; sd.pSysMem = qi;
    ok &= ad_check_hr("CreateQuadIB", ID3D11Device_CreateBuffer(g_dev, &bd, &sd, &g_quad_ib));

    // 128x64 R8 font atlas (16x8 cells of 8x8; cell (15,7) solid white for untextured rects)
    uint8_t atlas[AD_ATLAS_W * AD_ATLAS_H];
    memset(atlas, 0, sizeof(atlas));
    for (int g = 0; g < 95; ++g) {
        int gx = (g % 16) * 8, gy = (g / 16) * 8;
        for (int row = 0; row < 8; ++row) {
            uint8_t bits = AD_FONT_8X8[g][row];
            for (int col = 0; col < 8; ++col) {
                atlas[(gy + row) * AD_ATLAS_W + (gx + col)] = (bits & (0x80u >> col)) ? 255u : 0u;
            }
        }
    }
    for (int row = 0; row < 8; ++row) memset(&atlas[(56 + row) * AD_ATLAS_W + 120], 255, 8);
    D3D11_TEXTURE2D_DESC td = { AD_ATLAS_W, AD_ATLAS_H, 1, 1, DXGI_FORMAT_R8_UNORM, {1, 0},
                                D3D11_USAGE_IMMUTABLE, D3D11_BIND_SHADER_RESOURCE, 0, 0 };
    D3D11_SUBRESOURCE_DATA tsd = { atlas, AD_ATLAS_W, 0 };
    ok &= ad_check_hr("CreateFontTex", ID3D11Device_CreateTexture2D(g_dev, &td, &tsd, &g_font_tex));
    if (g_font_tex) ok &= ad_check_hr("CreateFontSRV", ID3D11Device_CreateShaderResourceView(g_dev, (ID3D11Resource*)g_font_tex, NULL, &g_font_srv));
    D3D11_SAMPLER_DESC spd = { 0 };
    spd.Filter = D3D11_FILTER_MIN_MAG_MIP_POINT;
    spd.AddressU = spd.AddressV = spd.AddressW = D3D11_TEXTURE_ADDRESS_CLAMP;
    spd.MaxLOD = D3D11_FLOAT32_MAX;
    ok &= ad_check_hr("CreateFontSamp", ID3D11Device_CreateSamplerState(g_dev, &spd, &g_font_samp));
    return ok ? 0 : -1;
}

static void ad_upload_cb3d(const AdCB3D* cb) {
    D3D11_MAPPED_SUBRESOURCE ms;
    if (SUCCEEDED(ID3D11DeviceContext_Map(g_ctx, (ID3D11Resource*)g_cb_3d, 0, D3D11_MAP_WRITE_DISCARD, 0, &ms))) {
        memcpy(ms.pData, cb, sizeof(*cb));
        ID3D11DeviceContext_Unmap(g_ctx, (ID3D11Resource*)g_cb_3d, 0);
    }
}

static void ad_draw_quad_3d(float px, float py, float pz, float sx, float sy, float sz,
                            float r, float g, float b, float mode, float wall_w, float wall_h) {
    AdCB3D cb = g_cam_cb;
    cb.obj_pos[0] = px; cb.obj_pos[1] = py; cb.obj_pos[2] = pz; cb.obj_scale = 1.0f;
    cb.obj_scale_xyz[0] = sx; cb.obj_scale_xyz[1] = sy; cb.obj_scale_xyz[2] = sz;
    cb.base_col[0] = r; cb.base_col[1] = g; cb.base_col[2] = b; cb.mode = mode;
    cb.wall_dim[0] = wall_w; cb.wall_dim[1] = wall_h;
    ad_upload_cb3d(&cb);
    UINT stride = sizeof(AdVert3D), offset = 0;
    ID3D11DeviceContext_IASetVertexBuffers(g_ctx, 0, 1, &g_quad_vb, &stride, &offset);
    ID3D11DeviceContext_IASetIndexBuffer(g_ctx, g_quad_ib, DXGI_FORMAT_R16_UINT, 0);
    ID3D11DeviceContext_DrawIndexed(g_ctx, 6, 0, 0);
}

static void ad_flush_2d(void) {
    if (g_quad_count == 0 || !g_ctx || !g_vb_2d) return;
    D3D11_MAPPED_SUBRESOURCE ms;
    if (SUCCEEDED(ID3D11DeviceContext_Map(g_ctx, (ID3D11Resource*)g_vb_2d, 0, D3D11_MAP_WRITE_DISCARD, 0, &ms))) {
        memcpy(ms.pData, g_verts_2d, (size_t)g_quad_count * 6u * sizeof(AdVert2D));
        ID3D11DeviceContext_Unmap(g_ctx, (ID3D11Resource*)g_vb_2d, 0);
    }
    if (SUCCEEDED(ID3D11DeviceContext_Map(g_ctx, (ID3D11Resource*)g_cb_2d, 0, D3D11_MAP_WRITE_DISCARD, 0, &ms))) {
        AdCB2D cb = { (float)g_w, (float)g_h, { 0.0f, 0.0f } };
        memcpy(ms.pData, &cb, sizeof(cb));
        ID3D11DeviceContext_Unmap(g_ctx, (ID3D11Resource*)g_cb_2d, 0);
    }
    float bf[4] = { 0, 0, 0, 0 }; UINT stride = sizeof(AdVert2D), offset = 0;
    ID3D11DeviceContext_OMSetRenderTargets(g_ctx, 1, &g_rtv, NULL);
    ID3D11DeviceContext_OMSetDepthStencilState(g_ctx, g_dss_2d, 0);
    ID3D11DeviceContext_OMSetBlendState(g_ctx, g_bs_alpha, bf, 0xFFFFFFFFu);
    ID3D11DeviceContext_RSSetState(g_ctx, g_rs_2d);
    ID3D11DeviceContext_IASetInputLayout(g_ctx, g_il_2d);
    ID3D11DeviceContext_IASetPrimitiveTopology(g_ctx, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ID3D11DeviceContext_IASetVertexBuffers(g_ctx, 0, 1, &g_vb_2d, &stride, &offset);
    ID3D11DeviceContext_VSSetShader(g_ctx, g_vs_2d, NULL, 0);
    ID3D11DeviceContext_VSSetConstantBuffers(g_ctx, 0, 1, &g_cb_2d);
    ID3D11DeviceContext_PSSetShader(g_ctx, g_ps_2d, NULL, 0);
    ID3D11DeviceContext_PSSetShaderResources(g_ctx, 0, 1, &g_font_srv);
    ID3D11DeviceContext_PSSetSamplers(g_ctx, 0, 1, &g_font_samp);
    ID3D11DeviceContext_Draw(g_ctx, g_quad_count * 6u, 0);
    g_quad_count = 0;
}

static void ad_push_quad_2d(float x, float y, float w, float h, float u0, float v0, float u1, float v1,
                            float r, float g, float b, float a) {
    if (w <= 0.0f || h <= 0.0f || a <= 0.0f) return;
    if (g_quad_count >= AD_MAX_2D_QUADS) ad_flush_2d();
    AdVert2D* v = &g_verts_2d[g_quad_count++ * 6u];
    float x1 = x + w, y1 = y + h;
    v[0] = (AdVert2D){ x, y, u0, v0, r, g, b, a }; v[1] = (AdVert2D){ x1, y, u1, v0, r, g, b, a };
    v[2] = (AdVert2D){ x, y1, u0, v1, r, g, b, a }; v[3] = (AdVert2D){ x1, y, u1, v0, r, g, b, a };
    v[4] = (AdVert2D){ x1, y1, u1, v1, r, g, b, a }; v[5] = (AdVert2D){ x, y1, u0, v1, r, g, b, a };
}

int32_t ad_d3d_init(void* hwnd, int32_t width, int32_t height) {
    g_w = width > 0 ? width : 1280; g_h = height > 0 ? height : 720;
    D3D_FEATURE_LEVEL levels[] = { D3D_FEATURE_LEVEL_11_1, D3D_FEATURE_LEVEL_11_0 }, got = D3D_FEATURE_LEVEL_11_0;
    HRESULT hr = D3D11CreateDevice(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, D3D11_CREATE_DEVICE_DEBUG,
                                   levels, 2, D3D11_SDK_VERSION, &g_dev, &got, &g_ctx);
    if (SUCCEEDED(hr)) {
        g_debug_layer = 1;
    } else {
        g_debug_layer = 0;
        hr = D3D11CreateDevice(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, 0,
                               levels, 2, D3D11_SDK_VERSION, &g_dev, &got, &g_ctx);
        if (!ad_check_hr("D3D11CreateDevice", hr)) return -1;
    }
    IDXGIDevice1* dxgi_dev = NULL; IDXGIAdapter* adapter = NULL;
    IDXGIFactory2* factory2 = NULL; IDXGIFactory5* factory5 = NULL;
    if (!ad_check_hr("QI_IDXGIDevice1", ID3D11Device_QueryInterface(g_dev, &AD_IID_IDXGIDevice1, (void**)&dxgi_dev))) return -2;
    IDXGIDevice1_SetMaximumFrameLatency(dxgi_dev, 1);
    if (ad_check_hr("GetAdapter", IDXGIDevice1_GetAdapter(dxgi_dev, &adapter))) {
        DXGI_ADAPTER_DESC desc;
        if (SUCCEEDED(IDXGIAdapter_GetDesc(adapter, &desc))) {
            char name[128];
            WideCharToMultiByte(CP_UTF8, 0, desc.Description, -1, name, sizeof(name), NULL, NULL);
            ad_internal_logf(0, "D3D11", "GPU=%s VRAM=%lluMB debug_layer=%d",
                             name, (unsigned long long)(desc.DedicatedVideoMemory / (1024ULL * 1024ULL)), g_debug_layer);
        }
        hr = IDXGIAdapter_GetParent(adapter, &AD_IID_IDXGIFactory2, (void**)&factory2);
    }
    if (!ad_check_hr("GetParent_Factory2", hr)) { AD_SAFE_RELEASE(adapter); AD_SAFE_RELEASE(dxgi_dev); return -3; }
    if (SUCCEEDED(IDXGIFactory2_QueryInterface(factory2, &AD_IID_IDXGIFactory5, (void**)&factory5))) {
        BOOL allow = FALSE;
        if (SUCCEEDED(IDXGIFactory5_CheckFeatureSupport(factory5, DXGI_FEATURE_PRESENT_ALLOW_TEARING, &allow, sizeof(allow))))
            g_tearing = allow ? 1 : 0;
        AD_SAFE_RELEASE(factory5);
    }
    DXGI_SWAP_CHAIN_DESC1 sd = { 0 };
    sd.Width = (UINT)g_w; sd.Height = (UINT)g_h; sd.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    sd.SampleDesc.Count = 1; sd.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; sd.BufferCount = 2;
    sd.Scaling = DXGI_SCALING_STRETCH; sd.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    sd.Flags = g_tearing ? DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING : 0;
    hr = IDXGIFactory2_CreateSwapChainForHwnd(factory2, (IUnknown*)g_dev, (HWND)hwnd, &sd, NULL, NULL, &g_swap);
    IDXGIFactory2_MakeWindowAssociation(factory2, (HWND)hwnd, DXGI_MWA_NO_ALT_ENTER);
    AD_SAFE_RELEASE(factory2); AD_SAFE_RELEASE(adapter); AD_SAFE_RELEASE(dxgi_dev);
    if (!ad_check_hr("CreateSwapChainForHwnd", hr)) return -4;
    if (ad_create_targets(g_w, g_h) != 0) return -5;
    if (ad_create_states_and_shaders() != 0) return -6;
    if (ad_create_geometry_and_font() != 0) return -7;
    ad_internal_logf(0, "D3D11", "Flip-model swapchain ready (tearing=%d, fl=0x%X)", g_tearing, (unsigned)got);
    return 0;
}

void ad_d3d_resize(int32_t width, int32_t height) {
    if (!g_swap || width < 1 || height < 1) return;
    g_w = width; g_h = height;
    ID3D11DeviceContext_OMSetRenderTargets(g_ctx, 0, NULL, NULL);
    AD_SAFE_RELEASE(g_rtv); AD_SAFE_RELEASE(g_dsv); AD_SAFE_RELEASE(g_dsv_tex);
    HRESULT hr = IDXGISwapChain1_ResizeBuffers(g_swap, 0, (UINT)width, (UINT)height, DXGI_FORMAT_UNKNOWN,
                                               g_tearing ? DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING : 0);
    if (ad_check_hr("ResizeBuffers", hr)) ad_create_targets(width, height);
}

void ad_d3d_shutdown(void) {
    if (g_ctx) ID3D11DeviceContext_ClearState(g_ctx);
    AD_SAFE_RELEASE(g_font_samp); AD_SAFE_RELEASE(g_font_srv); AD_SAFE_RELEASE(g_font_tex);
    AD_SAFE_RELEASE(g_vb_2d); AD_SAFE_RELEASE(g_cb_2d); AD_SAFE_RELEASE(g_il_2d);
    AD_SAFE_RELEASE(g_ps_2d); AD_SAFE_RELEASE(g_vs_2d); AD_SAFE_RELEASE(g_quad_ib); AD_SAFE_RELEASE(g_quad_vb);
    AD_SAFE_RELEASE(g_sphere_ib); AD_SAFE_RELEASE(g_sphere_vb); AD_SAFE_RELEASE(g_cb_3d); AD_SAFE_RELEASE(g_il_3d);
    AD_SAFE_RELEASE(g_ps_3d); AD_SAFE_RELEASE(g_vs_3d); AD_SAFE_RELEASE(g_bs_alpha); AD_SAFE_RELEASE(g_bs_opaque);
    AD_SAFE_RELEASE(g_rs_2d); AD_SAFE_RELEASE(g_rs_3d); AD_SAFE_RELEASE(g_dss_2d); AD_SAFE_RELEASE(g_dss_3d);
    AD_SAFE_RELEASE(g_dsv); AD_SAFE_RELEASE(g_dsv_tex); AD_SAFE_RELEASE(g_rtv);
    AD_SAFE_RELEASE(g_swap); AD_SAFE_RELEASE(g_ctx); AD_SAFE_RELEASE(g_dev);
}

int32_t ad_d3d_tearing(void) { return g_tearing; }
int32_t ad_d3d_debug_layer(void) { return g_debug_layer; }
uint32_t ad_d3d_error_count(void) { return g_d3d_errors; }

void ad_d3d_begin_frame(float bg_r, float bg_g, float bg_b, float wall_r, float wall_g, float wall_b,
                        float grid_r, float grid_g, float grid_b, float cam_yaw_deg, float cam_pitch_deg,
                        float vfov_deg, float wall_dist, float wall_w, float wall_h, int32_t grid_mode) {
    g_quad_count = 0;
    if (!g_ctx || !g_rtv || !g_dsv) return;
    float bg[4] = { bg_r, bg_g, bg_b, 1.0f };
    ID3D11DeviceContext_OMSetRenderTargets(g_ctx, 1, &g_rtv, g_dsv);
    ID3D11DeviceContext_ClearRenderTargetView(g_ctx, g_rtv, bg);
    ID3D11DeviceContext_ClearDepthStencilView(g_ctx, g_dsv, D3D11_CLEAR_DEPTH, 1.0f, 0);

    float y = cam_yaw_deg * (AD_PI / 180.0f), p = cam_pitch_deg * (AD_PI / 180.0f);
    if (vfov_deg < 20.0f) vfov_deg = 20.0f;
    if (vfov_deg > 140.0f) vfov_deg = 140.0f;
    float fy = 1.0f / tanf(vfov_deg * (AD_PI / 360.0f));
    float aspect = (g_h > 0) ? ((float)g_w / (float)g_h) : 1.7777f;
    memset(&g_cam_cb, 0, sizeof(g_cam_cb));
    g_cam_cb.fwd[0] = cosf(p) * sinf(y);   g_cam_cb.fwd[1] = sinf(p);  g_cam_cb.fwd[2] = cosf(p) * cosf(y);
    g_cam_cb.right[0] = cosf(y);           g_cam_cb.right[1] = 0.0f;   g_cam_cb.right[2] = -sinf(y);
    g_cam_cb.up[0] = -sinf(p) * sinf(y);   g_cam_cb.up[1] = cosf(p);   g_cam_cb.up[2] = -sinf(p) * cosf(y);
    g_cam_cb.px = fy / aspect; g_cam_cb.py = fy; g_cam_cb.z_near = 0.2f; g_cam_cb.z_far = 200.0f;
    g_cam_cb.grid_col[0] = grid_r; g_cam_cb.grid_col[1] = grid_g; g_cam_cb.grid_col[2] = grid_b;
    g_cam_cb.grid_mode = (float)grid_mode;

    float bf[4] = { 0, 0, 0, 0 };
    ID3D11DeviceContext_OMSetDepthStencilState(g_ctx, g_dss_3d, 0);
    ID3D11DeviceContext_OMSetBlendState(g_ctx, g_bs_opaque, bf, 0xFFFFFFFFu);
    ID3D11DeviceContext_RSSetState(g_ctx, g_rs_3d);
    ID3D11DeviceContext_IASetInputLayout(g_ctx, g_il_3d);
    ID3D11DeviceContext_IASetPrimitiveTopology(g_ctx, D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    ID3D11DeviceContext_VSSetShader(g_ctx, g_vs_3d, NULL, 0);
    ID3D11DeviceContext_VSSetConstantBuffers(g_ctx, 0, 1, &g_cb_3d);
    ID3D11DeviceContext_PSSetShader(g_ctx, g_ps_3d, NULL, 0);
    ID3D11DeviceContext_PSSetConstantBuffers(g_ctx, 0, 1, &g_cb_3d);

    ad_draw_quad_3d(0.0f, 0.0f, wall_dist, wall_w, wall_h, 1.0f, wall_r, wall_g, wall_b, 1.0f, wall_w, wall_h);
    float bt = 0.16f, bz = wall_dist - 0.02f;
    float fr = grid_r * 0.90f + 0.12f, fg = grid_g * 0.90f + 0.12f, fb = grid_b * 0.90f + 0.12f;
    ad_draw_quad_3d(0.0f,  wall_h * 0.5f + bt * 0.5f, bz, wall_w + bt * 2.0f, bt, 1.0f, fr, fg, fb, 0.0f, 1.0f, 1.0f);
    ad_draw_quad_3d(0.0f, -wall_h * 0.5f - bt * 0.5f, bz, wall_w + bt * 2.0f, bt, 1.0f, fr, fg, fb, 0.0f, 1.0f, 1.0f);
    ad_draw_quad_3d(-wall_w * 0.5f - bt * 0.5f, 0.0f, bz, bt, wall_h, 1.0f, fr, fg, fb, 0.0f, 1.0f, 1.0f);
    ad_draw_quad_3d( wall_w * 0.5f + bt * 0.5f, 0.0f, bz, bt, wall_h, 1.0f, fr, fg, fb, 0.0f, 1.0f, 1.0f);
    // Floor sits flush against the bottom frame of the target wall (zero floating void gap).
    float floor_y = -wall_h * 0.5f - bt, floor_z_len = wall_dist + 4.0f;
    float floor_w = wall_w * 2.8f > 32.0f ? wall_w * 2.8f : 32.0f;
    ID3D11DeviceContext_RSSetState(g_ctx, g_rs_2d);
    ad_draw_quad_3d(0.0f, floor_y, wall_dist * 0.5f - 1.5f, floor_w, floor_z_len, 1.0f, wall_r, wall_g, wall_b, 2.0f, floor_w, floor_z_len);
    ID3D11DeviceContext_RSSetState(g_ctx, g_rs_3d);
}

void ad_d3d_draw_sphere(float x, float y, float z, float radius, float r, float g, float b, float flash) {
    if (!g_ctx || !g_sphere_vb || radius <= 0.0f) return;
    AdCB3D cb = g_cam_cb;
    cb.obj_pos[0] = x; cb.obj_pos[1] = y; cb.obj_pos[2] = z; cb.obj_scale = radius;
    cb.obj_scale_xyz[0] = cb.obj_scale_xyz[1] = cb.obj_scale_xyz[2] = 1.0f;
    cb.base_col[0] = r; cb.base_col[1] = g; cb.base_col[2] = b; cb.flash = flash; cb.mode = 3.0f;
    ad_upload_cb3d(&cb);
    UINT stride = sizeof(AdVert3D), offset = 0;
    ID3D11DeviceContext_IASetVertexBuffers(g_ctx, 0, 1, &g_sphere_vb, &stride, &offset);
    ID3D11DeviceContext_IASetIndexBuffer(g_ctx, g_sphere_ib, DXGI_FORMAT_R16_UINT, 0);
    ID3D11DeviceContext_DrawIndexed(g_ctx, g_sphere_idx_count, 0, 0);
}

void ad_d3d_draw_rect(float x, float y, float w, float h, float r, float g, float b, float a) {
    ad_push_quad_2d(x, y, w, h, 124.0f / (float)AD_ATLAS_W, 60.0f / (float)AD_ATLAS_H,
                    124.0f / (float)AD_ATLAS_W, 60.0f / (float)AD_ATLAS_H, r, g, b, a);
}

void ad_d3d_draw_rect_border(float x, float y, float w, float h, float t, float r, float g, float b, float a) {
    if (t <= 0.0f) return;
    ad_d3d_draw_rect(x, y, w, t, r, g, b, a);
    ad_d3d_draw_rect(x, y + h - t, w, t, r, g, b, a);
    ad_d3d_draw_rect(x, y + t, t, h - t * 2.0f, r, g, b, a);
    ad_d3d_draw_rect(x + w - t, y + t, t, h - t * 2.0f, r, g, b, a);
}

void ad_d3d_draw_text(float x, float y, float scale, float r, float g, float b, float a, const uint8_t* ptr, uint64_t len) {
    if (!ptr || len == 0 || scale <= 0.0f) return;
    float cx = x, cy = y, adv = 8.0f * scale;
    for (uint64_t i = 0; i < len; ++i) {
        uint8_t ch = ptr[i];
        if (ch == '\n') { cx = x; cy += 10.0f * scale; continue; }
        if (ch < 32 || ch > 126) ch = '?';
        int idx = (int)ch - 32;
        float u0 = (float)((idx % 16) * 8) / (float)AD_ATLAS_W, v0 = (float)((idx / 16) * 8) / (float)AD_ATLAS_H;
        ad_push_quad_2d(cx, cy, adv, adv, u0, v0, u0 + 8.0f / (float)AD_ATLAS_W, v0 + 8.0f / (float)AD_ATLAS_H, r, g, b, a);
        cx += adv;
    }
}

void ad_d3d_draw_crosshair(int32_t style, float size, float gap, float thickness, float r, float g, float b, float a, int32_t dot, int32_t outline) {
    // Pixel-snap thickness, arm positions, and center so H/V arms and outline are strictly symmetric.
    float t = floorf((thickness < 1.0f ? 1.0f : thickness) + 0.5f);
    float ht = floorf(t * 0.5f);
    float cx = floorf((float)g_w * 0.5f) - ht;
    float cy = floorf((float)g_h * 0.5f) - ht;
    float sz = floorf((size < 0.0f ? 0.0f : size) + 0.5f);
    float gp = floorf((gap < 0.0f ? 0.0f : gap) + 0.5f);
    int draw_cross = (style == 0 || style == 2 || style == 3), draw_top = (style != 3), draw_dot = (style == 1 || style == 2 || dot != 0);
    if (outline) {
        float oa = a * 0.90f;
        if (draw_cross && sz > 0.0f) {
            ad_d3d_draw_rect(cx - gp - sz - 1.0f, cy - 1.0f,           sz + 2.0f, t + 2.0f,  0, 0, 0, oa);
            ad_d3d_draw_rect(cx + t + gp - 1.0f,  cy - 1.0f,           sz + 2.0f, t + 2.0f,  0, 0, 0, oa);
            ad_d3d_draw_rect(cx - 1.0f,           cy + t + gp - 1.0f,  t + 2.0f,  sz + 2.0f, 0, 0, 0, oa);
            if (draw_top) ad_d3d_draw_rect(cx - 1.0f, cy - gp - sz - 1.0f, t + 2.0f, sz + 2.0f, 0, 0, 0, oa);
        }
        if (draw_dot) ad_d3d_draw_rect(cx - 1.0f, cy - 1.0f, t + 2.0f, t + 2.0f, 0, 0, 0, oa);
    }
    if (draw_cross && sz > 0.0f) {
        ad_d3d_draw_rect(cx - gp - sz, cy,          sz, t,  r, g, b, a);
        ad_d3d_draw_rect(cx + t + gp,  cy,          sz, t,  r, g, b, a);
        ad_d3d_draw_rect(cx,           cy + t + gp, t,  sz, r, g, b, a);
        if (draw_top) ad_d3d_draw_rect(cx, cy - gp - sz, t, sz, r, g, b, a);
    }
    if (draw_dot) ad_d3d_draw_rect(cx, cy, t, t, r, g, b, a);
}

int32_t ad_d3d_end_frame(int32_t vsync) {
    if (!g_swap || !g_ctx) return -1;
    ad_flush_2d();
    HRESULT hr = IDXGISwapChain1_Present(g_swap, vsync ? 1u : 0u, (!vsync && g_tearing) ? DXGI_PRESENT_ALLOW_TEARING : 0u);
    if (hr == DXGI_ERROR_DEVICE_REMOVED || hr == DXGI_ERROR_DEVICE_RESET) { ad_check_hr("Present_Fatal", hr); return -2; }
    if (FAILED(hr)) { ad_check_hr("Present", hr); return -1; }
    return 0;
}
