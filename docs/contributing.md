# Contributing to Binance MCP Server

Thank you for your interest in contributing to the Binance MCP Server! This document provides guidelines and information for contributors.

## 🤝 How to Contribute

When contributing to this repository, please first discuss the changes you wish to make via issue, email, or any other method with the project maintainers before making significant changes.

### Quick Start for Contributors

1. **Fork the repository** on GitHub
2. **Clone your fork** locally
3. **Set up development environment** (see [Development Guide](development.md))
4. **Create a feature branch** from `main`
5. **Make your changes** following our coding standards
6. **Test thoroughly** on testnet
7. **Submit a pull request** with clear description

## 🛠️ Development Setup

See our comprehensive [Development Guide](development.md) for detailed setup instructions, including:

- Prerequisites and installation
- Project structure and how a tool works
- Testing guidelines
- Adding new tools

## 📋 Pull Request Process

### Before Submitting

- [ ] **Test your changes** thoroughly on Binance testnet
- [ ] **Run the full test suite** and ensure all tests pass
- [ ] **Update documentation** if you've changed APIs or added features
- [ ] **Follow code style guidelines** (type hints, typed result models, described fields)
- [ ] **Add tests** for new functionality
- [ ] **Check that build succeeds** with your changes

### Pull Request Requirements

1. **Clear description** of what the PR does and why
2. **Link to related issues** if applicable
3. **Screenshots** for UI changes (if any)
4. **Testing evidence** that changes work on testnet
5. **Documentation updates** for new features or API changes
6. **Version update** if this is a breaking change

### Review Process

1. **Tests** must pass
2. **Code review** by project maintainers
3. **Security review** for changes affecting API interactions
4. **Documentation review** for completeness
5. **Final approval** and merge

## 🧪 Testing Guidelines

### Testing Requirements

- **Unit tests** for each tool implementation, asserting on the returned model
- **MCP-level tests** with the in-memory client (`mcp.Client(mcp)`) for schemas, structured output and `is_error` results
- **Error handling tests** using `pytest.raises(ToolError)` for invalid input and Binance errors
- **Mocks only**: replace `binance_mcp_server.core.client._client` with a mock; tests never call Binance

### Testing on Testnet

Always test new features on Binance testnet:

```bash
export BINANCE_TESTNET="true"
export BINANCE_API_KEY="your_testnet_key"
export BINANCE_API_SECRET="your_testnet_secret"
```

### Test Commands

```bash
# Run all tests
uv run --with pytest pytest -q

# Run specific tests
uv run --with pytest pytest -q tests/toolsets/spot/test_market.py
```

## 📝 Documentation Guidelines

### Documentation Requirements

- **API documentation** for any new tools (see [API Reference](api-reference.md))
- **Code comments** for complex logic
- **Type hints** for all function parameters and returns
- **`Field(description=...)`** on every parameter and result field: these become the schemas MCP clients see
- **A one-line docstring** on each tool: it becomes the tool description
- **Usage examples** for new features

### Documentation Style

Follow our established patterns:

- Use **clear, concise language**
- Include **practical examples**
- Provide **error handling guidance**
- Add **security considerations** where relevant

## 🎯 Types of Contributions

### 🐛 Bug Reports

When reporting bugs, please include:

- **Environment details** (Python version, OS, package version)
- **Steps to reproduce** the issue
- **Expected vs actual behavior**
- **Error messages** and stack traces
- **Minimal code example** if possible

### ✨ Feature Requests

For new features:

- **Describe the use case** and business value
- **Provide examples** of how it would be used
- **Consider backward compatibility**
- **Check existing issues** to avoid duplicates

### 📚 Documentation Improvements

Documentation contributions are always welcome:

- **Fix typos** and grammatical errors
- **Improve clarity** of existing content
- **Add missing examples**
- **Update outdated information**

### 🔧 Code Contributions

#### New Tools

When adding new Binance API tools:

1. **Pick the endpoint** from your toolset's `Build` rows in [Tool coverage](tool-coverage.md)
2. **Write one decorated function** in `binance_mcp_server/toolsets/<toolset>/<resource>.py`, following [the tool contract](architecture.md#the-tool-contract): `@tool(toolset, risk, title)`, typed parameters, a pydantic result model, no try/except
3. **Add tests** in `tests/toolsets/<toolset>/`
4. **Regenerate** the catalog and coverage doc: `python scripts/tool_coverage.py`
5. **Document the tool** in the API reference

Only your toolset's directories change; `server.py` and `core/` don't.

#### Bug Fixes

- **Include tests** that reproduce the bug
- **Fix only the specific issue**
- **Maintain backward compatibility**
- **Update documentation** if behavior changes

## 📏 Code Standards

### Python Code Style

- **PEP 8** style, matching the surrounding code
- **pytest** for testing
- **Type hints** everywhere; pydantic models for tool results
- **No unused imports** (`uvx ruff check --select F401` is a quick check)

### Code Quality

- **Type hints** for all function signatures
- **Error handling through `binance_tool`**: raise `InvalidInputError` for input the model can fix; let Binance and unexpected errors propagate to the decorator and the SDK
- **Typed results**: `DecimalStr` for amounts, `UnixMs` for timestamps, enums for fixed value sets
- **Correct annotations**: `READ_ONLY` unless the tool changes account state (`PLACES_ORDER`)
- **Security** best practices for credential handling

### Commit Messages

Use [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): subject`, scope optional.
Types: `build chore ci docs feat fix perf refactor revert style test`. The `commit-msg` hook enforces it.

```
feat(tools): add get_margin_info tool
fix(config): handle missing environment variables
docs: update examples for get_balance
```

## 🔀 Workflow

1. One-time setup: `just setup` (installs deps with uv, points git at `.githooks/`, installs pre-commit, creates `.env` from `.env.example`).
2. Branch from `main`: `feat/short-name`, `fix/short-name`. `main` is protected: changes land only through a PR.
3. Run `just check` before pushing (pre-commit hooks: ruff, yamllint, shellcheck, gitleaks, actionlint, zizmor; then the test suite).
4. Open a PR. Its **title** must be a Conventional Commit, since it becomes the squash commit. CI (lint, tests on Python 3.10 and 3.13), security scans (Gitleaks, Trivy) and the AI review (PR-Agent) run automatically. Comment `/review`, `/describe`, `/improve` or `/ask` to run PR-Agent on demand.
5. Squash-merge once green.

## 🚀 Release Process

Releases are automated with `release-please`. It keeps a release PR open on `main` with the next version
(`pyproject.toml`) and `CHANGELOG.md`, derived from commit types (`fix` → patch, `feat` → minor, `!` → major).
Merging it tags the version, creates the GitHub Release and publishes to PyPI. Don't bump the version by hand.

### Release Checklist

- [ ] Manual testing on testnet for trading/funds changes
- [ ] Documentation is up to date

## 🔒 Security Guidelines

### API Key Security

- **Never commit** API keys or secrets
- **Use environment variables** for all credentials
- **Test with testnet** credentials only
- **Document security requirements** for new features

### Code Security

- **Validate all inputs**: strict `Annotated` parameter schemas plus the validators in `core/validation.py`
- **Never put secrets in error messages**: `ToolError` text is sanitized, but don't build messages from credentials
- **Let unexpected exceptions propagate**: the SDK masks them so internals don't reach the client
- **Give every tool the right `Risk`**: it sets the annotations clients use to ask the user first, and keeps write tools off unless the user enables them

## 📞 Getting Help

### Community Support

- **GitHub Issues**: Bug reports and feature requests
- **GitHub Discussions**: General questions and community support
- **Documentation**: Comprehensive guides and API reference

### Maintainer Contact

For security issues or private discussions:
- Email: [dossehdosseh14@gmail.com](mailto:dossehdosseh14@gmail.com)

## 📜 Code of Conduct

### Our Pledge

We pledge to make participation in this project a harassment-free experience for everyone, regardless of age, body size, disability, ethnicity, gender identity and expression, level of experience, nationality, personal appearance, race, religion, or sexual identity and orientation.

### Our Standards

Examples of behavior that contributes to creating a positive environment include:

- Using welcoming and inclusive language
- Being respectful of differing viewpoints and experiences
- Gracefully accepting constructive criticism
- Focusing on what is best for the community
- Showing empathy towards other community members

### Enforcement

Instances of unacceptable behavior may be reported by contacting the project team at [dossehdosseh14@gmail.com](mailto:dossehdosseh14@gmail.com). All complaints will be reviewed and investigated promptly and fairly.

---

Thank you for contributing to the Binance MCP Server! Your efforts help make cryptocurrency trading more accessible through AI agents and the Model Context Protocol.
