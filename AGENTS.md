# AGENTS.md

This file gives guidance to AI agents that work on this repository.

We require pull requests made with AI to be of the highest quality.
Each pull request costs a maintainer time to review, so it must follow the rules below.
Maintainers may close a pull request that does not.

## Development

- Install nbconvert with the test dependencies: `pip install -e '.[test]'`. Some tests and features also need Pandoc and TeX Live
- Run the tests with `python -m pytest tests/<file>`
- Run the linters with `pre-commit run --all-files`, and the type check with `pre-commit run --all-files --hook-stage manual mypy`
- Include a test for each change in behavior. A test for a bug fix must fail on an assertion without the fix

## Pull Requests

- Address a need that a person pointed out.
  Link the issue or discussion where a person reported the problem or asked for the change.
  A defect that only an agent found does not count
- Work under human supervision: a person directs the agent, reads the whole diff and runs the change.
  Keep the pull request a draft until that person has done all three.
  Maintainers may close unreviewed drafts that are older than one week
- Prove the manual test with a screenshot or a recording under "Manual testing":
  the command that was run and its output, or the converted document (HTML in a browser, PDF) before and after the change.
  Attach the files in the GitHub web interface, or ask the person to attach them, and do not commit them.
  Keep the pull request a draft until the files are attached
- Run the model at the highest effort (reasoning) level that it offers.
  In the "AI usage" section, name every tool and model used, with its effort level
- Follow `.github/pull_request_template.md`: keep every heading in its order, and write `None` under a heading that does not apply.
  Write short, plain text for a human reader.
  Do not state that tests or lint pass, because CI reports them
- Maintainers are permitted to skip sections of the PR template, and any of the rules herein.
