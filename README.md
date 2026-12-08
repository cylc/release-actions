# release-actions

GitHub Actions for automating releases

## Usage

Use the repository + path to the action subdirectory in the workflow.

As an example - in a workflow's `jobs.<job_id>.steps` section:
```yaml
- name: Create & checkout PR branch
  uses: cylc/release-actions/stage-1/checkout-pr-branch@v2
```

Some actions require inputs or env variables, e.g.
```yaml
- name: Comment on the release PR with the results & next steps
  uses: cylc/release-actions/stage-2/comment-on-pr@v2
  with:
    release-url: ${{ steps.create-release.outputs.html_url }}
  env:
    GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

See the `action.yml` file for what is required for a particular action.

## Contributing

Open pull requests against the branch for the version you are adding a feature/bugfix/etc to.

At time of writing, we have `v1` and `v2` branches. Branches should always point at the latest release that maintains backwards compatibility with the given version number (when I say "release", I mean commit, really, as we're not using tags to mark releases).

When a breaking change is introduced, we should create a new `vN` branch and make it the default branch (might also be a good idea to add a `vN.0.0` tag just to mark the start point).

Info on "composite run step" actions:
- https://docs.github.com/en/actions/creating-actions/creating-a-composite-run-steps-action
- https://docs.github.com/en/actions/creating-actions/metadata-syntax-for-github-actions#runs-for-composite-run-steps-actions
