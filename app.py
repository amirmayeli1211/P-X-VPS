from __future__ import annotations

import hmac
import os
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from config_builder import build_client_config

app = FastAPI(title="P-X VPS", docs_url=None, redoc_url=None, openapi_url=None)
_basic_auth = HTTPBasic(auto_error=False)

PAGE = r'''<!doctype html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0a0f19">
  <meta name="description" content="P-X VPS؛ پنل خصوصی دریافت کانفیگ VLESS روی سرور شخصی.">
  <meta name="robots" content="noindex,nofollow">
  <title>P-X VPS — کانفیگ اتصال</title>
  <style>
    :root{color-scheme:dark;--bg:#090d16;--card:#111a28;--line:#26354b;--text:#f2f5fb;--muted:#98a8bd;--mint:#79e2c3;--violet:#b7a8ff;--shadow:0 26px 76px #0008}
    *{box-sizing:border-box}body{margin:0;min-height:100vh;color:var(--text);font-family:Vazirmatn,IRANSans,Tahoma,"Segoe UI",sans-serif;background:radial-gradient(ellipse at 82% 3%,#5e51b833,transparent 35%),radial-gradient(ellipse at 8% 75%,#2b9b8318,transparent 32%),linear-gradient(145deg,#090d16,#0d1421 55%,#090d16)}
    .wrap{width:min(100% - 32px,960px);margin:auto}.top{height:82px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #ffffff12}.brand{direction:ltr;display:flex;align-items:center;gap:11px;font-weight:900;letter-spacing:.06em}.mark{width:38px;height:38px;border:1px solid #b7a8ff55;border-radius:12px;background:#b7a8ff18;display:grid;place-items:center;color:var(--violet);font-size:19px}.brand small{display:block;font-size:9px;color:#7f8ea5;letter-spacing:.17em;margin-top:2px}.status{display:flex;align-items:center;gap:8px;border:1px solid #79e2c333;background:#79e2c30c;color:#c5f5e8;border-radius:25px;padding:8px 12px;font-size:12px}.dot{width:7px;height:7px;border-radius:50%;background:var(--mint);box-shadow:0 0 12px var(--mint)}
    main{padding:48px 0 40px}.intro{text-align:center;max-width:650px;margin:0 auto 28px}.tag{display:inline-block;border:1px solid #b7a8ff38;background:#b7a8ff10;color:#d0c8ff;border-radius:30px;padding:7px 12px;font-size:12px;font-weight:700}.intro h1{font-size:clamp(29px,5vw,45px);line-height:1.4;letter-spacing:-.03em;margin:15px 0 8px}.intro h1 span{background:linear-gradient(100deg,var(--violet),var(--mint));background-clip:text;-webkit-background-clip:text;color:transparent}.intro p{color:var(--muted);font-size:14px;line-height:2;margin:0}
    .grid{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(240px,.8fr);gap:16px}.card{border:1px solid #a6b8d21a;background:linear-gradient(145deg,#141e2df2,#0f1725f5);border-radius:20px;box-shadow:var(--shadow)}.main-card,.side{padding:23px}.head{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:19px}.title{display:flex;align-items:center;gap:11px}.icon{width:40px;height:40px;border:1px solid #b7a8ff2c;background:#b7a8ff12;border-radius:12px;display:grid;place-items:center;color:var(--violet);font-size:18px}.title h2,.side h2{font-size:16px;margin:0 0 4px}.title p{font-size:11px;color:#8594a9;margin:0}.protocol{direction:ltr;border:1px solid #79e2c333;background:#79e2c30d;color:#bcf0e1;border-radius:8px;padding:7px 10px;font:bold 11px ui-monospace,monospace;letter-spacing:.08em}.label{display:flex;justify-content:space-between;align-items:center;margin:0 1px 8px;font-size:12px;color:#a8b5c7}.ready{color:#92e4cb;display:flex;align-items:center;gap:7px}.ready .dot{width:6px;height:6px}.config{width:100%;min-height:112px;resize:vertical;border:1px solid #2b3a51;border-radius:12px;background:#090f19;color:#dce4f2;padding:13px;font:12px/1.8 ui-monospace,SFMono-Regular,Consolas,monospace;text-align:left;direction:ltr;overflow-wrap:anywhere}.actions{display:flex;gap:10px;margin-top:11px}.button{width:100%;height:46px;border:0;border-radius:11px;background:linear-gradient(110deg,#b7a8ff,#79e2c3);color:#101723;font:800 14px inherit;font-family:inherit;cursor:pointer}.button:disabled{opacity:.55;cursor:wait}.button:hover:not(:disabled){filter:brightness(1.06)}.note{margin:12px 1px 0;color:#8796aa;font-size:11px;line-height:1.9}.error{display:none;margin-top:10px;border:1px solid #ff9c9c55;background:#ff5b5b12;border-radius:9px;padding:10px 12px;color:#ffc9c9;font-size:12px;line-height:1.8}.error.show{display:block}
    .side h2{margin-bottom:17px}.steps{display:grid;gap:15px}.step{display:grid;grid-template-columns:28px 1fr;gap:10px;align-items:start}.num{width:27px;height:27px;display:grid;place-items:center;border:1px solid #b7a8ff2b;background:#b7a8ff12;border-radius:8px;color:#d0c8ff;font-size:11px;font-weight:800;direction:ltr}.step p{margin:1px 0;color:#a6b3c5;font-size:12px;line-height:1.9}.divider{height:1px;background:#ffffff12;margin:19px 0 15px}.detail{display:flex;justify-content:space-between;gap:10px;margin-top:11px;font-size:11px}.detail span:first-child{color:#8090a6}.detail span:last-child{direction:ltr;color:#d7e0ee;font-family:ui-monospace,Consolas,monospace;text-align:left;overflow-wrap:anywhere}.foot{color:#73839b;font-size:10px;line-height:1.9;margin-top:17px}.footer{display:flex;justify-content:space-between;gap:12px;border-top:1px solid #ffffff12;padding:16px 0 24px;color:#718097;font-size:10px}.footer strong{color:#a7b4c8;font-weight:700}
    @media(max-width:720px){.wrap{width:calc(100% - 26px)}.top{height:70px}main{padding:35px 0 30px}.grid{grid-template-columns:1fr}.main-card,.side{padding:19px}.intro{margin-bottom:23px}.intro p{font-size:13px}.side{min-height:0}.footer{font-size:9px}}@media(max-width:390px){.status{font-size:10px;padding:7px 9px}.head{align-items:flex-start}.protocol{margin-top:2px}.config{min-height:130px}.footer{flex-direction:column;gap:5px}}
  </style>
</head>
<body><div class="wrap">
  <header class="top"><div class="brand"><div class="mark">P</div><div>P-X<small>PERSONAL SERVER</small></div></div><div class="status"><span class="dot"></span><span id="status">در حال بررسی سرویس</span></div></header>
  <main>
    <section class="intro"><div class="tag">پنل خصوصی اتصال</div><h1>کانفیگ شما، <span>آمادهٔ استفاده</span></h1><p>لینک را کپی کنید و در برنامهٔ سازگار با VLESS وارد کنید. این پنل با رمز عبور محافظت می‌شود.</p></section>
    <div class="grid">
      <section class="card main-card">
        <div class="head"><div class="title"><div class="icon">↗</div><div><h2>کانفیگ اتصال</h2><p>برای واردکردن در کلاینت VLESS</p></div></div><span class="protocol">VLESS</span></div>
        <div class="label"><span>لینک کانفیگ</span><span class="ready"><span class="dot"></span><span id="configStatus">در حال ساخت</span></span></div>
        <textarea id="config" class="config" readonly spellcheck="false" aria-label="لینک کانفیگ VLESS" placeholder="در حال دریافت کانفیگ…"></textarea>
        <div id="error" class="error" role="alert"></div>
        <div class="actions"><button id="copy" class="button" type="button" disabled>کپی کانفیگ</button></div>
        <p class="note">لینک شامل شناسهٔ دسترسی سرور است؛ فقط با افراد مورداعتماد به‌اشتراک بگذارید.</p>
      </section>
      <aside class="card side">
        <h2>روش اتصال</h2><div class="steps"><div class="step"><span class="num">01</span><p>روی «کپی کانفیگ» بزنید.</p></div><div class="step"><span class="num">02</span><p>در برنامهٔ سازگار با VLESS، افزودن از کلیپ‌بورد را انتخاب کنید.</p></div><div class="step"><span class="num">03</span><p>کانفیگ P-X را انتخاب و اتصال را روشن کنید.</p></div></div>
        <div class="divider"></div><div class="detail"><span>آدرس سرور</span><span id="host">—</span></div><div class="detail"><span>پورت</span><span>443</span></div><div class="detail"><span>حالت اتصال</span><span id="mode">—</span></div><div class="foot">اتصال مستقیم با REALITY تنظیم شده است؛ پنل خصوصی فقط از طریق SSH tunnel در دسترس است.</div>
      </aside>
    </div>
  </main><footer class="footer"><span><strong>P-X VPS</strong> · پنل شخصی VLESS</span><span>اطلاعات اتصال در حافظهٔ موقت مرورگر ذخیره نمی‌شود.</span></footer>
</div>
<script>
const field=document.getElementById('config'),button=document.getElementById('copy'),errorBox=document.getElementById('error');
async function load(){try{const r=await fetch('/api/config',{headers:{'Accept':'application/json'},cache:'no-store'});if(!r.ok)throw new Error('گرفتن کانفیگ ناموفق بود؛ صفحه را دوباره بارگذاری کنید.');const d=await r.json();field.value=d.uri;document.getElementById('host').textContent=d.host;document.getElementById('mode').textContent=d.mode_label;document.getElementById('status').textContent='سرویس آماده است';document.getElementById('configStatus').textContent='آمادهٔ کپی';button.disabled=false}catch(e){document.getElementById('status').textContent='سرویس در دسترس نیست';document.getElementById('configStatus').textContent='خطا';errorBox.textContent=e.message||'خطا در دریافت کانفیگ.';errorBox.classList.add('show')}}
button.addEventListener('click',async()=>{if(!field.value)return;try{await navigator.clipboard.writeText(field.value)}catch(_){field.focus();field.select();document.execCommand('copy')}button.textContent='کپی شد';setTimeout(()=>button.textContent='کپی کانفیگ',1600)});load();
</script></body></html>'''


def _panel_auth(credentials: HTTPBasicCredentials | None = Depends(_basic_auth)) -> None:
    expected_user = os.getenv("PANEL_USERNAME", "admin")
    expected_password = os.getenv("PANEL_PASSWORD", "")
    valid = bool(credentials and expected_password)
    if valid:
        valid = hmac.compare_digest(credentials.username.encode(), expected_user.encode()) and hmac.compare_digest(
            credentials.password.encode(), expected_password.encode()
        )
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="نام کاربری یا رمز عبور نادرست است.",
            headers={"WWW-Authenticate": "Basic"},
        )


@app.get("/", response_class=HTMLResponse, dependencies=[Depends(_panel_auth)])
def home() -> HTMLResponse:
    page = PAGE.replace('<span>443</span>', f'<span>{os.getenv("VLESS_PORT", "443")}</span>')
    return HTMLResponse(page, headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/api/config", dependencies=[Depends(_panel_auth)])
def config() -> JSONResponse:
    data: dict[str, Any] = build_client_config(
        mode=os.getenv("MODE", ""),
        host=os.getenv("PUBLIC_HOST", ""),
        client_uuid=os.getenv("CLIENT_UUID", ""),
        port=int(os.getenv("VLESS_PORT", "443")),
        reality_public_key=os.getenv("REALITY_PUBLIC_KEY", ""),
        reality_short_id=os.getenv("REALITY_SHORT_ID", ""),
        reality_server_name=os.getenv("REALITY_SERVER_NAME", "www.microsoft.com"),
    )
    return JSONResponse(data, headers={"Cache-Control": "no-store, max-age=0"})


@app.get("/healthz")
def health() -> JSONResponse:
    return JSONResponse({"status": "ok", "service": "P-X VPS"})


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots() -> PlainTextResponse:
    return PlainTextResponse("User-agent: *\nDisallow: /\n")
