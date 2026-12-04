# Publishing

The `publish.yml` workflow builds and tests distributions from `main`, then publishes to the selected index using OpenID Connect trusted publishing. It creates a GitHub deployment in the corresponding `testpypi` or `pypi` environment when the job runs.

Before running it, register the GitHub repository as a trusted publisher with each index. Configure the owner as `Shubham-786`, repository as `ai-change-impact`, workflow filename as `publish.yml`, and the environment as `testpypi` or `pypi` respectively. TestPyPI is a separate service and account; create a pending publisher for `ai-change-impact-prototype` there if it does not exist. See [PyPI trusted publisher instructions](https://docs.pypi.org/trusted-publishers/).

Each version may be uploaded only once per index. Bump the version and commit it before publishing a new release. Select the target manually in GitHub Actions; publishing to TestPyPI does not publish to PyPI. Configure environment protection rules for `pypi` if approval is desired. Never put API tokens in this repository.

The Pages workflow deploys `docs/` to the `github-pages` environment. It is separate from package publishing.
