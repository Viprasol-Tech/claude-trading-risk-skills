<div align="center">

<img src=".github/social-preview.png" alt="Claude Trading Risk Skills: VaR, ES, drawdowns, stress tests and kill switches." width="100%">

# Claude Trading Risk Skills: VaR, Drawdown and Stress Tests

Claude Code skills for trading and portfolio risk.

**VaR and Expected Shortfall · VaR backtests and the Basel traffic light · volatility and correlation · drawdowns and sizing · stress tests · pre-trade controls and kill switches**<br>
Know what you can lose before the market tells you, and prove your risk model works.

[![Stars](https://img.shields.io/github/stars/Viprasol-Tech/claude-trading-risk-skills?style=for-the-badge&logo=github&color=d9ae58)](https://github.com/Viprasol-Tech/claude-trading-risk-skills/stargazers)
[![License: MIT](https://img.shields.io/badge/license-MIT-25342f?style=for-the-badge)](LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude_Code-skills_%2B_plugin-d97757?style=for-the-badge)](https://code.claude.com/docs/en/skills)
[![Skills](https://img.shields.io/badge/skills-6-765820?style=for-the-badge)](#-whats-inside)
[![CI](https://img.shields.io/github/actions/workflow/status/Viprasol-Tech/claude-trading-risk-skills/ci.yml?branch=main&style=for-the-badge&label=tests)](https://github.com/Viprasol-Tech/claude-trading-risk-skills/actions/workflows/ci.yml)

[Quick start](#-quick-start) · [What's inside](#-whats-inside) · [Examples](#-just-ask) · [Scripts](#-bundled-scripts) · [Questions](#-questions-people-ask) · [Changelog](CHANGELOG.md)

</div>

---

## 💬 Just ask

Install once, then talk to Claude Code normally. The right skill loads by itself.

```text
> What's the 99% VaR and Expected Shortfall of my strategy? Here are the daily returns.
> Backtest my VaR model. Which Basel zone is it in?
> How likely am I to hit my prop firm's 10% drawdown in the next 60 days?
> Stress-test my crypto book against March 2020, LUNA and FTX.
> Add pre-trade checks and a kill switch to my trading bot.
> Should I use half Kelly or volatility targeting for this strategy?
```

## 📦 What's inside

| Skill | What it does |
| --- | --- |
| 📏 **`var-es`** | Historical, normal, **Cornish–Fisher** and **EWMA** VaR and ES, scaling pitfalls, coherence, and FRTB's 97.5% ES with its Dec 2026 status. Ships a **VaR/ES calculator**. |
| 🚦 **`var-backtesting`** | **Kupiec**, **Christoffersen**, the **Basel traffic light** (1996 plus factors and FRTB multipliers) and the **Acerbi–Székely ES test**. |
| 🌊 **`volatility-correlation`** | RiskMetrics EWMA (0.94 / 0.97), GARCH(1,1), realised vol, annualisation, correlations in crashes, **Ledoit–Wolf shrinkage**. |
| 📉 **`drawdown-sizing`** | Max drawdown and recovery, Calmar, why drawdowns grow with time, **drawdown-limit odds**, Kelly and fractional Kelly, vol targeting. Ships a **drawdown analyser**. |
| 🌪️ **`stress-testing`** | Dated historical scenarios (1987, 2008, 2020, 2024, CHF 2015, LUNA, FTX), reverse stress tests, BCBS principles, margin and liquidity. |
| 🛑 **`risk-controls`** | Order, price, position and loss limits, rate checks and **kill switches**, mapped to SEC 15c3-5, FINRA 15-09, CFTC, MiFID II RTS 6, FIA 2024 and SEBI. |

Facts come from BCBS documents, the RiskMetrics Technical Document, the
original papers (Kupiec, Christoffersen, Acerbi–Székely, Magdon-Ismail et al.,
Ledoit–Wolf), regulator rule text and FIA guidance, checked 11 December 2026
and linked in every skill's `reference.md`. Not financial or legal advice.

## ⚡ Quick start

**Option A: Claude Code plugin (recommended)**

```bash
claude plugin marketplace add Viprasol-Tech/claude-trading-risk-skills
claude plugin install risk-desk@claude-trading-risk-skills
```

Skills are then available as `/risk-desk:<skill>` and load automatically
when your request matches.

Want every Viprasol plugin? Add the [Viprasol marketplace](https://github.com/Viprasol-Tech/claude-plugins) once:
`claude plugin marketplace add Viprasol-Tech/claude-plugins`, then
`claude plugin install <plugin>@viprasol`.

**Option B: the open `skills` installer** ([skills.sh](https://skills.sh), needs Node.js)

```bash
npx skills add Viprasol-Tech/claude-trading-risk-skills --agent claude-code
```

Choose all skills when it asks: some of them share a script.

**Option C: installer** (copies the skills to `~/.claude/skills`, replacing
any existing skills with the same names)

```bash
git clone https://github.com/Viprasol-Tech/claude-trading-risk-skills
cd claude-trading-risk-skills
bash install.sh                                        # macOS / Linux
powershell -ExecutionPolicy Bypass -File install.ps1   # Windows
```

The scripts need only Python 3.10+, make no network calls and never touch your orders.

## 🧰 Bundled scripts

The examples use a synthetic strategy (760 daily returns, occasional crash
days, volatility that nearly doubles after day 500):

```csv
date,returns
2023-01-02,-0.000697
2023-01-03,-0.000956
2023-01-04,-0.000548
...
```

**`var_es.py estimate`** - every method side by side. Fat tails make the
normal model optimistic:

```text
$ python var_es.py estimate strategy.csv --level 0.99 --value 1000000
760 observations, level 0.99, horizon 1 day(s); losses are positive
  historical      VaR      3.3808%   ES      4.2257%   = 33,808 at risk  of value
  normal          VaR      2.9087%   ES      3.3354%   = 29,087 at risk  of value
  cornish-fisher  VaR      3.3034%   = 33,034 at risk  of value
  ewma            VaR      3.6134%   ES      4.1398%   = 36,134 at risk  of value
mean 0.00021101, sd 0.012594, skew -0.12, excess kurtosis 0.98
```

**`var_es.py backtest`** - the normal model misses the volatility change and
lands in the yellow zone and its ES statistic is negative (underestimated tail);
EWMA adapts and stays green:

```text
$ python var_es.py backtest strategy.csv --method normal
normal VaR at 0.99, 250-day window: 9 exceptions in 510 days (expected 5.1)
  kupiec                 LR   2.454   p 0.1172   not rejected at 5%
  independence           LR   0.324   p 0.5692   not rejected at 5%
  conditional_coverage   LR   2.778   p 0.2493   not rejected at 5%
  traffic light: YELLOW (P(X <= 9) = 96.5164%)
  (Basel scores 250-day windows; zones here use the same binomial rule for this sample size)
  ES test (Acerbi-Szekely Z2): -1.030 (0 = right, negative = underestimates; zone thresholds apply at --level 0.975 only)

$ python var_es.py backtest strategy.csv --method ewma
ewma VaR at 0.99, 250-day window: 5 exceptions in 510 days (expected 5.1)
  kupiec                 LR   0.002   p 0.9644   not rejected at 5%
  independence           LR   0.099   p 0.7528   not rejected at 5%
  conditional_coverage   LR   0.101   p 0.9507   not rejected at 5%
  traffic light: GREEN (P(X <= 5) = 59.8333%)
  (Basel scores 250-day windows; zones here use the same binomial rule for this sample size)
  ES test (Acerbi-Szekely Z2): -0.076 (0 = right, negative = underestimates; zone thresholds apply at --level 0.975 only)
```

**`drawdown.py`** - drawdown history, and the odds of hitting a 10% trailing limit starting from today's 6.28% drawdown (add `--static` for a limit fixed at the starting balance):

```text
$ python drawdown.py stats strategy.csv
761 points from start to 2025-11-28
max drawdown     28.94%  (peak 2023-09-11, trough 2025-05-07, recovered not yet)
longest under water  579 periods
current drawdown 6.28%
annual return    3.37%   annual volatility 19.99%
Calmar ratio     0.12  (full-history CAGR / max drawdown; Young's original uses 36 months)

$ python drawdown.py limit strategy.csv --limit 0.1 --horizon 60 --sims 20000 --seed 7
P(trailing (from the running peak) drawdown of 10.0% within 60 periods, starting 6.28% down) ~= 62.8%  (+/- 0.7%, 20000 resamples of 5-period blocks from 760 returns)
note: daily-loss rules are not modelled; check them separately
note: resampling assumes the future looks like this history; stress-test separately
```

## ❓ Questions people ask

### Why does my VaR backtest fail the Kupiec test with zero exceptions?

With 250 days at 99%, only 1 to 6 exceptions pass the Kupiec test. Zero also fails, because the model is too conservative. The test also has little power at 250 days: it cannot reliably tell a 99% model from a 98% one.
[More on this](plugins/risk-desk/skills/var-backtesting/SKILL.md)

### When does FRTB take effect in the EU, UK and US?

As of December 2026, the EU applies FRTB from 1 January 2027 with relief to end-2029. UK internal models start 1 January 2028. The US re-proposed its rules in March 2026 and has no final rule. RBI's market-risk Directions take effect 1 April 2027 on a simplified standardised approach.
[More on this](plugins/risk-desk/skills/var-es/SKILL.md)

### How many VaR exceptions put a bank in the Basel red zone?

Counting exceptions over the last 250 days at 99%, 0 to 4 is green, 5 to 9 is yellow (amber under FRTB), and 10 or more is red. In 1996 a red zone raised the multiplier automatically from 3 to 4. Under FRTB the red multiplier is 2.00.
[More on this](plugins/risk-desk/skills/var-backtesting/SKILL.md)

### Should a trading bot's message throttle ever block order cancels?

No. A message throttle must never reject a cancel request. Per FIA best practices, local order-by-order pre-trade controls are the primary defence against erroneous orders, with credit limits as a backstop. The kill switch disables all trading for the account, allows only risk-reducing orders after it, and needs a human to re-enable trading.
[More on this](plugins/risk-desk/skills/risk-controls/SKILL.md)

Answers come from the linked skills, checked in November and December 2026. Rules, fees and limits change, so confirm one before you rely on it.

## 🗂️ Repository layout

```text
.claude-plugin/marketplace.json          marketplace manifest
plugins/risk-desk/
  .claude-plugin/plugin.json             plugin manifest
  skills/<skill>/SKILL.md                one folder per skill
  skills/<skill>/reference.md            sources
  skills/var-es/scripts/var_es.py
  skills/drawdown-sizing/scripts/drawdown.py
tests/validate_repo.py                   CI: manifests, frontmatter, links, scripts
```

## ⚠️ Disclaimer

Risk numbers are estimates from past data and models; the next crisis may
look nothing like the last one. Use them with stress tests and hard limits,
never as a promise. Rules and dates change: check the regulator before relying
on them. Not financial or legal advice.

## 🤝 Contributing

Corrections that cite BCBS documents, papers or rule text are the most
valuable contribution. See [CONTRIBUTING.md](CONTRIBUTING.md) and run
`python tests/validate_repo.py` before opening a PR. More free Claude Code
packs from Viprasol:
[claude-youtube-analytics-skills](https://github.com/Viprasol-Tech/claude-youtube-analytics-skills) ·
[claude-mt5-skills](https://github.com/Viprasol-Tech/claude-mt5-skills) ·
[claude-execution-tca-skills](https://github.com/Viprasol-Tech/claude-execution-tca-skills) ·
[claude-backtesting-skills](https://github.com/Viprasol-Tech/claude-backtesting-skills) ·
[claude-prop-firm-skills](https://github.com/Viprasol-Tech/claude-prop-firm-skills) ·
[claude-trading-skills](https://github.com/Viprasol-Tech/claude-trading-skills) ·
[claude-ml-trading-skills](https://github.com/Viprasol-Tech/claude-ml-trading-skills) ·
[claude-market-data-skills](https://github.com/Viprasol-Tech/claude-market-data-skills) ·
[claude-options-trading-skills](https://github.com/Viprasol-Tech/claude-options-trading-skills) ·
[claude-ai-trading-agent-skills](https://github.com/Viprasol-Tech/claude-ai-trading-agent-skills) ·
[claude-broker-api-skills](https://github.com/Viprasol-Tech/claude-broker-api-skills) ·
[claude-crypto-bot-skills](https://github.com/Viprasol-Tech/claude-crypto-bot-skills) ·
[claude-freqtrade-skills](https://github.com/Viprasol-Tech/claude-freqtrade-skills) ·
[claude-tradingview-automation-skills](https://github.com/Viprasol-Tech/claude-tradingview-automation-skills) ·
[claude-prediction-market-skills](https://github.com/Viprasol-Tech/claude-prediction-market-skills) ·
[claude-fintech-skills](https://github.com/Viprasol-Tech/claude-fintech-skills) ·
[claude-india-stack-skills](https://github.com/Viprasol-Tech/claude-india-stack-skills) ·
[claude-voice-agent-skills](https://github.com/Viprasol-Tech/claude-voice-agent-skills) ·
[claude-telegram-bot-skills](https://github.com/Viprasol-Tech/claude-telegram-bot-skills) ·
[claude-whatsapp-business-skills](https://github.com/Viprasol-Tech/claude-whatsapp-business-skills) ·
[claude-discord-bot-skills](https://github.com/Viprasol-Tech/claude-discord-bot-skills) ·
[claude-video-editing-skills](https://github.com/Viprasol-Tech/claude-video-editing-skills) ·
[claude-audio-editing-skills](https://github.com/Viprasol-Tech/claude-audio-editing-skills).

## 📬 Contact — Viprasol Tech Private Limited

Need risk dashboards, kill switches or a full trading system built? We build them.

- 🌐 Website: [viprasol.com](https://viprasol.com)
- ✉️ Email: [support@viprasol.com](mailto:support@viprasol.com)
- 💬 Telegram: [t.me/viprasol_help](https://t.me/viprasol_help) · 📱 WhatsApp: +91 96336 52112
- 🐙 GitHub: [@Viprasol-Tech](https://github.com/Viprasol-Tech) · 💼 [LinkedIn](https://www.linkedin.com/in/viprasol/) · 𝕏 [@viprasol](https://twitter.com/viprasol)

## License

[MIT](LICENSE) © 2026 Viprasol Tech Private Limited
