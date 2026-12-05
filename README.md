# gpu-price-tracker

[![Vast H100](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect.yml/badge.svg)](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect.yml)
[![RunPod H100](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect_runpod.yml/badge.svg)](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect_runpod.yml)
[![Vast B200](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect_vast_b200.yml/badge.svg)](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect_vast_b200.yml)
[![RunPod B200](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect_runpod_b200.yml/badge.svg)](https://github.com/leonidas7806/gpu-price-tracker/actions/workflows/collect_runpod_b200.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

An open, offer-level price history of **NVIDIA H100 and B200 cloud rentals**, collected automatically three times a day from **Vast.ai** and **RunPod** since September 2026.

## Why

GPU compute is turning into a traded commodity. CME announced compute futures settled on GPU rental price indices (Silicon Data H100 / B200), scheduled to launch in October 2026.

An index is a single number. The underlying market is not: on any given day the same H100 can rent for very different prices depending on the platform, the host and the region. Public, raw, timestamped data to check what an index smooths out is hard to find.

This repo builds that dataset:

- **Every individual offer**, not an average: price, host, machine, region, reliability.
- **Collected before and after the futures launch**, so the two periods can be compared.
- **Append-only and versioned in Git**: every data point is traceable to the commit that wrote it.

## Data

| File | Source | Granularity | Since |
|---|---|---|---|
| [`data/vast_h100_v2.csv`](data/vast_h100_v2.csv) | Vast.ai marketplace | one row per available H100 SXM offer | 2026-09-16 |
| [`data/vast_b200.csv`](data/vast_b200.csv) | Vast.ai marketplace | one row per available B200 offer | 2026-09-21 |
| [`data/runpod_h100.csv`](data/runpod_h100.csv) | RunPod | lowest listed price, Secure + Community cloud | 2026-09-21 |
| [`data/runpod_b200.csv`](data/runpod_b200.csv) | RunPod | lowest listed price, Secure + Community cloud | 2026-09-21 |
| `data/vast_h100.csv` | Vast.ai | v1 schema, frozen on 2026-09-16 — kept for history, do not use | — |

All timestamps are UTC, ISO 8601. Prices are on-demand USD per hour.

### Vast.ai columns

| Column | Meaning |
|---|---|
| `timestamp_utc` | collection time (identical for all offers of one run) |
| `offer_id` | Vast offer id |
| `machine_id` | physical machine (one machine can appear as 1, 2, 4 or 8-GPU offers) |
| `host_id` | the host who sets the price |
| `verified` | Vast verification status (empty before 2026-09-21) |
| `num_gpus` | GPUs in the offer |
| `dph_total` | $/hour for the whole offer |
| `dph_per_gpu` | $/hour per GPU — the main series |
| `geolocation` | country / region |
| `reliability` | Vast host reliability score |

Duplicates are tested on `timestamp_utc` + `offer_id`.

### RunPod columns

| Column | Meaning |
|---|---|
| `cloud_type` | `secure` (datacenter) or `community` (third-party hosts) |
| `price_per_gpu_h` | lowest on-demand $/hour per GPU (empty = no stock at that time) |
| `stock_status` | `High` / `Medium` / `Low` |
| `available_gpu_counts` | rentable sizes |

### Known gaps and quirks

- **2026-09-16 15:41 → 2026-09-17 21:44 UTC:** 30-hour gap (skipped GitHub Actions run), unrecoverable.
- GitHub runs scheduled jobs with a delay of up to several hours, so runs are not evenly spaced.
- RunPod Community cloud never returns a price for these GPUs; only Secure is meaningful.
- RunPod B200 Secure is often out of stock: empty rows are written on purpose so the gap stays visible.
- Fewer Vast offers usually means more machines are rented, which is a market signal, not a bug.

Every change to the collection tool itself is logged in [`CHANGELOG.md`](CHANGELOG.md), so a surprising number can be traced to either the market or the tool.

## How it works

```
GitHub Actions (cron, 3x/day)
   │
   ├── collect_vast.py ─────────► Vast.ai search API ──► data/vast_h100_v2.csv
   ├── collect_vast_b200.py ────► Vast.ai search API ──► data/vast_b200.csv
   ├── collect_runpod.py ───────► RunPod GraphQL API ──► data/runpod_h100.csv
   └── collect_runpod_b200.py ──► RunPod GraphQL API ──► data/runpod_b200.csv
                                                              │
                                              git commit + push (3 retries)
```

Design choices:

- **Four independent pipelines.** One provider or GPU failing never stops the others.
- **Append-only CSVs.** Nothing is ever overwritten.
- **Loud failures.** Any API error (HTTP, JSON, timeout) fails the run and triggers an email. Empty results are handled per series: an empty Vast H100 result fails the run, while an empty B200 result is recorded as a visible gap.
- **Pinned dependencies** (`requests`, `pandas`) so a library update can't silently change the data.
- **API keys only in GitHub Secrets**, never in the code.

## Run it yourself

```bash
git clone https://github.com/leonidas7806/gpu-price-tracker
cd gpu-price-tracker
pip install -r requirements.txt

export VAST_API_KEY=...      # https://cloud.vast.ai/manage-keys/
export RUNPOD_API_KEY=...    # https://www.runpod.io/console/user/settings

python collect_vast.py       # appends one snapshot to data/vast_h100_v2.csv
python collect_runpod.py     # appends one snapshot to data/runpod_h100.csv
```

To run it on your own fork, add `VAST_API_KEY` and `RUNPOD_API_KEY` as repository secrets (Settings → Secrets and variables → Actions). The workflows in `.github/workflows/` take care of the schedule.

## Load the data

```python
import pandas as pd

url = "https://raw.githubusercontent.com/leonidas7806/gpu-price-tracker/main/data/vast_h100_v2.csv"
df = pd.read_csv(url, parse_dates=["timestamp_utc"])

# median H100 price per GPU per collection run, one row per physical machine
daily = (df.drop_duplicates(["timestamp_utc", "machine_id"])
           .groupby("timestamp_utc")["dph_per_gpu"]
           .median())
print(daily.tail())
```

## Roadmap

- Monthly comparison with the Silicon Data H100 rental index (SDH100RT).
- January 2027: short write-up and charts — platform prices vs. the index, before and after the CME launch.
- More providers (Lambda, others with a public pricing API).

Contributions and ideas for new sources are welcome: open an issue.

## License and data

The code is released under the [MIT License](LICENSE).

The price data is collected from the public APIs of Vast.ai and RunPod and is shared as-is for research and educational purposes. It is not affiliated with or endorsed by these providers, and their own terms apply to the underlying data. Nothing here is investment advice.
