# 比特币彩虹图 · BTC Rainbow Chart

一个脚本，每天一张比特币彩虹图：价格现在落在长期趋势的哪个位置，贵还是便宜，一眼看清。

One script, one chart a day: where Bitcoin's price sits relative to its long-term trend — cheap or expensive, at a glance.

## 它做什么 / What it does

- 抓 BTC 日线收盘价（2012 年起），渲染彩虹图 PNG，打印一行 JSON。
- Fetches daily BTC closes (since 2012), renders a rainbow-chart PNG, prints one line of JSON.
- 历史数据缓存到本地 `btc_history.json`，重跑只补最近几天，秒级出图。
- History is cached in `btc_history.json`; reruns only fetch the last few days.

## 方法 / Method

经典彩虹图是幂律口径的对数回归：

```
log10(price) = a + b · log10(days since 2009-01-03)
```

对 2012 年起的全部日收盘价做回归得到长期趋势线，彩虹带是趋势线上下固定的 log10 偏移。带宽按历史残差分布定标（残差约 −0.51 ~ +1.03，中位数约 −0.05），所以中性带压在趋势线略下方，上方泡沫带更宽——历史冲顶的偏离远大于探底。

The classic rainbow chart is a power-law (log-log) regression of price on days since genesis (2009-01-03), fit on all daily closes since 2012. The bands are fixed log10 offsets around that trend line, calibrated to the historical residual distribution.

## 区间 / Zones

| 区间 Zone | 相对趋势线 log10 偏移 Offset |
|---|---|
| 极度低估 Extremely undervalued | < −0.50 |
| 低估 Undervalued | −0.50 ~ −0.40 |
| 买入区 Buy zone | −0.40 ~ −0.30 |
| 相对便宜 Relatively cheap | −0.30 ~ −0.20 |
| 中性 Neutral | −0.20 ~ −0.10 |
| 偏贵 Slightly expensive | −0.10 ~ +0.05 |
| 高估 Overvalued | +0.05 ~ +0.20 |
| 泡沫 Bubble | +0.20 ~ +0.40 |
| 极度泡沫 Extreme bubble | > +0.40 |

## 数据源 / Data source

公开 API，无需 key / Public APIs, no key required:

- 主源 Primary: [Bitstamp](https://www.bitstamp.net/api/) BTC/USD 日线（2012 年起全历史）
- 备源 Fallbacks: Binance 公开镜像 `data-api.binance.vision`、OKX 公开 K 线

## 用法 / Usage

```bash
pip install -r requirements.txt
python3 btc_rainbow_daily.py
```

输出 / Output:

```json
{"date": "2026-12-25", "close": 49685.69, "zone": "极度低估", "png": ".../btc-rainbow-2026-12-25.png"}
```

可选参数 / Options:

```bash
python3 btc_rainbow_daily.py --out chart.png --cache my_cache.json
```

中文标签需要 CJK 字体（如 Noto Sans CJK）；没有时图仍可生成，中文可能显示为方框。
Chinese labels need a CJK font (e.g. Noto Sans CJK); without one the chart still renders but labels may show as boxes.

## 免责声明 / Disclaimer

彩虹图只是位置指标：价格相对长期趋势贵还是便宜。它不预测方向，不构成投资建议。趋势线是历史拟合，未来完全可能偏离甚至失效。

The rainbow chart is a position indicator only — cheap or expensive relative to a historical trend fit. It does not predict direction and is not investment advice.

## License

MIT © yu ([@polan380](https://github.com/polan380))
