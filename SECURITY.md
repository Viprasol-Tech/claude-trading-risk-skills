# Security policy

## Reporting a vulnerability

Please report security problems privately through
[GitHub security advisories](https://github.com/Viprasol-Tech/claude-trading-risk-skills/security/advisories/new)
or by email to [support@viprasol.com](mailto:support@viprasol.com). Do not open a public issue.
We aim to reply within 3 working days.

## Scope

- The bundled scripts (`var_es.py`, `drawdown.py`) read files you pass in, make no
  network calls and never place or cancel orders.
- Skill instructions that could lead an assistant to disable risk controls, place live
  orders without the user's say-so, or present an estimate as a guarantee.

## Keep secrets out of chats

These skills never need broker or exchange credentials. Never paste API keys, account
numbers or client positions into an issue, pull request or chat; rotate any key that
was exposed.
