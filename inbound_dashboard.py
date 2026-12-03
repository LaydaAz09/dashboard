import html
import io

import altair as alt
import pandas as pd
import streamlit as st

# =====================================================================
# KONFIGURASI
# =====================================================================

TITLE = "Inbound Call Center (Voice)"

# Target KPI (sesuai dashboard contoh)
TARGET_ABANDON = 5.0   # % Abandoned Rate harus di bawah ini
TARGET_ANSWER = 95.0   # % Answer Rate harus minimal segini
TARGET_SL = 95.0       # % SL Within 20 Sec harus minimal segini

# Kolom di sheet data (per 30 menit)
COLS = {
    "COF": "offered",                  # Call Offered
    "ACD Calls": "answered",           # Call Answered
    "Aban Calls": "abandoned",         # Abandoned Call
    "Call within 20 sec": "within20",  # Call Within 20 Sec
}
REQUIRED = ["DATE"] + list(COLS.keys())

MONTHS = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
          "Agustus", "September", "Oktober", "November", "Desember"]
MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]

DARK = "#0F5C36"
MID = "#1E8E55"
LIGHT = "#8FD19E"
RED = "#E5393B"
INK = "#17301F"
MUTED = "#6B8576"


# =====================================================================
# BACA & OLAH DATA
# =====================================================================

def _hour_of_day(df: pd.DataFrame) -> pd.Series:
    """Jam mulai tiap baris 30 menit. Dibaca dari kolom 'TIME LAST' (jam selesai)."""
    if "TIME LAST" in df.columns:
        end = pd.to_datetime(df["TIME LAST"].astype(str).str.strip(), format="%I:%M%p", errors="coerce")
        hour = (end - pd.Timedelta(minutes=30)).dt.hour
        if hour.notna().all():
            return hour.astype(int)
    # cadangan: urutan baris dalam satu hari (2 baris = 1 jam)
    return (df.groupby("DATE").cumcount() // 2).clip(upper=23)


def load_data(file_bytes: bytes) -> pd.DataFrame:
    """Cari sheet yang berisi data call tracking per 30 menit, lalu rapikan."""
    xls = pd.ExcelFile(io.BytesIO(file_bytes))
    best = None
    for sheet in xls.sheet_names:
        df = xls.parse(sheet)
        df.columns = [str(c).strip() for c in df.columns]
        if all(c in df.columns for c in REQUIRED) and (best is None or len(df) > len(best)):
            best = df
    if best is None:
        raise ValueError("Kolom " + ", ".join(REQUIRED) + " tidak ditemukan di sheet mana pun.")

    df = best.copy()
    df["DATE"] = pd.to_datetime(df["DATE"], errors="coerce")
    df = df.dropna(subset=["DATE"]).reset_index(drop=True)
    for c in COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    df["jam"] = _hour_of_day(df)
    df["tanggal"] = df["DATE"].dt.date
    out = df[["tanggal", "jam"] + list(COLS.keys())].rename(columns=COLS)
    return out


def pct(a, b):
    return a / b * 100 if b else 0.0


def add_rates(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["abandon_rate"] = [pct(a, b) for a, b in zip(df["abandoned"], df["offered"])]
    df["answer_rate"] = [pct(a, b) for a, b in zip(df["answered"], df["offered"])]
    df["sl_rate"] = [pct(a, b) for a, b in zip(df["within20"], df["offered"])]
    return df


def build_daily(df: pd.DataFrame) -> pd.DataFrame:
    metrics = ["offered", "answered", "abandoned", "within20"]
    daily = df.groupby("tanggal")[metrics].sum().reset_index()
    daily[metrics] = daily[metrics].astype(int)
    daily = add_rates(daily)
    daily["label"] = [f"{d.day} {MONTHS_SHORT[d.month - 1]}" for d in daily["tanggal"]]
    return daily


def build_total(daily: pd.DataFrame) -> dict:
    t = {m: int(daily[m].sum()) for m in ["offered", "answered", "abandoned", "within20"]}
    t["abandon_rate"] = pct(t["abandoned"], t["offered"])
    t["answer_rate"] = pct(t["answered"], t["offered"])
    t["sl_rate"] = pct(t["within20"], t["offered"])
    return t


# =====================================================================
# FORMAT
# =====================================================================

def fmt_int(x):
    return f"{int(x):,}".replace(",", ".")


def fmt_pct(x):
    return f"{x:.2f}%".replace(".", ",")


def format_range(picked) -> str:
    """Contoh: '1 – 30 November 2026'."""
    if hasattr(picked, "year"):
        picked = (picked,)
    picked = tuple(picked)
    if not picked:
        return ""
    a, b = picked[0], picked[-1]
    if a > b:
        a, b = b, a
    if a == b:
        return f"{a.day} {MONTHS[a.month - 1]} {a.year}"
    if (a.year, a.month) == (b.year, b.month):
        return f"{a.day} – {b.day} {MONTHS[b.month - 1]} {b.year}"
    if a.year == b.year:
        return f"{a.day} {MONTHS[a.month - 1]} – {b.day} {MONTHS[b.month - 1]} {b.year}"
    return f"{a.day} {MONTHS[a.month - 1]} {a.year} – {b.day} {MONTHS[b.month - 1]} {b.year}"


# =====================================================================
# IKON (SVG)
# =====================================================================

ICONS = {
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
    "headphones": '<path d="M3 18v-6a9 9 0 0 1 18 0v6"/><path d="M21 19a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3zM3 19a2 2 0 0 0 2 2h1a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2H3z"/>',
    "x_circle": '<circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "bar_chart": '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    "users": '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "x": '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
    "activity": '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
    "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>',
}


def svg(name, size=22, stroke=2):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'fill="none" stroke="currentColor" stroke-width="{stroke}" stroke-linecap="round" '
            f'stroke-linejoin="round">{ICONS[name]}</svg>')


# =====================================================================
# TEMA
# =====================================================================

CSS = """
<style>
.stApp { background:#F1F5F3; color:%%INK%%;
  font-family:"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif; }
.block-container { padding-top:1rem; padding-bottom:3rem; max-width:1500px; }
header[data-testid="stHeader"] { background:transparent; }
footer { visibility:hidden; }

.hero { position:relative; overflow:hidden; border-radius:18px; padding:1.7rem 2rem 1.6rem;
  background:linear-gradient(110deg,#0A4A2B 0%,#0F6B3C 55%,#2FA264 100%); color:#fff;
  margin-bottom:1rem; box-shadow:0 10px 28px rgba(10,74,43,.22); min-height:122px; }
.hero:before { content:""; position:absolute; right:-40px; top:-60px; width:420px; height:300px;
  background:rgba(255,255,255,.07); transform:skewX(-24deg); }
.hero:after { content:""; position:absolute; right:140px; top:-60px; width:90px; height:300px;
  background:rgba(255,255,255,.05); transform:skewX(-24deg); }
.hero-title { font-size:2.1rem; font-weight:800; line-height:1.15; position:relative; z-index:2; color:#fff; }
.hero-sub { font-size:1.25rem; font-weight:600; margin-top:.25rem; position:relative; z-index:2; color:#fff; }
.hero-art { position:absolute; right:250px; top:50%; transform:translateY(-50%); color:rgba(255,255,255,.22);
  z-index:1; }
.hero-period { position:absolute; right:1.6rem; bottom:1.1rem; z-index:3; display:flex; align-items:center;
  gap:.7rem; background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.28);
  border-radius:14px; padding:.55rem 1rem; }
.hero-period .lbl { font-size:.72rem; opacity:.9; color:#fff; }
.hero-period .val { font-size:1rem; font-weight:700; color:#fff; }

.kpis { display:flex; gap:1rem; flex-wrap:wrap; margin-bottom:1.1rem; }
.grp { display:grid; gap:.8rem; }
.grp.left { grid-template-columns:repeat(4,minmax(0,1fr)); flex:4 1 560px; }
.grp.right { grid-template-columns:repeat(3,minmax(0,1fr)); flex:3 1 460px;
  padding-left:1rem; border-left:2px solid #DCE7E0; }
.kpi { display:flex; align-items:center; gap:.8rem; background:#fff; border-radius:16px;
  padding:.95rem 1rem; box-shadow:0 2px 10px rgba(23,48,31,.06); border:1px solid #E3ECE6; }
.kpi.alert { background:#FDECEC; border-color:#F6CFCF; }
.ico { width:46px; height:46px; border-radius:50%; background:%%DARK%%; color:#fff; flex:none;
  display:flex; align-items:center; justify-content:center; }
.ico.red { background:%%RED%%; }
.kpi-body { min-width:0; flex:1; }
.kpi-label { font-size:.76rem; color:#33473B; line-height:1.15; font-weight:600; }
.kpi-value { font-size:1.9rem; font-weight:800; color:%%DARK%%; line-height:1.15; margin-top:.1rem; }
.kpi-value.bad { color:%%RED%%; }
.kpi-target { font-size:.7rem; color:%%MUTED%%; margin-top:.05rem; }
.badge { width:28px; height:28px; border-radius:50%; flex:none; display:flex; align-items:center;
  justify-content:center; color:#fff; background:#22A45D; }
.badge.bad { background:%%RED%%; }

.sec { display:flex; align-items:center; gap:.55rem; font-weight:800; font-size:1.02rem; color:%%DARK%%;
  margin:.1rem 0 .6rem; }
.sec-ic { color:%%DARK%%; display:flex; }
.sec-note { font-size:.78rem; color:%%MUTED%%; margin:-.35rem 0 .6rem 0; }

.tbl-scroll { max-height:640px; overflow:auto; border-radius:12px; border:1px solid #DCE7E0; background:#fff; }
table.dtbl { width:100%; border-collapse:separate; border-spacing:0; font-size:.8rem; }
table.dtbl th { position:sticky; top:0; z-index:2; background:%%DARK%%; color:#fff; font-weight:700;
  font-size:.72rem; padding:.55rem .55rem; text-align:center; white-space:nowrap; }
table.dtbl td { padding:.42rem .55rem; text-align:center; border-bottom:1px solid #E6EEE9; color:%%INK%%;
  white-space:nowrap; background:#fff; }
table.dtbl td:first-child { text-align:left; font-weight:600; }
table.dtbl td.good { background:#DDF1E4; }
table.dtbl td.bad { background:#F9D6D5; color:#B42224; font-weight:700; }
table.dtbl tr.total td { position:sticky; bottom:0; background:#E4F2B8 !important; font-weight:800;
  border-top:2px solid %%DARK%%; border-bottom:none; }

.welcome { background:#fff; border:1px dashed #9CCFB4; border-radius:16px; padding:2rem;
  text-align:center; color:%%MUTED%%; }
.welcome b { color:%%DARK%%; }

section[data-testid="stFileUploaderDropzone"], div[data-testid="stFileUploadDropzone"] {
  background:#E8F5EE; border:2px dashed #7CC9A0; border-radius:14px; padding:1.1rem; }
section[data-testid="stFileUploaderDropzone"] button, div[data-testid="stFileUploadDropzone"] button {
  background:%%DARK%%; border:none; border-radius:10px; }
section[data-testid="stFileUploaderDropzone"] button *, div[data-testid="stFileUploadDropzone"] button * {
  color:#fff !important; }
div[data-testid="stVerticalBlockBorderWrapper"] { background:#fff; border-radius:16px; border-color:#DCE7E0; }
</style>
""".replace("%%DARK%%", DARK).replace("%%RED%%", RED).replace("%%INK%%", INK).replace("%%MUTED%%", MUTED)


# =====================================================================
# KOMPONEN
# =====================================================================

def card():
    try:
        return st.container(border=True)
    except TypeError:
        return st.container()


def show_chart(chart):
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)


def section(title, icon, note=None):
    st.markdown(f'<div class="sec"><span class="sec-ic">{svg(icon, 20)}</span>{html.escape(title)}</div>',
                unsafe_allow_html=True)
    if note:
        st.markdown(f'<div class="sec-note">{html.escape(note)}</div>', unsafe_allow_html=True)


def hero(subtitle, periode, target):
    period_html = ""
    if periode:
        period_html = (f'<div class="hero-period">{svg("calendar", 26)}<div><div class="lbl">Periode</div>'
                       f'<div class="val">{html.escape(periode)}</div></div></div>')
    target.markdown(
        f'<div class="hero"><div class="hero-art">{svg("headphones", 120, 1.4)}</div>'
        f'<div class="hero-title">{html.escape(TITLE)}</div>'
        f'<div class="hero-sub">{html.escape(subtitle)}</div>{period_html}</div>',
        unsafe_allow_html=True,
    )


def kpi_cards(t):
    def count_card(icon, label, value, alert=False):
        return (f'<div class="kpi{" alert" if alert else ""}"><div class="ico{" red" if alert else ""}">'
                f'{svg(icon)}</div><div class="kpi-body"><div class="kpi-label">{label}</div>'
                f'<div class="kpi-value">{fmt_int(value)}</div></div></div>')

    def rate_card(icon, label, target, value, ok):
        badge = (f'<div class="badge">{svg("check", 16, 3)}</div>' if ok
                 else f'<div class="badge bad">{svg("x", 16, 3)}</div>')
        return (f'<div class="kpi"><div class="ico">{svg(icon)}</div><div class="kpi-body">'
                f'<div class="kpi-label">{label}</div><div class="kpi-target">{target}</div>'
                f'<div class="kpi-value{"" if ok else " bad"}">{fmt_pct(value)}</div></div>{badge}</div>')

    left = (count_card("phone", "Call<br>Offered", t["offered"])
            + count_card("headphones", "Call<br>Answered", t["answered"])
            + count_card("x_circle", "Abandoned<br>Call", t["abandoned"], alert=True)
            + count_card("clock", "Call Within<br>20 Sec", t["within20"]))
    right = (rate_card("bar_chart", "% Abandoned Rate", f"Target &lt; {TARGET_ABANDON:g}%",
                       t["abandon_rate"], t["abandon_rate"] < TARGET_ABANDON)
             + rate_card("users", "% Answer Rate", f"Target ≥ {TARGET_ANSWER:g}%",
                         t["answer_rate"], t["answer_rate"] >= TARGET_ANSWER)
             + rate_card("clock", "% SL Within 20 Sec", f"Target ≥ {TARGET_SL:g}%",
                         t["sl_rate"], t["sl_rate"] >= TARGET_SL))
    st.markdown(f'<div class="kpis"><div class="grp left">{left}</div><div class="grp right">{right}</div></div>',
                unsafe_allow_html=True)


def daily_table(daily, total):
    heads = ["Date", "Call Offered", "Call Answered", "Abandoned Call", "Call Within 20 Sec",
             "% Abandoned Rate", "% Answer Rate", "% SL Within 20 Sec"]
    parts = ['<div class="tbl-scroll"><table class="dtbl"><thead><tr>']
    parts += [f"<th>{h}</th>" for h in heads]
    parts.append("</tr></thead><tbody>")

    def cells(label, r, colored=True):
        c_ab = "bad" if r["abandon_rate"] >= TARGET_ABANDON else "good"
        c_an = "bad" if r["answer_rate"] < TARGET_ANSWER else "good"
        c_sl = "bad" if r["sl_rate"] < TARGET_SL else "good"
        if not colored:
            c_ab = c_an = c_sl = ""
        return (f"<td>{html.escape(label)}</td><td>{fmt_int(r['offered'])}</td><td>{fmt_int(r['answered'])}</td>"
                f"<td>{fmt_int(r['abandoned'])}</td><td>{fmt_int(r['within20'])}</td>"
                f'<td class="{c_ab}">{fmt_pct(r["abandon_rate"])}</td>'
                f'<td class="{c_an}">{fmt_pct(r["answer_rate"])}</td>'
                f'<td class="{c_sl}">{fmt_pct(r["sl_rate"])}</td>')

    for _, r in daily.iterrows():
        parts.append("<tr>" + cells(r["label"], r) + "</tr>")
    parts.append('<tr class="total">' + cells("Total", total, colored=False) + "</tr>")
    parts.append("</tbody></table></div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


# =====================================================================
# GRAFIK
# =====================================================================

def volume_chart(daily, height=250):
    n = len(daily)
    order = daily["label"].tolist()
    labels = n <= 16
    axis = alt.Axis(labelAngle=0 if n <= 16 else -60, labelFontSize=10, title=None, ticks=False,
                    domain=False, labelColor=INK)

    if hasattr(alt, "XOffset"):  # Altair 5: dua bar berdampingan
        long = daily.melt(id_vars=["label"], value_vars=["offered", "answered"],
                          var_name="metrik", value_name="jumlah")
        long["metrik"] = long["metrik"].map({"offered": "Call Offered", "answered": "Call Answered"})
        base = alt.Chart(long).encode(
            x=alt.X("label:N", sort=order, axis=axis),
            xOffset=alt.XOffset("metrik:N"),
            y=alt.Y("jumlah:Q", title=None, axis=alt.Axis(gridColor="#E6EEE9", domain=False, labelColor=MUTED)),
            color=alt.Color("metrik:N", legend=alt.Legend(orient="top", title=None, direction="horizontal"),
                            scale=alt.Scale(domain=["Call Offered", "Call Answered"], range=[DARK, LIGHT])),
            tooltip=[alt.Tooltip("label:N", title="Tanggal"), alt.Tooltip("metrik:N", title=""),
                     alt.Tooltip("jumlah:Q", title="Jumlah", format=",d")],
        )
        chart = base.mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        if labels:
            chart = chart + base.mark_text(dy=-6, fontSize=9, fontWeight="bold").encode(
                text="jumlah:Q", color=alt.value(INK))
    else:  # Altair 4: bar offered (gelap) di belakang, answered (terang) di depan
        w = max(6, min(22, int(560 / max(n, 1)) - 4))
        x = alt.X("label:N", sort=order, axis=axis)
        grid = alt.Axis(gridColor="#E6EEE9", domain=False, labelColor=MUTED)
        b1 = alt.Chart(daily).mark_bar(color=DARK, size=w).encode(
            x=x, y=alt.Y("offered:Q", title=None, axis=grid),
            tooltip=[alt.Tooltip("label:N", title="Tanggal"), alt.Tooltip("offered:Q", title="Call Offered", format=",d"),
                     alt.Tooltip("answered:Q", title="Call Answered", format=",d")])
        b2 = alt.Chart(daily).mark_bar(color=LIGHT, size=max(3, w // 2)).encode(
            x=x, y=alt.Y("answered:Q", title=None))
        chart = b1 + b2
    return chart.properties(height=height).configure_view(strokeWidth=0)


def kpi_chart(daily, height=250):
    n = len(daily)
    order = daily["label"].tolist()
    names = {"abandon_rate": "Abandon Rate", "answer_rate": "Answer Rate", "sl_rate": "SL Within 20 Sec"}
    colors = {"Abandon Rate": RED, "Answer Rate": DARK, "SL Within 20 Sec": "#4CAF72"}
    long = daily.melt(id_vars=["label"], value_vars=list(names.keys()), var_name="metrik", value_name="nilai")
    long["metrik"] = long["metrik"].map(names)
    long["teks"] = [f"{v:.2f}%".replace(".", ",") for v in long["nilai"]]

    base = alt.Chart(long).encode(
        x=alt.X("label:N", sort=order, title=None,
                axis=alt.Axis(labelAngle=0 if n <= 16 else -60, labelFontSize=10, ticks=False, domain=False,
                              labelColor=INK)),
        y=alt.Y("nilai:Q", title=None, scale=alt.Scale(domain=[0, 112]),
                axis=alt.Axis(values=[0, 20, 40, 60, 80, 100], labelExpr="datum.value + '%'",
                              gridColor="#E6EEE9", domain=False, labelColor=MUTED)),
        color=alt.Color("metrik:N", legend=alt.Legend(orient="top", title=None, direction="horizontal"),
                        scale=alt.Scale(domain=list(colors.keys()), range=list(colors.values()))),
        tooltip=[alt.Tooltip("label:N", title="Tanggal"), alt.Tooltip("metrik:N", title=""),
                 alt.Tooltip("teks:N", title="Nilai")],
    )
    chart = base.mark_line(point=alt.OverlayMarkDef(size=28), strokeWidth=2)
    if n <= 16:  # label angka hanya kalau harinya sedikit; SL ditaruh di bawah titik supaya tidak bertabrakan
        for metrik, dy in [("Abandon Rate", -9), ("Answer Rate", -9), ("SL Within 20 Sec", 13)]:
            chart = chart + base.transform_filter(alt.datum.metrik == metrik).mark_text(
                dy=dy, fontSize=8, fontWeight="bold").encode(text="teks:N")
    return chart.properties(height=height).configure_view(strokeWidth=0)


def hourly_chart(hourly, height=230):
    hourly = hourly.copy()
    hourly["jam_label"] = [f"{h:02d}:00" for h in hourly["jam"]]
    order = hourly["jam_label"].tolist()
    chart = alt.Chart(hourly).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("jam_label:N", sort=order, title=None,
                axis=alt.Axis(labelAngle=-45, labelFontSize=10, ticks=False, domain=False, labelColor=INK)),
        y=alt.Y("offered:Q", title=None, axis=alt.Axis(gridColor="#E6EEE9", domain=False, labelColor=MUTED)),
        color=alt.Color("offered:Q", legend=None, scale=alt.Scale(range=["#CDEBD3", DARK])),
        tooltip=[alt.Tooltip("jam_label:N", title="Jam"),
                 alt.Tooltip("offered:Q", title="Call Offered", format=",d"),
                 alt.Tooltip("answered:Q", title="Call Answered", format=",d"),
                 alt.Tooltip("abandoned:Q", title="Abandoned", format=",d")],
    )
    return chart.properties(height=height).configure_view(strokeWidth=0)


# =====================================================================
# HALAMAN
# =====================================================================

def date_picker(dmin, dmax):
    try:  # Streamlit baru: format DD/MM/YYYY
        return st.date_input("Periode", value=(dmin, dmax), min_value=dmin, max_value=dmax,
                             format="DD/MM/YYYY", help="Pilih tanggal awal dan tanggal akhir.")
    except TypeError:  # Streamlit lama
        return st.date_input("Periode", value=(dmin, dmax), min_value=dmin, max_value=dmax,
                             help="Pilih tanggal awal dan tanggal akhir.")


def main():
    st.set_page_config(page_title=TITLE, page_icon="🎧", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)

    hero_slot = st.empty()

    # ---------- Upload ----------
    data, picked, error = None, None, None
    with card():
        section("Upload data", "upload", "Upload file Data Call Tracking (.xls / .xlsx), lalu pilih rentang tanggalnya")
        c1, c2 = st.columns([3, 2])
        with c1:
            uploaded = st.file_uploader("File Data Call Tracking", type=["xls", "xlsx"])
            if uploaded is not None:
                try:
                    data = load_data(uploaded.getvalue())
                except ImportError:
                    error = "File .xls butuh library xlrd. Jalankan dulu: pip install xlrd"
                except Exception as e:
                    error = f"File gagal dibaca: {e}"
        with c2:
            if data is not None and not data.empty:
                picked = date_picker(min(data["tanggal"]), max(data["tanggal"]))
            else:
                st.markdown('<div class="sec-note" style="margin-top:2rem">Tanggal bisa dipilih setelah file diupload.</div>',
                            unsafe_allow_html=True)

    if error:
        hero("Performance Update", "", hero_slot)
        st.error(error)
        return
    if data is None or data.empty:
        hero("Performance Update", "", hero_slot)
        st.markdown('<div class="welcome"><b>Belum ada file.</b><br>Upload file Data Call Tracking '
                    'di kotak di atas, nanti dashboard-nya muncul otomatis.</div>', unsafe_allow_html=True)
        return

    # ---------- Filter tanggal ----------
    picked = tuple(picked) if not hasattr(picked, "year") else (picked,)
    start, end = (picked[0], picked[-1]) if picked else (data["tanggal"].min(), data["tanggal"].max())
    if start > end:
        start, end = end, start
    view = data[(data["tanggal"] >= start) & (data["tanggal"] <= end)]
    if view.empty:
        hero("Performance Update", "", hero_slot)
        st.warning("Tidak ada data di rentang tanggal itu.")
        return

    periode = format_range((start, end))
    daily = build_daily(view)
    total = build_total(daily)
    hero(f"Performance Update | {periode}", periode, hero_slot)
    kpi_cards(total)

    # ---------- Tabel + grafik ----------
    left, right = st.columns([1.05, 1])
    with left:
        with card():
            section(f"Daily Performance ({periode})", "calendar")
            daily_table(daily, total)
    with right:
        with card():
            section(f"Daily Call Volume ({periode})", "bar_chart")
            show_chart(volume_chart(daily))
        with card():
            section("Daily KPI Performance", "activity")
            show_chart(kpi_chart(daily))

    # ---------- Per jam ----------
    hourly = view.groupby("jam")[["offered", "answered", "abandoned"]].sum().reset_index()
    peak_day = daily.loc[daily["offered"].idxmax()]
    low_day = daily.loc[daily["offered"].idxmin()]
    peak_hour = hourly.loc[hourly["offered"].idxmax()]
    note = (f"Hari tersibuk: {peak_day['label']} ({fmt_int(peak_day['offered'])} call)  ·  "
            f"Hari tersepi: {low_day['label']} ({fmt_int(low_day['offered'])} call)  ·  "
            f"Jam tersibuk: {int(peak_hour['jam']):02d}:00 ({fmt_int(peak_hour['offered'])} call)")
    with card():
        section("Call Volume per Jam", "clock", note)
        show_chart(hourly_chart(hourly))


if __name__ == "__main__":
    main()
