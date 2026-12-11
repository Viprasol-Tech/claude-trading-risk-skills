# Contributing

Thanks for helping traders measure and limit their risk. Fixes, new skills, better checklists and corrections
are all welcome.

## Ways to help

- **Fix a fact.** Link the paper, BCBS document, regulator rule text or exchange documentation for every fact.
- **Improve a skill.** Each skill is a folder in `plugins/risk-desk/skills/`
  with a `SKILL.md` (YAML frontmatter `name` + `description`, then instructions).
- **Add a skill.** Same layout. Keep `SKILL.md` under 500 lines; put long
  reference material in a separate file linked from it.
- **Improve the scripts** in `var-es/scripts` and `drawdown-sizing/scripts`.
  They must stay standard-library only, make no network calls, and keep `--self-test` passing.

## Before you open a PR

```bash
python tests/validate_repo.py
python plugins/risk-desk/skills/var-es/scripts/var_es.py --self-test
python plugins/risk-desk/skills/drawdown-sizing/scripts/drawdown.py --self-test
```

Never include API keys, account numbers or real client positions.

## Ground rules

- Accuracy over volume: cite primary sources.
- Risk numbers are estimates, not guarantees; nothing here is financial or legal advice.
