# -*- coding: utf-8 -*-
# ==============================================================================
# 제목: 은행에 돈 맡기면 진짜 손해일까?
# 부제: 실질금리 마이너스 통념을 넘어: 명목 예금금리 방향과 시중 대기 자금의 이동 (2005~2025)
# 저장소: https://github.com/yundh031015/ecos-negative-real-rate-analysis
# 실행 방법:
#   1. Google Colab 또는 로컬 환경에 한국은행 ECOS 원자료 CSV 4개 파일
#      (또는 전처리 완료된 analysis_table.csv)을 업로드합니다.
#   2. 전체 셀(스크립트)을 실행하면 분석 표와 시각화 차트 4종이 자동 생성됩니다.
# ==============================================================================

import os
import glob
import subprocess
import urllib.request

# Colab 환경 한글 폰트 자동 설치 (로컬 실행 시 에러 무시)
try:
    subprocess.run("apt-get update -qq && apt-get install -y -qq fonts-nanum", shell=True, check=False)
    subprocess.run("fc-cache -fv > /dev/null 2>&1", shell=True, check=False)
except Exception:
    pass

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

# 1. 한글 폰트 설정 (시스템 폰트 탐색 -> 없으면 나눔고딕 자동 다운로드)
font_candidates = (
    glob.glob('/usr/share/fonts/**/NanumBarunGothic.ttf', recursive=True) +
    glob.glob('/usr/share/fonts/**/NanumGothic.ttf', recursive=True) +
    glob.glob('/usr/share/fonts/**/NotoSansCJK*.ttc', recursive=True)
)

if not font_candidates:
    local_font = 'NanumGothic-Regular.ttf'
    if not os.path.exists(local_font):
        url = 'https://raw.githubusercontent.com/google/fonts/main/ofl/nanumgothic/NanumGothic-Regular.ttf'
        urllib.request.urlretrieve(url, local_font)
    font_candidates = [local_font]

font_path = font_candidates[0]
fm.fontManager.addfont(font_path)
font_name = fm.FontProperties(fname=font_path).get_name()

plt.rc('font', family=font_name)
plt.rcParams['font.family'] = font_name
plt.rcParams['font.sans-serif'] = [font_name]
plt.rcParams['axes.unicode_minus'] = False
print("적용 완료된 한글 폰트:", font_name)

# 2. 데이터 로드 및 1:1 병합 (ECOS 원자료 4종 우선 로드, 없을 시 analysis_table.csv 사용)
def clean_ecos(df_raw, val_name):
    year_cols = [c for c in df_raw.columns if c[:4].isdigit()]
    sub = df_raw[year_cols].T.reset_index()
    sub.columns = ['year_raw', val_name]
    sub['year'] = sub['year_raw'].str[:4].astype(int)
    sub[val_name] = pd.to_numeric(sub[val_name].astype(str).str.replace(',', ''), errors='coerce')
    return sub[['year', val_name]]

raw_files = {
    'rate': '예금은행 수신금리(신규취급액 기준)_05181621.csv',
    'cpi': '소비자물가지수_05181907.csv',
    'm1': 'M1 상품별 구성내역(말잔, 계절조정계열)_05185913.csv',
    'credit': '가계신용(업권별, 분기)_05182421.csv'
}

if all(os.path.exists(p) for p in raw_files.values()):
    df_rate = pd.read_csv(raw_files['rate'], encoding='utf-8-sig')
    df_cpi = pd.read_csv(raw_files['cpi'], encoding='utf-8-sig')
    df_m1 = pd.read_csv(raw_files['m1'], encoding='utf-8-sig')
    df_credit = pd.read_csv(raw_files['credit'], encoding='utf-8-sig')

    df = (
        clean_ecos(df_rate, 'deposit_rate')
        .merge(clean_ecos(df_cpi, 'cpi'), on='year', validate='one_to_one')
        .merge(clean_ecos(df_m1, 'demand_deposits'), on='year', validate='one_to_one')
        .merge(clean_ecos(df_credit, 'household_credit'), on='year', validate='one_to_one')
    )
elif os.path.exists('analysis_table.csv'):
    df = pd.read_csv('analysis_table.csv', encoding='utf-8-sig')[
        ['year', 'deposit_rate', 'cpi', 'demand_deposits', 'household_credit']
    ]
elif os.path.exists('analysis_table_v2.csv'):
    df = pd.read_csv('analysis_table_v2.csv', encoding='utf-8-sig')[
        ['year', 'deposit_rate', 'cpi', 'demand_deposits', 'household_credit']
    ]
else:
    raise FileNotFoundError("ECOS 원자료 CSV 4종 또는 analysis_table.csv 파일이 필요합니다.")

# 3. 파생변수 산출 (2006~2025년, N=20)
df = df.sort_values('year').reset_index(drop=True)
df['cpi_yoy'] = (df['cpi'].pct_change() * 100).round(2)
df['real_rate'] = (df['deposit_rate'] - df['cpi_yoy']).round(2)
df['rate_diff'] = df['deposit_rate'].diff().round(2)
df['demand_diff'] = df['demand_deposits'].diff().round(1)
df['demand_yoy'] = (df['demand_deposits'].pct_change() * 100).round(2)
df['credit_diff'] = df['household_credit'].diff().round(1)
df['credit_yoy'] = (df['household_credit'].pct_change() * 100).round(2)
df['real_demand_yoy'] = (df['demand_yoy'] - df['cpi_yoy']).round(2)
df['real_credit_yoy'] = (df['credit_yoy'] - df['cpi_yoy']).round(2)

df.to_csv('analysis_table.csv', index=False, encoding='utf-8-sig')
print("\n=== [분석용 데이터셋: analysis_table.csv] ===")
print(df[['year', 'deposit_rate', 'rate_diff', 'cpi_yoy', 'real_rate',
          'demand_deposits', 'demand_yoy', 'household_credit', 'credit_yoy']].to_string(index=False))

# 4. 핵심 비교 1: 실질금리 마이너스 4개년 vs 플러스 16개년
df_valid = df.dropna(subset=['real_rate']).copy()
df_valid['real_regime'] = np.where(df_valid['real_rate'] < 0, '실질금리 마이너스(<0)', '실질금리 플러스(>=0)')
df_valid['rate_dir'] = np.where(df_valid['rate_diff'] < 0, '금리 인하기(<0)', '금리 인상·보합기(>=0)')

print("\n=== [표 1] 정기예금 실질금리 마이너스(-) 4개년 상세 ===")
print(df_valid[df_valid['real_rate'] < 0][
    ['year', 'deposit_rate', 'rate_diff', 'cpi_yoy', 'real_rate', 'demand_yoy', 'credit_yoy']
].to_string(index=False))

print("\n=== [표 2-A] 실질금리 기준 구간별 비교 (2006~2025년) ===")
print(df_valid.groupby('real_regime')[['demand_yoy', 'credit_yoy']].agg(['count', 'mean', 'median']).round(2))

print("\n=== [표 2-B] 명목금리 방향 기준 구간별 비교 (2006~2025년) ===")
print(df_valid.groupby('rate_dir')[['demand_yoy', 'credit_yoy']].agg(['count', 'mean', 'median']).round(2))
print(f"명목금리 변화폭(rate_diff)과 요구불예금 증가율(demand_yoy) 상관계수 r = {df_valid['rate_diff'].corr(df_valid['demand_yoy']):.2f}")
print(f"명목금리 변화폭(rate_diff)과 가계신용 증가율(credit_yoy) 상관계수 r = {df_valid['rate_diff'].corr(df_valid['credit_yoy']):.2f}")

# 5. 보완 점검(민감도 분석) 6개 시나리오 (부록 2)
scenarios = [
    ('기본 분석\n(2006~2025)', df_valid, 'demand_yoy', 'credit_yoy'),
    ('보완 ①-A\n(2020년 제외)', df_valid[df_valid['year'] != 2020], 'demand_yoy', 'credit_yoy'),
    ('보완 ①-B\n(2022년 제외)', df_valid[df_valid['year'] != 2022], 'demand_yoy', 'credit_yoy'),
    ('보완 ①-C\n(2010~2025)', df_valid[df_valid['year'] >= 2010], 'demand_yoy', 'credit_yoy'),
    ('보완 ②-A\n(변동폭 ±0.10%p↑)', df_valid[df_valid['rate_diff'].abs() >= 0.10], 'demand_yoy', 'credit_yoy'),
    ('보완 ②-B\n(실질 증가율)', df_valid, 'real_demand_yoy', 'real_credit_yoy'),
]

print("\n=== [부록 2] 보완 점검(민감도 분석) 결과 상세 ===")
for label, sub, d_col, c_col in scenarios:
    cut = sub[sub['rate_diff'] < 0]
    hike = sub[sub['rate_diff'] >= 0]
    r_d = sub['rate_diff'].corr(sub[d_col])
    print(f"[{label.replace(chr(10), ' ')}] N={len(sub)} (인하 {len(cut)}년 vs 인상·보합 {len(hike)}년)")
    print(f"  - 요구불예금 증가율: 인하기 {cut[d_col].mean():+.2f}% (중앙값 {cut[d_col].median():+.2f}%) | 인상·보합기 {hike[d_col].mean():+.2f}% (중앙값 {hike[d_col].median():+.2f}%) | r={r_d:.2f}")
    print(f"  - 가계신용 증가율  : 인하기 {cut[c_col].mean():+.2f}% (중앙값 {cut[c_col].median():+.2f}%) | 인상·보합기 {hike[c_col].mean():+.2f}% (중앙값 {hike[c_col].median():+.2f}%)")

# 6. 시각화 차트 4종 생성
# [그림 1] 2005~2025년 시계열 복합 차트
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.6, 6.8), dpi=180, sharex=True)
years = df['year']
neg_years = [2011, 2017, 2021, 2022]
cut_big_years = [2015, 2020]

ax1.plot(years, df['deposit_rate'], marker='o', markersize=4.5, linewidth=2.0, color='#1B365D', label='정기예금 명목금리 (%)')
ax1.plot(years, df['cpi_yoy'], marker='s', markersize=4.0, linewidth=1.6, linestyle='--', color='#D97724', label='소비자물가 상승률 (%)')
ax1.bar(years, df['real_rate'], width=0.52, color=np.where(df['real_rate'] < 0, '#D9534F', '#8FB8DE'), alpha=0.45, label='실질 예금금리 (%p)')
ax1.axhline(0, color='#333333', linewidth=0.9)

for ny in neg_years:
    ax1.axvspan(ny - 0.4, ny + 0.4, color='#FADBD8', alpha=0.38, zorder=0)
    val = df.loc[df['year'] == ny, 'real_rate'].values[0]
    ax1.annotate(f'{val:+.2f}%p', xy=(ny, val), xytext=(0, -13), textcoords='offset points',
                 ha='center', fontsize=8.2, fontweight='bold', color='#B03A2E')
for cy in cut_big_years:
    ax1.axvspan(cy - 0.4, cy + 0.4, color='#D6EAF8', alpha=0.45, zorder=0)

ax1.set_ylabel('금리 · 상승률 (% / %p)', fontsize=10, fontweight='bold')
ax1.set_title('정기예금 실질금리 마이너스 4개년보다 금리 인하폭이 컸던 2015·2020년에 대기 자금이 급증했다', fontsize=11, fontweight='bold', pad=10)
ax1.set_ylim(-3.5, 6.8)
ax1.grid(axis='y', linestyle=':', alpha=0.5)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)
ax1.legend(loc='upper right', fontsize=8.3, ncol=2, frameon=True, facecolor='white', edgecolor='#DDDDDD')

ax2_r = ax2.twinx()
l1 = ax2.plot(years, df['demand_deposits'] / 1000, marker='o', markersize=4.5, linewidth=2.2, color='#1F77B4', label='요구불예금 말잔 (좌축, 조원)')
l2 = ax2_r.plot(years, df['household_credit'] / 1000, marker='^', markersize=4.8, linewidth=2.0, color='#C0392B', label='가계신용 말잔 (우축, 조원)')
for ny in neg_years:
    ax2.axvspan(ny - 0.4, ny + 0.4, color='#FADBD8', alpha=0.38, zorder=0)
for cy in cut_big_years:
    ax2.axvspan(cy - 0.4, cy + 0.4, color='#D6EAF8', alpha=0.45, zorder=0)

ax2.set_ylabel('요구불예금 (조원)', fontsize=10, fontweight='bold', color='#1F77B4')
ax2_r.set_ylabel('가계신용 (조원)', fontsize=10, fontweight='bold', color='#C0392B')
ax2.set_xticks(years)
ax2.set_xticklabels([str(y) for y in years], rotation=45, fontsize=8.8)
ax2.set_ylim(0, 480)
ax2_r.set_ylim(400, 2200)
ax2.grid(axis='y', linestyle=':', alpha=0.5)
ax2.spines['top'].set_visible(False)
ax2_r.spines['top'].set_visible(False)
lines = l1 + l2
ax2.legend(lines, [l.get_label() for l in lines], loc='upper left', fontsize=8.5, frameon=True, facecolor='white', edgecolor='#DDDDDD')
plt.tight_layout()
plt.savefig('fig1_timeseries_overview.png', dpi=180)
plt.close()

# [그림 2] 분류 기준별 평균 증가율 비교 (실질금리 수준 vs 명목금리 방향)
fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(9.6, 4.4), dpi=180)

# 좌측: 요구불예금 증가율
cats_l = ['실질금리\n마이너스\n(4개년)', '실질금리\n플러스\n(16개년)', '명목금리\n인하기\n(11개년)', '명목금리\n인상·보합기\n(9개년)']
vals_l = [
    df_valid.loc[df_valid['real_rate'] < 0, 'demand_yoy'].mean(),
    df_valid.loc[df_valid['real_rate'] >= 0, 'demand_yoy'].mean(),
    df_valid.loc[df_valid['rate_diff'] < 0, 'demand_yoy'].mean(),
    df_valid.loc[df_valid['rate_diff'] >= 0, 'demand_yoy'].mean(),
]
colors_l = ['#E06655', '#8FB8DE', '#1B365D', '#95A5A6']
bars_l = ax_l.bar(cats_l, vals_l, width=0.52, color=colors_l)
ax_l.axvline(1.5, color='#CCCCCC', linestyle='--', linewidth=1.1)
ax_l.set_title('요구불예금 연평균 증가율 (%)', fontsize=10.5, fontweight='bold')
ax_l.set_ylabel('증가율 (%)', fontsize=9.5, fontweight='bold')
ax_l.set_ylim(0, 17.5)
ax_l.grid(axis='y', linestyle=':', alpha=0.5)
ax_l.spines['top'].set_visible(False)
ax_l.spines['right'].set_visible(False)
for b in bars_l:
    h = b.get_height()
    ax_l.annotate(f'+{h:.2f}%', xy=(b.get_x()+b.get_width()/2, h), xytext=(0, 3), textcoords='offset points',
                  ha='center', fontsize=9, fontweight='bold', color='#1F2937')

# 우측: 가계신용 증가율
vals_r = [
    df_valid.loc[df_valid['real_rate'] < 0, 'credit_yoy'].mean(),
    df_valid.loc[df_valid['real_rate'] >= 0, 'credit_yoy'].mean(),
    df_valid.loc[df_valid['rate_diff'] < 0, 'credit_yoy'].mean(),
    df_valid.loc[df_valid['rate_diff'] >= 0, 'credit_yoy'].mean(),
]
bars_r = ax_r.bar(cats_l, vals_r, width=0.52, color=colors_l)
ax_r.axvline(1.5, color='#CCCCCC', linestyle='--', linewidth=1.1)
ax_r.set_title('가계신용 연평균 증가율 (%)', fontsize=10.5, fontweight='bold')
ax_r.set_ylabel('증가율 (%)', fontsize=9.5, fontweight='bold')
ax_r.set_ylim(0, 10.5)
ax_r.grid(axis='y', linestyle=':', alpha=0.5)
ax_r.spines['top'].set_visible(False)
ax_r.spines['right'].set_visible(False)
for b in bars_r:
    h = b.get_height()
    ax_r.annotate(f'+{h:.2f}%', xy=(b.get_x()+b.get_width()/2, h), xytext=(0, 3), textcoords='offset points',
                  ha='center', fontsize=9, fontweight='bold', color='#1F2937')

fig.suptitle('실질금리 수준보다 정기예금 명목금리의 상승·하락 방향을 기준으로 나눌 때 대기 자금 증가율이 3배 이상 갈린다', fontsize=10.5, fontweight='bold', y=1.02)
plt.tight_layout()
plt.savefig('fig2_regime_comparison.png', dpi=180, bbox_inches='tight')
plt.close()

# [그림 3] 금리 변화폭과 요구불예금 증가율 산점도
fig, ax = plt.subplots(figsize=(8.6, 4.8), dpi=180)
is_neg = df_valid['real_rate'] < 0
ax.scatter(df_valid.loc[~is_neg, 'rate_diff'], df_valid.loc[~is_neg, 'demand_yoy'],
           s=65, color='#1B365D', alpha=0.85, label='실질금리 플러스 연도 (16개년)', zorder=3)
ax.scatter(df_valid.loc[is_neg, 'rate_diff'], df_valid.loc[is_neg, 'demand_yoy'],
           s=95, marker='D', color='#D9534F', edgecolor='white', linewidth=0.8, label='실질금리 마이너스 연도 (2011·2017·2021·2022)', zorder=4)

# 회귀 추세선
coef = np.polyfit(df_valid['rate_diff'], df_valid['demand_yoy'], 1)
x_line = np.linspace(df_valid['rate_diff'].min() - 0.1, df_valid['rate_diff'].max() + 0.1, 100)
ax.plot(x_line, np.polyval(coef, x_line), color='#C0392B', linestyle='--', linewidth=1.6, label='선형 추세선 (r = -0.61)', zorder=2)
ax.axvline(0, color='#666666', linewidth=0.9, linestyle=':')
ax.axhline(0, color='#666666', linewidth=0.9, linestyle=':')

highlight_years = {
    2020: (-0.70, 33.96, (8, -4)),
    2015: (-0.70, 29.83, (8, -4)),
    2021: (0.01, 20.20, (8, 2)),
    2011: (0.51, 5.15, (8, 3)),
    2017: (0.04, 7.01, (8, -8)),
    2022: (1.68, -9.32, (-48, 8)),
    2023: (0.95, -4.52, (8, -4)),
}
for yr, (xv, yv, off) in highlight_years.items():
    ax.annotate(f'{yr}년', xy=(xv, yv), xytext=off, textcoords='offset points',
                fontsize=8.5, fontweight='bold', color='#1F2937')

ax.set_title('정기예금 금리 인하폭이 클수록 요구불예금이 급증하고, 금리 인상폭이 클수록 대기 자금이 빠진다', fontsize=10.5, fontweight='bold', pad=10)
ax.set_xlabel('정기예금 명목금리 전년 대비 변화폭 (%p)', fontsize=9.8, fontweight='bold')
ax.set_ylabel('요구불예금 전년 대비 증가율 (%)', fontsize=9.8, fontweight='bold')
ax.grid(True, linestyle=':', alpha=0.5)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.legend(loc='upper right', fontsize=8.5, frameon=True, facecolor='white', edgecolor='#CCCCCC')
plt.tight_layout()
plt.savefig('fig3_rate_diff_scatter.png', dpi=180)
plt.close()

# [그림 4] 부록 2 보완 점검(민감도 분석) 비교 차트 (요구불예금 & 가계신용 증가율)
fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(11.2, 4.7), dpi=200)
sc_labels = [
    '기본 분석\n(2006~2025)',
    '보완 ①-A\n(2020 제외)',
    '보완 ①-B\n(2022 제외)',
    '보완 ①-C\n(2010~2025)',
    '보완 ②-A\n(±0.10%p↑)',
    '보완 ②-B\n(실질증가율)'
]
cut_dem = [s[1].loc[s[1]['rate_diff'] < 0, s[2]].mean() for s in scenarios]
hike_dem = [s[1].loc[s[1]['rate_diff'] >= 0, s[2]].mean() for s in scenarios]
cut_crd = [s[1].loc[s[1]['rate_diff'] < 0, s[3]].mean() for s in scenarios]
hike_crd = [s[1].loc[s[1]['rate_diff'] >= 0, s[3]].mean() for s in scenarios]

x = np.arange(len(sc_labels))
w = 0.36

b1 = ax_l.bar(x - w/2, cut_dem, w, label='금리 인하기 (Δ금리 < 0)', color='#C0392B', zorder=3)
b2 = ax_l.bar(x + w/2, hike_dem, w, label='금리 인상·보합기 (Δ금리 ≥ 0)', color='#1B365D', zorder=3)
ax_l.set_title('요구불예금 연평균 증가율 (%)', fontsize=10.5, fontweight='bold', pad=8)
ax_l.set_ylabel('연평균 증가율 (%)', fontsize=9.2, fontweight='bold')
ax_l.set_xticks(x)
ax_l.set_xticklabels(sc_labels, fontsize=8.0)
ax_l.set_ylim(0, 18.2)
ax_l.grid(axis='y', linestyle='--', alpha=0.45, zorder=0)
ax_l.spines['top'].set_visible(False)
ax_l.spines['right'].set_visible(False)
ax_l.legend(fontsize=8.2, loc='upper right', frameon=True, facecolor='white', edgecolor='#D0D7DE')

for bar in b1:
    h = bar.get_height()
    ax_l.annotate(f'+{h:.2f}%', xy=(bar.get_x()+bar.get_width()/2, h), xytext=(0, 2.5),
                  textcoords='offset points', ha='center', fontsize=7.6, fontweight='bold', color='#922B21')
for bar in b2:
    h = bar.get_height()
    ax_l.annotate(f'+{h:.2f}%', xy=(bar.get_x()+bar.get_width()/2, h), xytext=(0, 2.5),
                  textcoords='offset points', ha='center', fontsize=7.6, fontweight='bold', color='#1B365D')

b3 = ax_r.bar(x - w/2, cut_crd, w, label='금리 인하기 (Δ금리 < 0)', color='#D97724', zorder=3)
b4 = ax_r.bar(x + w/2, hike_crd, w, label='금리 인상·보합기 (Δ금리 ≥ 0)', color='#5D6D7E', zorder=3)
ax_r.set_title('가계신용 연평균 증가율 (%)', fontsize=10.5, fontweight='bold', pad=8)
ax_r.set_ylabel('연평균 증가율 (%)', fontsize=9.2, fontweight='bold')
ax_r.set_xticks(x)
ax_r.set_xticklabels(sc_labels, fontsize=8.0)
ax_r.set_ylim(0, 11.5)
ax_r.grid(axis='y', linestyle='--', alpha=0.45, zorder=0)
ax_r.spines['top'].set_visible(False)
ax_r.spines['right'].set_visible(False)
ax_r.legend(fontsize=8.2, loc='upper right', frameon=True, facecolor='white', edgecolor='#D0D7DE')

for bar in b3:
    h = bar.get_height()
    ax_r.annotate(f'+{h:.2f}%', xy=(bar.get_x()+bar.get_width()/2, h), xytext=(0, 2.5),
                  textcoords='offset points', ha='center', fontsize=7.6, fontweight='bold', color='#A04000')
for bar in b4:
    h = bar.get_height()
    ax_r.annotate(f'+{h:.2f}%', xy=(bar.get_x()+bar.get_width()/2, h), xytext=(0, 2.5),
                  textcoords='offset points', ha='center', fontsize=7.6, fontweight='bold', color='#34495E')

fig.suptitle('보완 점검(민감도 분석) 결과: 모든 조건에서 금리 인하기의 요구불예금 확장세가 일관되게 유지된다',
             fontsize=10.8, fontweight='bold', y=1.02)
plt.tight_layout()
plt.savefig('fig4_sensitivity_check.png', dpi=200, bbox_inches='tight')
plt.close()

print("\n차트 4종 저장 완료: fig1_timeseries_overview.png, fig2_regime_comparison.png, fig3_rate_diff_scatter.png, fig4_sensitivity_check.png")
