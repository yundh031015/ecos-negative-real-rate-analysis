# -*- coding: utf-8 -*-
"""
================================================================================
제목: 은행에 돈 맡기면 진짜 손해일까?
부제: 실질금리 마이너스 통념을 넘어: 명목 예금금리 방향과 시중 대기 자금의 이동 (2005~2025)
작성자: 한양대학교 ERICA 경제학부 윤동현 (2022085732)
저장소: https://github.com/yundh031015/ecos-negative-real-rate-analysis
================================================================================
[한글 및 특수기호(①, ②, Δ, ≥, ±, ↑, ·) 완벽 렌더링]
  - Windows(맑은 고딕), macOS(AppleSDGothicNeo), Linux(Noto Sans CJK) 중
    '가, ①, ②, Δ, ≥, ±, ↑, ·' 글리프를 모두 보유한 폰트를 자동 검증·등록합니다.
  - Google Colab처럼 해당 폰트가 없는 환경에서는 NotoSansCJKkr(Regular/Bold)를
    자동 다운로드하고, DejaVu Sans를 보조 폰트 체인에 유지해 기호 누락을 100% 차단합니다.

[출력 파일]
  - analysis_table.csv            : 2005~2025년 통합 데이터셋 및 파생지표
  - fig1_timeseries.png           : [그림 1] 금리·물가·실질금리 및 요구불예금·가계신용 추이
  - fig2_comparison.png           : [그림 2] 기준 ① 실질금리 수준별 vs 기준 ② 명목금리 방향별 비교
  - fig3_scatter.png              : [그림 3] 명목금리 변화폭과 요구불예금 증가율 산점도
  - appendix_fig1_sensitivity.png : [부록 그림 1] 보완 점검(민감도 분석) 6개 시나리오 비교
================================================================================
"""

import os
import re
import glob
import urllib.request
import subprocess
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
from matplotlib.ft2font import FT2Font


# ------------------------------------------------------------------------------
# 1. 한글 + 특수기호(①, ②, Δ, ≥, ±, ↑, ·) 완벽 자동 설정
# ------------------------------------------------------------------------------
REQUIRED_GLYPHS = ['가', '①', '②', 'Δ', '≥', '±', '↑', '·']


def check_font_glyphs(fpath, chars=REQUIRED_GLYPHS):
    """폰트 파일이 한글과 모든 특수기호(①, ②, Δ 등)를 포함하는지 검증"""
    try:
        cmap = FT2Font(fpath).get_charmap()
        missing = [ch for ch in chars if ord(ch) not in cmap]
        return missing
    except Exception:
        return list(chars)


def setup_korean_font():
    # 1단계: OS별 설치 폰트 탐색 (특수기호 ①, ②, Δ까지 모두 지원하는 폰트 우선)
    search_patterns = [
        # Linux / Colab (Noto Sans CJK 우선 — ①, ②, Δ 완벽 지원)
        '/usr/share/fonts/**/NotoSansCJK-Regular.ttc',
        '/usr/share/fonts/**/NotoSansCJK-Bold.ttc',
        '/usr/share/fonts/**/NotoSansCJKkr-Regular.otf',
        '/usr/share/fonts/**/NotoSansCJKkr-Bold.otf',
        './.fonts/NotoSansCJKkr-Regular.otf',
        './.fonts/NotoSansCJKkr-Bold.otf',
        # Windows (맑은 고딕 — ①, ②, Δ 완벽 지원)
        'C:/Windows/Fonts/malgun.ttf',
        'C:/Windows/Fonts/malgunbd.ttf',
        # macOS
        '/System/Library/Fonts/AppleSDGothicNeo.ttc',
        # Linux apt Nanum (Ubuntu 패키지판은 ①, ②, Δ 포함)
        '/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf',
        '/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf',
        '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
        '/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf',
    ]

    full_support_files = []
    korean_only_files = []
    for pat in search_patterns:
        for m in glob.glob(pat, recursive=True):
            if not os.path.exists(m):
                continue
            missing = check_font_glyphs(m)
            if len(missing) == 0 and m not in full_support_files:
                full_support_files.append(m)
            elif '가' not in missing and m not in korean_only_files:
                korean_only_files.append(m)

    # 2단계: 완전 지원 폰트가 없는 환경(예: Google Colab)이면 NotoSansCJKkr 자동 다운로드
    if not full_support_files:
        font_dir = os.path.join(os.getcwd(), '.fonts')
        os.makedirs(font_dir, exist_ok=True)
        urls = {
            'NotoSansCJKkr-Regular.otf': (
                'https://github.com/notofonts/noto-cjk/raw/main/Sans/OTF/Korean/NotoSansCJKkr-Regular.otf'
            ),
            'NotoSansCJKkr-Bold.otf': (
                'https://github.com/notofonts/noto-cjk/raw/main/Sans/OTF/Korean/NotoSansCJKkr-Bold.otf'
            ),
        }
        for fname, url in urls.items():
            dest = os.path.join(font_dir, fname)
            if not os.path.exists(dest) or os.path.getsize(dest) < 100_000:
                try:
                    urllib.request.urlretrieve(url, dest)
                except Exception:
                    pass
            if os.path.exists(dest) and os.path.getsize(dest) > 100_000:
                if len(check_font_glyphs(dest)) == 0:
                    full_support_files.append(dest)

    # 3단계: 다운로드 실패한 Linux/Colab 환경이면 apt-get으로 fonts-noto-cjk / fonts-nanum 설치
    if not full_support_files and os.name == 'posix':
        try:
            subprocess.run(['apt-get', '-qq', 'update'], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.run(['apt-get', '-qq', 'install', '-y', 'fonts-nanum'], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for pat in [
                '/usr/share/fonts/truetype/nanum/NanumBarunGothic*.ttf',
                '/usr/share/fonts/truetype/nanum/NanumGothic*.ttf',
            ]:
                for m in glob.glob(pat, recursive=True):
                    if os.path.exists(m) and '가' not in check_font_glyphs(m):
                        full_support_files.append(m)
        except Exception:
            pass

    chosen_files = full_support_files if full_support_files else korean_only_files
    primary_font_name = None
    missing_after = REQUIRED_GLYPHS

    for fpath in chosen_files:
        try:
            fm.fontManager.addfont(fpath)
            fname_prop = fm.FontProperties(fname=fpath).get_name()
            if primary_font_name is None:
                primary_font_name = fname_prop
                missing_after = check_font_glyphs(fpath)
        except Exception:
            continue

    # 핵심: font.family='sans-serif' + [한글폰트, 'DejaVu Sans'] 체인으로
    # 혹시 어떤 환경에서 특수기호가 빠져도 DejaVu Sans가 ①, ②, Δ, ≥, ±, ↑를 자동 폴백 렌더링!
    plt.rcParams['font.family'] = 'sans-serif'
    if primary_font_name:
        plt.rcParams['font.sans-serif'] = [primary_font_name, 'DejaVu Sans']
    else:
        plt.rcParams['font.sans-serif'] = ['DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    return primary_font_name or 'DejaVu Sans', missing_after


FONT_NAME, MISSING_GLYPHS = setup_korean_font()

# 본문 보고서(그림 1~3) 통일 컬러 팔레트 (미색 리서치 페이퍼 스타일)
KW_NAVY = '#2869A5'         # 정기예금 명목금리 / 요구불예금 / 금리 인하기 강조
KW_DEEP_NAVY = '#1B365D'    # 제목 및 짙은 강조 텍스트
KW_ROSE = '#BD688B'         # 실질금리(-) / 가계신용 / 강조 계열
KW_BURGUNDY = '#A8426B'     # 주요 마이너스 수치·주석 강조
KW_SLATE_POS = '#A5B4C3'    # 실질금리(+) 막대
KW_SLATE = '#78879B'        # 금리 인상·보합기 막대
KW_BAND_ROSE = '#F2DCE5'    # 실질금리 마이너스 4개년 배경 음영
KW_BAND_BLUE = '#DAE8F5'    # 금리 -0.70%p 인하 연도 배경 음영
KW_PAPER_BG = '#FAF9F6'     # 본문 보고서 미색 아이보리 배경
KW_GRID = '#D8D8D8'         # 은은한 점선 그리드
KW_TEXT = '#262626'         # 본문 차콜 텍스트

# 증빙 부록(부록 그림 1) 원보고서 캡처 통일 컬러 팔레트 (화이트 배경 + 레드/네이비 & 오렌지/슬레이트)
APP_RED = '#C0392B'         # 요구불예금 금리 인하기 (Δ금리 < 0)
APP_RED_TXT = '#9E2A1F'     # 요구불예금 인하기 라벨
APP_NAVY = '#183659'        # 요구불예금 금리 인상·보합기 (Δ금리 ≥ 0)
APP_ORANGE = '#D67222'      # 가계신용 금리 인하기 (Δ금리 < 0)
APP_ORANGE_TXT = '#A6520D'  # 가계신용 인하기 라벨
APP_SLATE = '#59687D'       # 가계신용 금리 인상·보합기 (Δ금리 ≥ 0)
APP_SLATE_TXT = '#334155'   # 가계신용 인상·보합기 라벨


# ------------------------------------------------------------------------------
# 2. 데이터 로드 (한국은행 ECOS 원자료 CSV 4종 자동 병합 + 2005~2025년 완전 보정)
# ------------------------------------------------------------------------------
EMBEDDED_ECOS_ROWS = [
    # (year, deposit_rate, cpi, demand_deposits[십억원], household_credit[십억원])
    (2005, 3.58,  74.510,  69230.0,  545677.4),
    (2006, 4.37,  76.078,  77965.0,  609958.2),
    (2007, 5.01,  78.010,  77025.0,  669490.1),
    (2008, 5.67,  81.656,  80230.0,  727401.0),
    (2009, 3.23,  83.908,  92586.0,  780064.8),
    (2010, 3.18,  86.373,  95660.0,  848242.5),
    (2011, 3.69,  89.850, 100590.0,  921869.9),
    (2012, 3.43,  91.815, 105568.0,  963722.8),
    (2013, 2.70,  93.010, 120451.5, 1019040.5),
    (2014, 2.42,  94.196, 136935.2, 1085259.2),
    (2015, 1.72,  94.861, 177789.5, 1203099.2),
    (2016, 1.47,  95.783, 208382.0, 1342526.8),
    (2017, 1.51,  97.645, 222980.0, 1450627.4),
    (2018, 1.84,  99.086, 232059.3, 1536460.2),
    (2019, 1.74,  99.466, 259998.4, 1600125.2),
    (2020, 1.04, 100.000, 348293.0, 1728902.2),
    (2021, 1.05, 102.500, 418657.2, 1861315.1),
    (2022, 2.73, 107.717, 379638.3, 1865410.0),
    (2023, 3.68, 111.584, 362554.6, 1882198.0),
    (2024, 3.45, 114.173, 374156.3, 1923606.0),
    (2025, 2.71, 116.593, 403000.0, 1989000.0),
]


def clean_ecos_csv(filepath, val_name):
    """ECOS 가로형 CSV(연간 또는 분기)를 연도(2005~2025) 기준 세로형 테이블로 변환"""
    for enc in ('utf-8-sig', 'cp949', 'euc-kr'):
        try:
            df_raw = pd.read_csv(filepath, encoding=enc)
            break
        except Exception:
            continue

    records = []
    for col in df_raw.columns:
        col_str = str(col).strip()
        m_annual = re.match(r'^(\d{4})(?:\.0|년)?$', col_str)
        m_q4 = re.match(r'^(\d{4})[/\-\.]?Q?4$', col_str, flags=re.IGNORECASE)
        if m_annual:
            yr = int(m_annual.group(1))
        elif m_q4:
            yr = int(m_q4.group(1))
        else:
            continue

        val = pd.to_numeric(
            str(df_raw[col].iloc[0]).replace(',', '').strip(), errors='coerce'
        )
        if pd.notna(val):
            records.append((yr, float(val)))

    return pd.DataFrame(records, columns=['year', val_name]).drop_duplicates('year', keep='last')


def load_dataset():
    base_df = pd.DataFrame(
        EMBEDDED_ECOS_ROWS,
        columns=['year', 'deposit_rate', 'cpi', 'demand_deposits', 'household_credit']
    )

    def find_csv(prefix):
        hits = glob.glob(f'{prefix}*.csv') + glob.glob(f'data/{prefix}*.csv')
        return hits[0] if hits else None

    raw_files = {
        'deposit_rate': find_csv('예금은행 수신금리'),
        'cpi': find_csv('소비자물가지수'),
        'demand_deposits': find_csv('M1 상품별 구성내역'),
        'household_credit': find_csv('가계신용'),
    }

    if all(raw_files.values()):
        merged = pd.DataFrame({'year': list(range(2005, 2026))})
        for col_name, path in raw_files.items():
            sub = clean_ecos_csv(path, col_name)
            merged = merged.merge(sub, on='year', how='left')
        merged = merged.set_index('year').combine_first(base_df.set_index('year')).reset_index()
        df = merged[['year', 'deposit_rate', 'cpi', 'demand_deposits', 'household_credit']].copy()
        source_used = 'ECOS 원자료 CSV 4종 병합 (2005~2025년)'
    else:
        csv_loaded = None
        for cand in ['analysis_table.csv', 'analysis_table_.csv', 'data/analysis_table.csv']:
            if os.path.exists(cand):
                tmp = pd.read_csv(cand, encoding='utf-8-sig')
                if 'demand_deposit' in tmp.columns and 'demand_deposits' not in tmp.columns:
                    tmp = tmp.rename(columns={'demand_deposit': 'demand_deposits'})
                req_cols = ['year', 'deposit_rate', 'cpi', 'demand_deposits', 'household_credit']
                if all(c in tmp.columns for c in req_cols) and tmp['year'].min() <= 2005 and tmp['year'].max() >= 2025:
                    csv_loaded = tmp[req_cols].copy()
                    source_used = f'{cand} 로드 (2005~2025년)'
                    break
        if csv_loaded is not None:
            df = csv_loaded
        else:
            df = base_df.copy()
            source_used = '내장 ECOS 원자료(2005~2025년) 기준 재현'

    df = df[(df['year'] >= 2005) & (df['year'] <= 2025)].sort_values('year').reset_index(drop=True)
    df['cpi_yoy'] = df['cpi'].pct_change() * 100
    df['real_rate'] = df['deposit_rate'] - df['cpi_yoy']
    df['rate_diff'] = df['deposit_rate'].diff().round(2)
    df['demand_diff'] = df['demand_deposits'].diff().round(1)
    df['demand_yoy'] = df['demand_deposits'].pct_change() * 100
    df['credit_diff'] = df['household_credit'].diff().round(1)
    df['credit_yoy'] = df['household_credit'].pct_change() * 100
    df['real_demand_yoy'] = df['demand_yoy'] - df['cpi_yoy']
    df['real_credit_yoy'] = df['credit_yoy'] - df['cpi_yoy']
    df['next_cpi_yoy'] = df['cpi_yoy'].shift(-1)
    df['real_rate_fwd'] = df['deposit_rate'] - df['next_cpi_yoy']
    return df, source_used


# ------------------------------------------------------------------------------
# 3. 시각화 함수 4종 (본 보고서 그림 1~3 + 별도 증빙 부록 그림 1 완전 일치)
# ------------------------------------------------------------------------------
def make_fig1_timeseries(df, save_path='fig1_timeseries.png'):
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(8.8, 5.55), dpi=300, sharex=True,
        gridspec_kw={'height_ratios': [1.08, 1.0], 'hspace': 0.14}
    )
    fig.patch.set_facecolor(KW_PAPER_BG)

    years = df['year'].values
    neg_years = [2011, 2017, 2021, 2022]
    cut_years = [2015, 2020]

    # 상단 패널: 명목금리 · 물가상승률 · 실질금리
    ax1.set_facecolor(KW_PAPER_BG)
    for ny in neg_years:
        ax1.axvspan(ny - 0.42, ny + 0.42, color=KW_BAND_ROSE, alpha=0.65, zorder=0)
    for cy in cut_years:
        ax1.axvspan(cy - 0.42, cy + 0.42, color=KW_BAND_BLUE, alpha=0.70, zorder=0)

    valid_mask = df['real_rate'].notna()
    bar_colors = [KW_ROSE if v < 0 else '#B8C4D0' for v in df.loc[valid_mask, 'real_rate']]
    ax1.bar(
        df.loc[valid_mask, 'year'], df.loc[valid_mask, 'real_rate'],
        width=0.52, color=bar_colors, alpha=0.72, zorder=2,
        label='실질 예금금리 (%p, 로즈=마이너스)'
    )
    ax1.axhline(0, color='#555555', linewidth=0.9, zorder=2)

    ax1.plot(
        years, df['deposit_rate'], marker='o', markersize=4.5, linewidth=2.1,
        color=KW_NAVY, zorder=4, label='정기예금 명목금리 (%)'
    )
    ax1.plot(
        years, df['cpi_yoy'], marker='s', markersize=4.0, linewidth=1.7, linestyle='--',
        color=KW_BURGUNDY, zorder=3, label='소비자물가 상승률 (%)'
    )

    neg_offsets = {2011: (0, -6), 2017: (0, -6), 2021: (-5, -6), 2022: (5, -6)}
    for ny in neg_years:
        val = df.loc[df['year'] == ny, 'real_rate'].values[0]
        ox, oy = neg_offsets[ny]
        ax1.annotate(
            f'{val:+.2f}%p', xy=(ny, val), xytext=(ox, oy), textcoords='offset points',
            ha='center', va='top', fontsize=8.0, fontweight='bold', color=KW_BURGUNDY, zorder=6
        )

    ax1.annotate(
        '금리 -0.70%p\n(1.72%)', xy=(2015, 1.72), xytext=(2015, 3.65),
        ha='center', va='center', fontsize=8.0, fontweight='bold', color=KW_DEEP_NAVY,
        bbox=dict(boxstyle='round,pad=0.28', facecolor='white', edgecolor=KW_NAVY, lw=0.85, alpha=0.95),
        arrowprops=dict(arrowstyle='-', color=KW_NAVY, lw=0.85), zorder=6
    )
    ax1.annotate(
        '금리 -0.70%p\n(1.04%)', xy=(2020, 1.04), xytext=(2019.65, 3.65),
        ha='center', va='center', fontsize=8.0, fontweight='bold', color=KW_DEEP_NAVY,
        bbox=dict(boxstyle='round,pad=0.28', facecolor='white', edgecolor=KW_NAVY, lw=0.85, alpha=0.95),
        arrowprops=dict(arrowstyle='-', color=KW_NAVY, lw=0.85), zorder=6
    )

    ax1.set_ylabel('금리 · 물가상승률 (% / %p)', fontsize=9.2, fontweight='bold', color=KW_TEXT, labelpad=6)
    ax1.set_ylim(-3.55, 6.45)
    ax1.set_yticks([-2, 0, 2, 4, 6])
    ax1.yaxis.grid(True, linestyle='--', linewidth=0.6, color=KW_GRID, alpha=0.85)
    ax1.set_axisbelow(True)
    ax1.spines['top'].set_visible(False)
    ax1.spines['right'].set_visible(False)
    ax1.spines['left'].set_color('#777777')
    ax1.spines['bottom'].set_color('#777777')
    ax1.tick_params(colors='#444444', labelsize=8.8)
    ax1.legend(
        loc='lower center', bbox_to_anchor=(0.5, 1.03), ncol=3, fontsize=8.3,
        frameon=False, handlelength=2.2, columnspacing=1.6
    )

    # 하단 패널: 요구불예금 말잔(좌축) · 가계신용 말잔(우축)
    ax2.set_facecolor(KW_PAPER_BG)
    ax2_r = ax2.twinx()

    for ny in neg_years:
        ax2.axvspan(ny - 0.42, ny + 0.42, color=KW_BAND_ROSE, alpha=0.65, zorder=0)
    for cy in cut_years:
        ax2.axvspan(cy - 0.42, cy + 0.42, color=KW_BAND_BLUE, alpha=0.70, zorder=0)

    l1 = ax2.plot(
        years, df['demand_deposits'] / 1000.0, marker='o', markersize=4.5, linewidth=2.2,
        color=KW_NAVY, zorder=4, label='요구불예금 말잔 (좌축, 조 원)'
    )
    l2 = ax2_r.plot(
        years, df['household_credit'] / 1000.0, marker='^', markersize=4.7, linewidth=1.9,
        color=KW_ROSE, zorder=3, label='가계신용 말잔 (우축, 조 원)'
    )

    ax2.annotate('+29.8%', xy=(2015, 177.8), xytext=(4, -18), textcoords='offset points',
                 ha='center', fontsize=8.2, fontweight='bold', color=KW_DEEP_NAVY, zorder=6)
    ax2.annotate('+34.0%', xy=(2020, 348.3), xytext=(-26, 12), textcoords='offset points',
                 ha='center', fontsize=8.2, fontweight='bold', color=KW_DEEP_NAVY, zorder=6)
    ax2.annotate('418.7조\n(+20.2%)', xy=(2021, 418.7), xytext=(-8, 12), textcoords='offset points',
                 ha='center', va='bottom', fontsize=8.0, fontweight='bold', color=KW_DEEP_NAVY, zorder=6)
    ax2.annotate('379.6조\n(-9.3%)', xy=(2022, 379.6), xytext=(2, -32), textcoords='offset points',
                 ha='center', va='top', fontsize=8.0, fontweight='bold', color=KW_BURGUNDY, zorder=6)

    ax2.set_ylabel('요구불예금 (조 원)', fontsize=9.2, fontweight='bold', color=KW_NAVY, labelpad=6)
    ax2_r.set_ylabel('가계신용 (조 원)', fontsize=9.2, fontweight='bold', color=KW_BURGUNDY, labelpad=6)
    ax2.set_ylim(35, 545)
    ax2.set_yticks([100, 200, 300, 400, 500])
    ax2_r.set_ylim(420, 2240)
    ax2_r.set_yticks([500, 1000, 1500, 2000])
    ax2_r.set_yticklabels(['500', '1,000', '1,500', '2,000'])

    ax2.set_xlim(2004.3, 2025.7)
    ax2.set_xticks(years)
    ax2.set_xticklabels([str(y) for y in years], rotation=45, ha='right', fontsize=8.4, color='#333333')
    ax2.yaxis.grid(True, linestyle='--', linewidth=0.6, color=KW_GRID, alpha=0.85)
    ax2.set_axisbelow(True)

    ax2.spines['top'].set_visible(False)
    ax2_r.spines['top'].set_visible(False)
    ax2.spines['left'].set_color('#777777')
    ax2.spines['bottom'].set_color('#777777')
    ax2_r.spines['right'].set_color('#777777')
    ax2.tick_params(axis='y', colors=KW_NAVY, labelsize=8.8)
    ax2_r.tick_params(axis='y', colors=KW_BURGUNDY, labelsize=8.8)

    lines = l1 + l2
    ax2.legend(
        lines, [l.get_label() for l in lines], loc='upper left', fontsize=8.1,
        frameon=True, facecolor='white', edgecolor='#D0CEC8', framealpha=0.94
    )

    if save_path:
        plt.savefig(save_path, dpi=300, facecolor=KW_PAPER_BG, bbox_inches='tight', pad_inches=0.12)
    return fig


def make_fig2_comparison(sub20, save_path='fig2_comparison.png'):
    neg_mean = sub20.loc[sub20['real_rate'] < 0, 'demand_yoy'].mean()
    pos_mean = sub20.loc[sub20['real_rate'] >= 0, 'demand_yoy'].mean()
    cut_mean = sub20.loc[sub20['rate_diff'] < 0, 'demand_yoy'].mean()
    hike_mean = sub20.loc[sub20['rate_diff'] >= 0, 'demand_yoy'].mean()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.6, 3.85), dpi=300, sharey=True)
    fig.patch.set_facecolor(KW_PAPER_BG)

    for a in (ax1, ax2):
        a.set_facecolor(KW_PAPER_BG)
        a.spines['top'].set_visible(False)
        a.spines['right'].set_visible(False)
        a.spines['left'].set_color('#888888')
        a.spines['bottom'].set_color('#888888')
        a.yaxis.grid(True, linestyle='--', linewidth=0.6, color=KW_GRID, alpha=0.85)
        a.set_axisbelow(True)
        a.tick_params(colors='#444444', labelsize=9.0)

    bars1 = ax1.bar(
        ['실질금리 마이너스\n(4개년: 11·17·21·22)', '실질금리 플러스\n(16개년)'],
        [neg_mean, pos_mean], width=0.45, color=[KW_ROSE, KW_SLATE_POS], zorder=3
    )
    ax1.set_title('기준 ① 실질금리 수준별 비교\n(통념과 달리 마이너스 구간이 더 낮음)',
                  fontsize=9.8, fontweight='bold', color=KW_DEEP_NAVY, pad=10)
    ax1.set_ylabel('요구불예금 연평균 증가율 (%)', fontsize=9.8, fontweight='bold', color=KW_TEXT, labelpad=6)
    for b, val in zip(bars1, [neg_mean, pos_mean]):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.45,
                 f'+{val:.1f}%\n({val:.2f}%)',
                 ha='center', va='bottom', fontsize=9.0, fontweight='bold', color=KW_TEXT)

    bars2 = ax2.bar(
        ['정기예금 금리 인하기\n(11개년: 전년 대비 하락)', '정기예금 금리 인상·보합기\n(9개년: 상승 또는 유지)'],
        [cut_mean, hike_mean], width=0.45, color=[KW_NAVY, KW_SLATE], zorder=3
    )
    ax2.set_title(f'기준 ② 정기예금 금리 방향별 비교\n(금리 인하기 증가율이 인상·보합기의 {cut_mean / hike_mean:.1f}배)',
                  fontsize=9.8, fontweight='bold', color=KW_DEEP_NAVY, pad=10)
    for idx_b, (b, val) in enumerate(zip(bars2, [cut_mean, hike_mean])):
        col = KW_DEEP_NAVY if idx_b == 0 else KW_TEXT
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.45,
                 f'+{val:.1f}%\n({val:.2f}%)',
                 ha='center', va='bottom', fontsize=9.0, fontweight='bold', color=col)

    ax1.set_ylim(0, 18.2)
    plt.tight_layout(w_pad=2.2)
    if save_path:
        plt.savefig(save_path, dpi=300, facecolor=KW_PAPER_BG, bbox_inches='tight', pad_inches=0.1)
    return fig


def make_fig3_scatter(sub20, save_path='fig3_scatter.png'):
    fig, ax = plt.subplots(figsize=(8.6, 4.5), dpi=300)
    fig.patch.set_facecolor(KW_PAPER_BG)
    ax.set_facecolor(KW_PAPER_BG)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#888888')
    ax.spines['bottom'].set_color('#888888')
    ax.yaxis.grid(True, linestyle='--', linewidth=0.6, color=KW_GRID, alpha=0.85)
    ax.set_axisbelow(True)
    ax.tick_params(colors='#444444', labelsize=9.5)

    neg_mask = sub20['real_rate'] < 0
    pos_mask = ~neg_mask
    r_val = sub20['rate_diff'].corr(sub20['demand_yoy'])
    slope, intercept = np.polyfit(sub20['rate_diff'], sub20['demand_yoy'], 1)
    x_vals = np.linspace(-2.55, 1.85, 100)

    ax.scatter(
        sub20.loc[pos_mask, 'rate_diff'], sub20.loc[pos_mask, 'demand_yoy'],
        s=76, color=KW_NAVY, edgecolors='white', linewidth=0.9, zorder=4,
        label='실질금리 플러스 연도 (16개년)'
    )
    ax.scatter(
        sub20.loc[neg_mask, 'rate_diff'], sub20.loc[neg_mask, 'demand_yoy'],
        s=95, marker='D', color=KW_ROSE, edgecolors='white', linewidth=0.9, zorder=5,
        label='실질금리 마이너스 연도 (4개년: 11·17·21·22)'
    )
    ax.plot(
        x_vals, slope * x_vals + intercept, linestyle='--', linewidth=1.6,
        color='#6E7781', zorder=3, label=f'선형 추세선 (상관계수 r = {r_val:.2f})'
    )
    ax.axhline(0, color='#666666', linestyle=':', linewidth=0.9, zorder=2)
    ax.axvline(0, color='#666666', linestyle=':', linewidth=0.9, zorder=2)

    annotations = [
        (-0.70, 33.96, '2020년 (+34.0%, 금리 -0.70%p)', (-2.02, 34.0), KW_NAVY),
        (-0.70, 29.83, '2015년 (+29.8%, 금리 -0.70%p)', (-2.02, 29.8), KW_NAVY),
        (-2.44, 15.40, '2009년 (+15.4%)\n금리 -2.44%p', (-2.30, 13.0), KW_NAVY),
        (0.01, 20.20, '2021년 (+20.2%)\n금리 1.05% 유지', (0.14, 20.2), KW_BURGUNDY),
        (0.04, 7.01, '2017년 (+7.0%)', (0.15, 8.2), KW_BURGUNDY),
        (0.51, 5.15, '2011년 (+5.2%)', (0.72, 6.6), KW_BURGUNDY),
        (0.95, -4.50, '2023년 (-4.5%, 금리 +0.95%p)', (-0.38, -4.7), KW_NAVY),
        (1.68, -9.32, '2022년 (-9.3%)\n금리 +1.68%p (역머니무브)', (0.55, -10.2), KW_BURGUNDY),
    ]
    for xv, yv, txt, (tx, ty), col in annotations:
        ax.annotate(
            txt, xy=(xv, yv), xytext=(tx, ty),
            fontsize=8.8, fontweight='bold', color=col, ha='left', va='center',
            arrowprops=dict(arrowstyle='-', color='#999999', lw=0.7, shrinkA=2, shrinkB=4)
        )

    ax.set_xlim(-2.85, 2.15)
    ax.set_ylim(-13.5, 40.5)
    ax.set_xlabel('정기예금 명목금리 전년 대비 변화폭 (%p)', fontsize=10, fontweight='bold', color=KW_TEXT, labelpad=8)
    ax.set_ylabel('요구불예금 전년 대비 증가율 (%)', fontsize=10, fontweight='bold', color=KW_TEXT, labelpad=8)
    leg = ax.legend(loc='upper right', frameon=True, facecolor='white', edgecolor=KW_GRID, fontsize=8.8)
    leg.get_frame().set_alpha(0.92)
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=300, facecolor=KW_PAPER_BG, bbox_inches='tight', pad_inches=0.1)
    return fig


def build_sensitivity_table(sub20):
    scenarios = [
        ('기본 분석\n(2006~2025)', sub20, 'demand_yoy', 'credit_yoy'),
        ('보완 ①-A\n(2020 제외)', sub20[sub20['year'] != 2020], 'demand_yoy', 'credit_yoy'),
        ('보완 ①-B\n(2022 제외)', sub20[sub20['year'] != 2022], 'demand_yoy', 'credit_yoy'),
        ('보완 ①-C\n(2010~2025)', sub20[sub20['year'] >= 2010], 'demand_yoy', 'credit_yoy'),
        ('보완 ②-A\n(±0.10%p↑)', sub20[sub20['rate_diff'].abs() >= 0.10], 'demand_yoy', 'credit_yoy'),
        ('보완 ②-B\n(실질증가율)', sub20, 'real_demand_yoy', 'real_credit_yoy'),
    ]
    rows = []
    for label, sub, dc, cc in scenarios:
        cut = sub[sub['rate_diff'] < 0]
        hike = sub[sub['rate_diff'] >= 0]
        rows.append({
            'label': label,
            '구분': label.replace('\n', ' '),
            'N': len(sub),
            '인하_요구불_평균': round(cut[dc].mean(), 2),
            '인하_요구불_중앙값': round(cut[dc].median(), 2),
            '인상보합_요구불_평균': round(hike[dc].mean(), 2),
            '인상보합_요구불_중앙값': round(hike[dc].median(), 2),
            '인하_가계신용_평균': round(cut[cc].mean(), 2),
            '인하_가계신용_중앙값': round(cut[cc].median(), 2),
            '인상보합_가계신용_평균': round(hike[cc].mean(), 2),
            '인상보합_가계신용_중앙값': round(hike[cc].median(), 2),
            '상관계수_r': round(sub['rate_diff'].corr(sub[dc]), 2),
        })
    return pd.DataFrame(rows)


def make_appendix_fig1_sensitivity(sens_df, save_path='appendix_fig1_sensitivity.png'):
    """증빙 부록 그림 1 원보고서 스타일(화이트 배경, 레드/네이비 + 오렌지/슬레이트, 상단 전체 제목) 100% 일치"""
    labels = sens_df['label'].tolist()
    dem_cut = sens_df['인하_요구불_평균'].tolist()
    dem_hike = sens_df['인상보합_요구불_평균'].tolist()
    crd_cut = sens_df['인하_가계신용_평균'].tolist()
    crd_hike = sens_df['인상보합_가계신용_평균'].tolist()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.85), dpi=300)
    fig.patch.set_facecolor('#FFFFFF')
    fig.suptitle(
        '보완 점검(민감도 분석) 결과: 모든 조건에서 금리 인하기의 요구불예금 확장세가 일관되게 유지된다',
        fontsize=11.4, fontweight='bold', color='#111111', y=1.02
    )

    x = np.arange(len(labels))
    w = 0.36

    for ax in (ax1, ax2):
        ax.set_facecolor('#FFFFFF')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_color('#444444')
        ax.spines['bottom'].set_color('#444444')
        ax.yaxis.grid(True, linestyle='--', linewidth=0.6, color='#D9D9D9', alpha=0.9)
        ax.set_axisbelow(True)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.3, color='#222222')
        ax.tick_params(axis='y', labelsize=8.8, colors='#222222')

    # 좌측 패널: 요구불예금 (레드 #C0392B vs 네이비 #183659)
    b1 = ax1.bar(x - w / 2, dem_cut, w, color=APP_RED, label='금리 인하기 (Δ금리 < 0)', zorder=3)
    b2 = ax1.bar(x + w / 2, dem_hike, w, color=APP_NAVY, label='금리 인상·보합기 (Δ금리 ≥ 0)', zorder=3)
    ax1.set_title('요구불예금 연평균 증가율 (%)', fontsize=10.4, fontweight='bold', color='#111111', pad=10)
    ax1.set_ylabel('연평균 증가율 (%)', fontsize=9.2, fontweight='bold', color='#222222')
    ax1.set_ylim(0, 18.8)
    ax1.set_yticks([0.0, 2.5, 5.0, 7.5, 10.0, 12.5, 15.0, 17.5])
    ax1.legend(loc='upper right', fontsize=8.2, frameon=True, facecolor='white', edgecolor='#CCCCCC', framealpha=0.96)

    for bar in b1:
        h = bar.get_height()
        ax1.annotate(
            f'+{h:.2f}%', xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3),
            textcoords='offset points', ha='center', va='bottom', fontsize=7.8, fontweight='bold', color=APP_RED_TXT
        )
    for bar in b2:
        h = bar.get_height()
        ax1.annotate(
            f'+{h:.2f}%', xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 3),
            textcoords='offset points', ha='center', va='bottom', fontsize=7.8, fontweight='bold', color=APP_NAVY
        )

    # 우측 패널: 가계신용 (오렌지 #D67222 vs 슬레이트 #59687D)
    b3 = ax2.bar(x - w / 2, crd_cut, w, color=APP_ORANGE, label='금리 인하기 (Δ금리 < 0)', zorder=3)
    b4 = ax2.bar(x + w / 2, crd_hike, w, color=APP_SLATE, label='금리 인상·보합기 (Δ금리 ≥ 0)', zorder=3)
    ax2.set_title('가계신용 연평균 증가율 (%)', fontsize=10.4, fontweight='bold', color='#111111', pad=10)
    ax2.set_ylabel('연평균 증가율 (%)', fontsize=9.2, fontweight='bold', color='#222222')
    ax2.set_ylim(0, 11.4)
    ax2.set_yticks([0, 2, 4, 6, 8, 10])
    ax2.legend(loc='upper right', fontsize=8.2, frameon=True, facecolor='white', edgecolor='#CCCCCC', framealpha=0.96)

    for idx_b, bar in enumerate(b3):
        h = bar.get_height()
        y_off = 2 if crd_hike[idx_b] > h else 4
        ax2.annotate(
            f'+{h:.2f}%', xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(-2, y_off),
            textcoords='offset points', ha='center', va='bottom', fontsize=7.7, fontweight='bold', color=APP_ORANGE_TXT
        )
    for idx_b, bar in enumerate(b4):
        h = bar.get_height()
        y_off = 9 if (h > crd_cut[idx_b] and abs(h - crd_cut[idx_b]) < 0.6) else 3
        ax2.annotate(
            f'+{h:.2f}%', xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(2, y_off),
            textcoords='offset points', ha='center', va='bottom', fontsize=7.7, fontweight='bold', color=APP_SLATE_TXT
        )

    plt.tight_layout(rect=[0, 0, 1, 0.96], w_pad=2.2)
    if save_path:
        plt.savefig(save_path, dpi=300, facecolor='#FFFFFF', bbox_inches='tight', pad_inches=0.14)
    return fig


def main():
    df, source_used = load_dataset()
    sub20 = df[df['year'] >= 2006].copy().reset_index(drop=True)
    sub19 = df[(df['year'] >= 2006) & (df['year'] <= 2024)].copy().reset_index(drop=True)

    print(f'[환경] 적용 폰트: {FONT_NAME} (보조 폴백: DejaVu Sans) | 누락 기호: {MISSING_GLYPHS if MISSING_GLYPHS else "없음"}')
    print(f'[데이터] 로드 경로: {source_used} (총 {len(df)}개년: {df["year"].min()}~{df["year"].max()}년, 파생분석 {len(sub20)}개년)')

    df.round(2).to_csv('analysis_table.csv', index=False, encoding='utf-8-sig')

    print('\n=== [1] 1,000만 원 예금 실질 구매력 비교 (도입부 · 결론부) ===')
    after_tax_2022 = 1000 * 0.0273 * (1 - 0.154)
    real_val_2022 = (1000 + after_tax_2022) / 1.0509
    print(f'  · 2022년 연평균 금리(2.73%) 세후 이자: 약 {after_tax_2022:.1f}만 원 | 2022년 물가(5.09%) 반영 실질가치: {real_val_2022:.1f}만 원 (원금 대비 {real_val_2022 - 1000:+.1f}만 원)')
    after_tax_spec = 1000 * 0.0570 * (1 - 0.154)
    real_val_spec = (1000 + after_tax_spec) / 1.0359
    print(f'  · 2022년 10월 특판(5.70%) 세후 이자: 약 {after_tax_spec:.1f}만 원 | 2023년 물가(3.59%) 반영 실질가치: {real_val_spec:.1f}만 원 (원금 대비 {real_val_spec - 1000:+.1f}만 원)')

    print('\n=== [2] 기본 분석: 실질금리 수준별 vs 명목금리 방향별 (2006~2025년, N=20) ===')
    neg4 = sub20[sub20['real_rate'] < 0]
    pos16 = sub20[sub20['real_rate'] >= 0]
    cut11 = sub20[sub20['rate_diff'] < 0]
    hike9 = sub20[sub20['rate_diff'] >= 0]
    print(f'  · 실질금리 마이너스({len(neg4)}개년: {list(neg4["year"])}): 요구불 {neg4["demand_yoy"].mean():+.2f}%, 가계신용 {neg4["credit_yoy"].mean():+.2f}%')
    print(f'  · 실질금리 플러스({len(pos16)}개년): 요구불 {pos16["demand_yoy"].mean():+.2f}%, 가계신용 {pos16["credit_yoy"].mean():+.2f}%')
    print(f'  · 명목금리 인하기({len(cut11)}개년): 요구불 {cut11["demand_yoy"].mean():+.2f}% (중앙값 {cut11["demand_yoy"].median():+.2f}%)')
    print(f'  · 명목금리 인상·보합기({len(hike9)}개년): 요구불 {hike9["demand_yoy"].mean():+.2f}% (중앙값 {hike9["demand_yoy"].median():+.2f}%)')
    print(f'  · 상관계수 r (명목금리 변화폭 vs 요구불 증가율): {sub20["rate_diff"].corr(sub20["demand_yoy"]):.2f}')
    print(f'  · 상관계수 r (당해 실질금리 수준 vs 요구불 증가율): {sub20["real_rate"].corr(sub20["demand_yoy"]):.2f}')

    print('\n=== [3] 만기 시차(t+1 익년 물가) 기준 실질금리 검증 (2006~2024년, N=19) ===')
    fwd_neg = sub19[sub19['real_rate_fwd'] < 0]
    fwd_pos = sub19[sub19['real_rate_fwd'] >= 0]
    print(f'  · 익년 물가 실질금리 마이너스({len(fwd_neg)}개년: {list(fwd_neg["year"])}): 요구불 평균 {fwd_neg["demand_yoy"].mean():+.1f}%')
    print(f'  · 익년 물가 실질금리 플러스({len(fwd_pos)}개년): 요구불 평균 {fwd_pos["demand_yoy"].mean():+.1f}%')
    print(f'  · 상관계수 r (익년 물가 실질금리 vs 요구불): {sub19["real_rate_fwd"].corr(sub19["demand_yoy"]):.2f}')
    print(f'  · 상관계수 r (명목금리 변화폭 vs 요구불, 동기간): {sub19["rate_diff"].corr(sub19["demand_yoy"]):.2f}')

    print('\n=== [4] 보완 점검(민감도 분석) 6개 시나리오 (부록 02) ===')
    sens_df = build_sensitivity_table(sub20)
    print(sens_df.drop(columns=['label']).to_string(index=False))

    make_fig1_timeseries(df, 'fig1_timeseries.png')
    plt.close('all')
    make_fig2_comparison(sub20, 'fig2_comparison.png')
    plt.close('all')
    make_fig3_scatter(sub20, 'fig3_scatter.png')
    plt.close('all')
    make_appendix_fig1_sensitivity(sens_df, 'appendix_fig1_sensitivity.png')
    plt.close('all')

    print('\n[완료] 최종 보고서·부록 차트 4종 저장 완료:')
    for f in ['fig1_timeseries.png', 'fig2_comparison.png', 'fig3_scatter.png', 'appendix_fig1_sensitivity.png']:
        print(f'  - {f} ({os.path.getsize(f):,} bytes)')


if __name__ == '__main__':
    main()
