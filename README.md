<!-- Path: README.md -->

# Gen-Desk Admin (`gen-desk-admin`)

Administrative database provisioning and bulk record-loading CLI utilities extracted from [`gen-desk`](https://github.com/glnnlhmn/gen-desk).

## Environment Setup

```bash
pip install -e ".[dev]"
```

## Quality Gates

```bash
ruff check src/ tests/
ruff format --check src/ tests/
mypy src/ tests/
pytest --cov=gen_desk_admin --cov-branch
```
