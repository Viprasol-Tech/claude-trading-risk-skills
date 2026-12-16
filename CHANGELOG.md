# Changelog

All notable changes are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [1.0.1] - 2026-12-16

### Fixed
- Skill headers that were not valid YAML, so strict readers could skip the skill; the tests now check this.

## [1.0.0] - 2026-12-11

### Added
- `risk-desk` Claude Code plugin with 6 skills: `var-es`, `var-backtesting`,
  `volatility-correlation`, `drawdown-sizing`, `stress-testing`,
  `risk-controls`.
- `var_es.py`: historical, normal, Cornish-Fisher and EWMA VaR and ES; rolling
  backtests with Kupiec, Christoffersen, the Basel traffic light (1996 plus
  factors and FRTB multipliers) and the Acerbi-Szekely Z2 test.
- `drawdown.py`: drawdown statistics and a block-bootstrap probability of
  hitting a drawdown limit.
