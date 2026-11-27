# -*- coding: utf-8 -*-
# ==============================================================================
# 제목: 은행에 돈 맡기면 진짜 손해일까?
# 부제: 실질금리 마이너스 시대, 400조 대기 자금의 이동 경로 (2005~2025)
# 실행 방법:
#   1. 왼쪽 파일 탭에 한국은행 ECOS 원자료 CSV 4개 파일을 업로드합니다.
#   2. 상단 메뉴 [런타임] -> [세션 다시 시작 및 모두 실행]을 클릭합니다.
# ==============================================================================

# Colab 환경 한글 폰트 설치 (로컬 실행 시 에러 무시)
import os
import glob
import subprocess
import urllib.request

try:
    subprocess.run("apt-get update -qq && apt-get install -y -qq fonts-nanum", shell=True, check=False)
    subprocess.run("fc-cache -fv > /dev/null 2>&1", shell=True, check=False)
except Exception:
    pass

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

# 1. 한글 폰트 설정 (시스템 폰트 탐색 -> 없으면 나눔고딕 직접 다운로드)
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

# 2. ECOS 원자료 4개 파일 로드
df_rate = pd.read_csv('예금은행 수신금리(신규취급액 기준)_05181621.csv', encoding='utf-8-sig')
df_cpi = pd.read_csv('소비자물가지수_05181907.csv', encoding='utf-8-sig')
df_m1 = pd.read_csv('M1 상품별 구성내역(말잔, 계절조정계열)_05185913.csv', encoding='utf-8-sig')
df_credit = pd.read_csv('가계신용(업권별, 분기)_05182421.csv', encoding='utf-8-sig')

# 3. 전처리 및 1:1 병합 (analysis_table.csv 생성)
def clean_ecos(df_raw, val_name):
    year_cols = [c for c in df_raw.columns if c[:4].isdigit()]
    sub = df_raw[year_cols].T.reset_index()
    sub.columns = ['year_raw', val_name]
    sub['year'] = sub['year_raw'].str[:4].astype(int)
    sub[val_name] = pd.to_numeric(sub[val_name].astype(str).str.replace(',', ''), errors='coerce')
    return sub[['year', val_name]]

df = (
    clean_ecos(df_rate, 'deposit_rate')
    .merge(clean_ecos(df_cpi, 'cpi'), on='year', validate='one_to_one')
    .merge(clean_ecos(df_m1, 'demand_deposits'), on='year', validate='one_to_one')
    .merge(clean_ecos(df_credit, 'household_credit'), on='year', validate='one_to_one')
)

df['cpi_yoy'] = (df['cpi'].pct_change() * 100).round(2)
df['real_rate'] = (df['deposit_rate'] - df['cpi_yoy']).round(2)
df['demand_diff'] = df['demand_deposits'].diff().round(1)
df['demand_yoy'] = (df['demand_deposits'].pct_change() * 100).round(2)
df['credit_diff'] = df['household_credit'].diff().round(1)
df['credit_yoy'] = (df['household_credit'].pct_change() * 100).round(2)

df.to_csv('analysis_table.csv', index=False, encoding='utf-8-sig')
print("\n=== [분석용 데이터셋: analysis_table.csv] ===")
print(df.to_string(index=False))

# 4. 핵심 분석: 실질금리 마이너스(-) 연도 및 구간별 비교
neg_df = df[df['real_rate'] < 0].copy()
print("\n=== [표 1] 정기예금 실질금리 마이너스(-) 4개년 상세 ===")
print(neg_df[['year', 'deposit_rate', 'cpi_yoy', 'real_rate',
              'demand_deposits', 'demand_diff', 'demand_yoy',
              'household_credit', 'credit_diff', 'credit_yoy']].to_string(index=False))

df_valid = df.dropna(subset=['real_rate']).copy()
df_valid['rate_regime'] = np.where(df_valid['real_rate'] < 0, '실질금리 마이너스(<0)', '실질금리 플러스(>=0)')

print("\n=== [표 2] 실질금리 구간별 평균 및 중앙값 비교 (2006~2025년) ===")
summary = df_valid.groupby('rate_regime')[['real_rate', 'demand_diff', 'demand_yoy', 'credit_diff', 'credit_yoy']].agg(['count', 'mean', 'median']).round(2)
print(summary)

# 5. 보완 점검 2건 (민감도 분석)
no_2022 = df_valid[df_valid['year'] != 2022]
sub_2010 = df_valid[df_valid['year'] >= 2010]

df_valid['after_tax_real_rate'] = (df_valid['deposit_rate'] * (1 - 0.154) - df_valid['cpi_yoy']).round(2)
df_valid['after_tax_regime'] = np.where(df_valid['after_tax_real_rate'] < 0, '세후 마이너스(<0)', '세후 플러스(>=0)')

df_valid['real_demand_yoy'] = (df_valid['demand_yoy'] - df_valid['cpi_yoy']).round(2)
df_valid['real_credit_yoy'] = (df_valid['credit_yoy'] - df_valid['cpi_yoy']).round(2)

print("\n=== [보완 점검 ①-A] 2022년 제외 시 평균 증가율(%) ===")
print(no_2022.groupby('rate_regime')[['real_rate', 'demand_yoy', 'credit_yoy']].agg(['count', 'mean', 'median']).round(2))

print("\n=== [보완 점검 ①-B] 2010~2025년 기간 축소 시 평균 증가율(%) ===")
print(sub_2010.groupby('rate_regime')[['real_rate', 'demand_yoy', 'credit_yoy']].agg(['count', 'mean', 'median']).round(2))

print("\n=== [보완 점검 ②-A] 세후 실질금리(15.4% 과세) 기준 마이너스 연도 ===")
print("연도:", df_valid[df_valid['after_tax_real_rate'] < 0]['year'].tolist())
print(df_valid.groupby('after_tax_regime')[['after_tax_real_rate', 'demand_yoy', 'credit_yoy']].agg(['count', 'mean', 'median']).round(2))

print("\n=== [보완 점검 ②-B] 실질 자금 증가율(인플레이션 차감) 평균 ===")
print(df_valid.groupby('rate_regime')[['real_demand_yoy', 'real_credit_yoy']].agg(['count', 'mean', 'median']).round(2))

# 6. 시각화 차트 3종 생성 및 저장
# [그림 1] 2005~2025년 시계열 복합 차트
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.5, 6.8), dpi=160, sharex=True)
years = df['year']
neg_years = [2011, 2017, 2021, 2022]

ax1.plot(years, df['deposit_rate'], marker='o', markersize=4.5, linewidth=1.8, color='#2B5C8F', label='정기예금 명목금리 (%)')
ax1.plot(years, df['cpi_yoy'], marker='s', markersize=4.2, linewidth=1.6, linestyle='--', color='#D97724', label='소비자물가 상승률 (%)')
ax1.bar(years, df['real_rate'], width=0.55, color=np.where(df['real_rate'] < 0, '#D9534F', '#8FB8DE'), alpha=0.45, label='실질 예금금리 (%p, 붉은색=마이너스)')
ax1.axhline(0, color='#333333', linewidth=0.9)

for ny in neg_years:
    ax1.axvspan(ny - 0.4, ny + 0.4, color='#FADBD8', alpha=0.35, zorder=0)
    val = df.loc[df['year'] == ny, 'real_rate'].values[0]
    ax1.annotate(f'{val:+.2f}%p', xy=(ny, val), xytext=(0, -13), textcoords='offset points',
                 ha='center', fontsize=8.5, fontweight='bold', color='#B03A2E')

ax1.set_ylabel('금리 · 상승률 (% / %p)', fontsize=10, fontweight='bold')
ax1.set_title('실질금리 마이너스 4개년(2011·2017·2021·2022) 중 2021년까진 자금이 팽창했고 2022년엔 위축됐다\n(상단: 명목금리·물가상승률·실질금리 추이 / 하단: 요구불예금 및 가계신용 잔액 추이, 2005~2025년)', fontsize=11, fontweight='bold', pad=12)
ax1.set_ylim(-3.5, 6.8)
ax1.grid(axis='y', linestyle=':', alpha=0.5)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)
ax1.legend(loc='upper right', fontsize=8.5, ncol=2, frameon=True, facecolor='white', edgecolor='#DDDDDD')

ax2_r = ax2.twinx()
l1 = ax2.plot(years, df['demand_deposits'] / 1000, marker='o', markersize=4.5, linewidth=2.2, color='#1F77B4', label='요구불예금 말잔 (좌축, 조원)')
l2 = ax2_r.plot(years, df['household_credit'] / 1000, marker='^', markersize=5, linewidth=2.2, color='#C0392B', label='가계신용 말잔 (우축, 조원)')

for ny in neg_years:
    ax2.axvspan(ny - 0.4, ny + 0.4, color='#FADBD8', alpha=0.35, zorder=0)

ax2.set_ylabel('요구불예금 (조원)', fontsize=10, fontweight='bold', color='#1F77B4')
ax2_r.set_ylabel('가계신용 (조원)', fontsize=10, fontweight='bold', color='#C0392B')
ax2.set_xticks(years)
ax2.set_xticklabels([str(y) for y in years], rotation=45, fontsize=9)
ax2.set_ylim(0, 480)
ax2_r.set_ylim(400, 2200)
ax2.grid(axis='y', linestyle=':', alpha=0.5)
ax2.spines['top'].set_visible(False)
ax2_r.spines['top'].set_visible(False)

lines = l1 + l2
ax2.legend(lines, [l.get_label() for l in lines], loc='upper left', fontsize=8.8, frameon=True, facecolor='white', edgecolor='#DDDDDD')
plt.tight_layout()
plt.savefig('fig1_timeseries_overview.png', dpi=160)
plt.show()

# [그림 2] 실질금리 마이너스 4개년 자금 증가율 비교
fig, ax = plt.subplots(figsize=(8.8, 5.0), dpi=160)
years_labels = [
    '2011년\n(실질 -0.34%p)\n전세난·물가충격',
    '2017년\n(실질 -0.43%p)\n저금리·부동산상승',
    '2021년\n(실질 -1.45%p)\n초저금리·유동성장세',
    '2022년\n(실질 -2.36%p)\n고물가·긴축충격'
]
x = np.arange(len(years_labels))
width = 0.34
b1 = ax.bar(x - width/2, neg_df['demand_yoy'], width, label='요구불예금 증가율 (%)', color='#2E75B6', zorder=3)
b2 = ax.bar(x + width/2, neg_df['credit_yoy'], width, label='가계신용 증가율 (%)', color='#E06655', zorder=3)

pos_dem_avg = df_valid.loc[df_valid['real_rate'] >= 0, 'demand_yoy'].mean()
pos_crd_avg = df_valid.loc[df_valid['real_rate'] >= 0, 'credit_yoy'].mean()

ax.axhline(pos_dem_avg, color='#2E75B6', linestyle='--', linewidth=1.2, alpha=0.85, label=f'실질금리 플러스(16년) 평균: 요구불예금 (+{pos_dem_avg:.2f}%)', zorder=2)
ax.axhline(pos_crd_avg, color='#E06655', linestyle=':', linewidth=1.5, alpha=0.9, label=f'실질금리 플러스(16년) 평균: 가계신용 (+{pos_crd_avg:.2f}%)', zorder=2)
ax.axhline(0, color='#333333', linewidth=0.9, zorder=2)

ax.set_ylabel('전년 대비 잔액 증가율 (%)', fontsize=10.5, fontweight='bold')
ax.set_title('2021년 실질금리 -1.45%p에서 요구불예금은 +20.20% 급증했으나 2022년엔 -9.32% 급감했다\n(정기예금 실질금리 마이너스 4개년의 전년 대비 요구불예금 및 가계신용 증가율)', fontsize=11, fontweight='bold', pad=12)
ax.set_xticks(x)
ax.set_xticklabels(years_labels, fontsize=9.5)
ax.set_ylim(-14, 31)
ax.grid(axis='y', linestyle='--', alpha=0.4, zorder=0)
ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.legend(frameon=True, facecolor='white', edgecolor='#CCCCCC', fontsize=8.8, loc='upper left', ncol=2)

for rect in b1:
    h = rect.get_height()
    ax.annotate(f'{h:+.2f}%', xy=(rect.get_x() + rect.get_width()/2, h),
                xytext=(0, 3 if h >= 0 else -4), textcoords='offset points', ha='center',
                va='bottom' if h >= 0 else 'top', fontsize=9.5, fontweight='bold', color='#1F4E78')
for rect in b2:
    h = rect.get_height()
    ax.annotate(f'{h:+.2f}%', xy=(rect.get_x() + rect.get_width()/2, h),
                xytext=(0, 3 if h >= 0 else -4), textcoords='offset points', ha='center',
                va='bottom' if h >= 0 else 'top', fontsize=9.5, fontweight='bold', color='#9E3628')

plt.tight_layout()
plt.savefig('fig2_negative_years_detail.png', dpi=160)
plt.show()

# [그림 3] 보완 점검 2가지 비교 차트
fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(9.5, 4.3), dpi=160)
scenarios = ['기본 분석\n(2006~2025)', '보완 ①-A\n(2022년 제외)', '보완 ①-B\n(2010~2025)', '보완 ②\n(실질증가율)']

neg_dem = [
    df_valid.loc[df_valid['real_rate'] < 0, 'demand_yoy'].mean(),
    no_2022.loc[no_2022['real_rate'] < 0, 'demand_yoy'].mean(),
    sub_2010.loc[sub_2010['real_rate'] < 0, 'demand_yoy'].mean(),
    df_valid.loc[df_valid['real_rate'] < 0, 'real_demand_yoy'].mean()
]
pos_dem = [
    df_valid.loc[df_valid['real_rate'] >= 0, 'demand_yoy'].mean(),
    no_2022.loc[no_2022['real_rate'] >= 0, 'demand_yoy'].mean(),
    sub_2010.loc[sub_2010['real_rate'] >= 0, 'demand_yoy'].mean(),
    df_valid.loc[df_valid['real_rate'] >= 0, 'real_demand_yoy'].mean()
]
neg_crd = [
    df_valid.loc[df_valid['real_rate'] < 0, 'credit_yoy'].mean(),
    no_2022.loc[no_2022['real_rate'] < 0, 'credit_yoy'].mean(),
    sub_2010.loc[sub_2010['real_rate'] < 0, 'credit_yoy'].mean(),
    df_valid.loc[df_valid['real_rate'] < 0, 'real_credit_yoy'].mean()
]
pos_crd = [
    df_valid.loc[df_valid['real_rate'] >= 0, 'credit_yoy'].mean(),
    no_2022.loc[no_2022['real_rate'] >= 0, 'credit_yoy'].mean(),
    sub_2010.loc[sub_2010['real_rate'] >= 0, 'credit_yoy'].mean(),
    df_valid.loc[df_valid['real_rate'] >= 0, 'real_credit_yoy'].mean()
]

x, w = np.arange(len(scenarios)), 0.35

r1 = ax_l.bar(x - w/2, neg_dem, w, label='실질금리 마이너스(<0)', color='#D9534F')
r2 = ax_l.bar(x + w/2, pos_dem, w, label='실질금리 플러스(>=0)', color='#4A7BB7')
ax_l.set_title('요구불예금 연평균 증가율 (%)', fontsize=10.5, fontweight='bold')
ax_l.set_ylabel('증가율 (%)', fontsize=9.5, fontweight='bold')
ax_l.set_xticks(x)
ax_l.set_xticklabels(scenarios, fontsize=8.8)
ax_l.set_ylim(0, 14.5)
ax_l.grid(axis='y', linestyle='--', alpha=0.4)
ax_l.spines['top'].set_visible(False)
ax_l.spines['right'].set_visible(False)
ax_l.legend(fontsize=8.5, loc='upper right')

for r in r1:
    h = r.get_height()
    ax_l.annotate(f'{h:.2f}%', xy=(r.get_x()+r.get_width()/2, h), xytext=(0, 2), textcoords='offset points', ha='center', fontsize=8.2, fontweight='bold', color='#A93226')
for r in r2:
    h = r.get_height()
    ax_l.annotate(f'{h:.2f}%', xy=(r.get_x()+r.get_width()/2, h), xytext=(0, 2), textcoords='offset points', ha='center', fontsize=8.2, fontweight='bold', color='#24527A')

r3 = ax_r.bar(x - w/2, neg_crd, w, label='실질금리 마이너스(<0)', color='#D9534F')
r4 = ax_r.bar(x + w/2, pos_crd, w, label='실질금리 플러스(>=0)', color='#4A7BB7')
ax_r.set_title('가계신용 연평균 증가율 (%)', fontsize=10.5, fontweight='bold')
ax_r.set_ylabel('증가율 (%)', fontsize=9.5, fontweight='bold')
ax_r.set_xticks(x)
ax_r.set_xticklabels(scenarios, fontsize=8.8)
ax_r.set_ylim(0, 10.5)
ax_r.grid(axis='y', linestyle='--', alpha=0.4)
ax_r.spines['top'].set_visible(False)
ax_r.spines['right'].set_visible(False)
ax_r.legend(fontsize=8.5, loc='upper right')

for r in r3:
    h = r.get_height()
    ax_r.annotate(f'{h:.2f}%', xy=(r.get_x()+r.get_width()/2, h), xytext=(0, 2), textcoords='offset points', ha='center', fontsize=8.2, fontweight='bold', color='#A93226')
for r in r4:
    h = r.get_height()
    ax_r.annotate(f'{h:.2f}%', xy=(r.get_x()+r.get_width()/2, h), xytext=(0, 2), textcoords='offset points', ha='center', fontsize=8.2, fontweight='bold', color='#24527A')

fig.suptitle('보완 점검 결과: 2022년 긴축 충격 제외 시 마이너스 구간의 자금 증가율이 플러스 구간을 상회한다', fontsize=11, fontweight='bold', y=1.02)
plt.tight_layout()
plt.savefig('fig3_robustness_check.png', dpi=160, bbox_inches='tight')
plt.show()
