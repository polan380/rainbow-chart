#!/usr/bin/env python3
"""比特币彩虹图每日更新：抓 BTC 日线收盘价，渲染 PNG。
用法: python3 btc_rainbow_daily.py [--out 输出png路径] [--cache 缓存json路径]
打印 JSON: date, close, zone, png

方法（经典 BTC rainbow / 幂律口径）：
  对 2012 年起的日收盘价做回归 log10(price) = a + b * log10(days_since_genesis)，
  genesis 取 2009-01-03。彩虹带是回归线上下固定的 log10 偏移（见 EDGES），
  只是位置指标（价格相对长期趋势贵还是便宜），不是预测，不构成交易建议。
  注：若改用 log10(price) 对天数线性回归，趋势线会指数陡升（2026 年底约 $34 万），
  与经典彩虹图不符，故用 log-log。

数据源（公开 API，无需 key）：
  主源 Bitstamp BTC/USD 日线（2012 年起全历史）；Binance 主站在此网络返回 451，
  其公开镜像 data-api.binance.vision 可用但 BTCUSDT 日线只到 2017-08，
  回归需要 2012+ 数据，故作备源；再备 OKX 公开 K 线。
  历史缓存到同目录 btc_history.json，重跑只补最近几天。
"""
import argparse, json, sys, urllib.request, datetime, pathlib, math, statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib import font_manager
for _f in ["/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]:
    try:
        font_manager.fontManager.addfont(_f)
    except Exception:
        pass
plt.rcParams["font.family"] = "Noto Sans CJK JP"
plt.rcParams["axes.unicode_minus"] = False

BASE = pathlib.Path(__file__).resolve().parent
DEFAULT_CACHE = BASE / "btc_history.json"
GENESIS = datetime.date(2009, 1, 3)
START = datetime.date(2012, 1, 1)

# 9 个区间，EDGES 为相对回归线的 log10 偏移边界（10 条边）。
# 依据 2012+ 残差分布定标：残差约 -0.51 ~ +1.03，中位数约 -0.05，
# 故中性带压在回归线略下方，上方泡沫带更宽（历史冲顶偏离远大于探底）。
ZONES = ["极度低估", "低估", "买入区", "相对便宜", "中性",
         "偏贵", "高估", "泡沫", "极度泡沫"]
EDGES = [-0.50, -0.40, -0.30, -0.20, -0.10, 0.05, 0.20, 0.40, 0.65, 0.90]
COLORS = ["#5b2a86", "#2a4d9b", "#2a7f9e", "#2a9e6e", "#8fbf3f",
          "#e3c93f", "#e8912d", "#d95d28", "#c62f2f"]


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def fetch_bitstamp(since):
    """Bitstamp BTC/USD 日线，since 为 date，分页拉到最新。返回 {date: close}"""
    out, cursor = {}, int(datetime.datetime(since.year, since.month, since.day,
                                            tzinfo=datetime.timezone.utc).timestamp())
    while True:
        rows = _get(f"https://www.bitstamp.net/api/v2/ohlc/btcusd/"
                    f"?step=86400&limit=1000&start={cursor}")["data"]["ohlc"]
        if not rows:
            break
        for r in rows:
            d = datetime.datetime.fromtimestamp(int(r["timestamp"]),
                                                datetime.timezone.utc).date()
            out[d.isoformat()] = float(r["close"])
        if len(rows) < 1000:
            break
        cursor = int(rows[-1]["timestamp"]) + 86400
    return out


def fetch_binance_vision(since):
    """Binance 公开镜像 BTCUSDT 日线（2017-08 起），备源。"""
    out = {}
    cursor = int(datetime.datetime(since.year, since.month, since.day,
                                   tzinfo=datetime.timezone.utc).timestamp()) * 1000
    while True:
        rows = _get(f"https://data-api.binance.vision/api/v3/klines"
                    f"?symbol=BTCUSDT&interval=1d&limit=1000&startTime={cursor}")
        if not rows:
            break
        for r in rows:
            d = datetime.datetime.fromtimestamp(r[0] / 1000,
                                                datetime.timezone.utc).date()
            out[d.isoformat()] = float(r[4])
        if len(rows) < 1000:
            break
        cursor = rows[-1][0] + 86400000
    return out


def fetch_okx(since):
    """OKX 公开历史 K 线 BTC-USDT 日线（UTC），备源。"""
    out, after = {}, ""
    while True:
        url = ("https://www.okx.com/api/v5/market/history-candles"
               f"?instId=BTC-USDT&bar=1Dutc&limit=300{after}")
        rows = _get(url)["data"]
        if not rows:
            break
        for r in rows:
            d = datetime.datetime.fromtimestamp(int(r[0]) / 1000,
                                                datetime.timezone.utc).date()
            if d >= since:
                out[d.isoformat()] = float(r[4])
        oldest = min(int(r[0]) for r in rows)
        if datetime.datetime.fromtimestamp(oldest / 1000,
                                           datetime.timezone.utc).date() <= since:
            break
        after = f"&after={oldest}"
    return out


def load_history(cache=DEFAULT_CACHE):
    hist = {}
    if cache.exists():
        hist = json.loads(cache.read_text())
    if hist:
        since = datetime.date.fromisoformat(max(hist)) - datetime.timedelta(days=3)
    else:
        since = START
    fresh, last_err = None, None
    for fetch in (fetch_bitstamp, fetch_binance_vision, fetch_okx):
        try:
            fresh = fetch(since)
            if fresh:
                break
        except Exception as e:
            last_err = e
    if fresh:
        hist.update(fresh)
        cache.write_text(json.dumps(hist, sort_keys=True))
    elif hist:
        print(f"fetch failed, using cache: {last_err}", file=sys.stderr)
    else:
        raise SystemExit(f"no BTC history available: {last_err}")
    return {d: c for d, c in hist.items() if d >= START.isoformat() and c > 0}


def main():
    parser = argparse.ArgumentParser(description="比特币彩虹图每日更新 / BTC rainbow chart")
    parser.add_argument("--out", help="输出 PNG 路径（默认脚本同目录 btc-rainbow-YYYY-MM-DD.png）")
    parser.add_argument("--cache", default=str(DEFAULT_CACHE),
                        help="历史缓存 JSON 路径（默认脚本同目录 btc_history.json）")
    args = parser.parse_args()
    hist = load_history(pathlib.Path(args.cache))
    dates = sorted(hist)
    latest_date, latest_close = dates[-1], hist[dates[-1]]

    # 回归 log10(price) ~ log10(days since genesis)，2012+ 全样本
    xs = [math.log10((datetime.date.fromisoformat(d) - GENESIS).days) for d in dates]
    ys = [math.log10(hist[d]) for d in dates]
    mx, my = statistics.mean(xs), statistics.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    a = my - b * mx

    def trend(d):
        return 10 ** (a + b * math.log10((d - GENESIS).days))

    resid = math.log10(latest_close) - math.log10(trend(datetime.date.fromisoformat(latest_date)))
    zone = ZONES[0] if resid < EDGES[0] else ZONES[-1]
    for i in range(len(ZONES)):
        if EDGES[i] <= resid < EDGES[i + 1]:
            zone = ZONES[i]
            break

    # 渲染：2012 年起全程
    plot_dates = [datetime.date.fromisoformat(d) for d in dates]
    trend_y = [trend(d) for d in plot_dates]
    fig, ax = plt.subplots(figsize=(12, 6.5), dpi=150)
    for i in range(len(ZONES)):
        y_bot = [y * 10 ** EDGES[i] for y in trend_y]
        y_top = [y * 10 ** EDGES[i + 1] for y in trend_y]
        ax.fill_between(plot_dates, y_bot, y_top, color=COLORS[i],
                        alpha=0.55, label=ZONES[i], linewidth=0)
    ax.plot(plot_dates, trend_y, color="gray", linestyle="--", linewidth=1, label="长期趋势线")
    ax.plot(plot_dates, [hist[d] for d in dates], color="black", linewidth=1.2, label="BTC/USD")
    ax.scatter([plot_dates[-1]], [latest_close], color="red", zorder=5, s=36)
    ax.annotate(f"{latest_date}  ${latest_close:,.0f}\n{zone}",
                (plot_dates[-1], latest_close), textcoords="offset points",
                xytext=(-110, -42), fontsize=11, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color="red"))
    ax.set_yscale("log")
    ax.set_ylabel("BTC 价格 USD（对数坐标）")
    ax.set_title(f"比特币彩虹图 · {latest_date} ${latest_close:,.2f} · {zone}", fontsize=14)
    ax.grid(True, alpha=0.25)
    ax.legend(ncol=5, loc="upper left", fontsize=9, framealpha=0.9)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.tight_layout()
    out = args.out or str(BASE / f"btc-rainbow-{latest_date}.png")
    fig.savefig(out)
    print(json.dumps({"date": latest_date, "close": latest_close, "zone": zone, "png": out},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
