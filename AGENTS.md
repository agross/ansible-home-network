# Ansible Home Network

This is a collection of Ansible roles used to provision machines and services
running in my networks at the `home` and `OGD` sites.

## Project Setup

Run `bootstrap` after checkout or when `requirements.yml` changes.

## Commit messages

Prefix role-specific commit subjects with the role name followed by a colon,
e.g., `hermes-agent: skip repeated Renovate holds when review evidence is unchanged`.
Use plain descriptive subjects without Conventional Commits type prefixes such
as `feat:` or `fix:`.

## Verification

For changes to Python code or Ansible templates covered by the Python suite,
run `python3 -m unittest discover --start-directory tests` from the repository
root. Use the Python environment that runs Ansible and has `bcrypt` and `PyYAML`
installed. Record the command and result in the handoff.

## Ansible

* Use fully-qualified modules, e.g., `ansible.builtin.file` instead of `file`.
* Use fully-qualified filters, e.g., `ansible.builtin.mandatory` instead of `mandatory`
* Jinja-builtins can be used in short form, e.g., `map`.
* End prose comments with a dot (`.`). Preserve machine-readable directives
  such as `# renovate:` and `# noqa`.
* Put `when` before the module name.
* Put the following keys after the module:
  * `loop`,
  * then `vars`,
  * then `register`,
  * then `failed_when`.
* NEVER run `ansible-playbook` against hosts. You can use it to syntax-check,
  but NOTHING else.
* Do not use `---` at the beginning of YAML files.

## Agent skills

### Renovate reviews

Before reviewing, commenting on, or editing a Renovate dependency PR, read
`docs/agents/renovate-review.md`.

### Issue tracker

Work is tracked in GitHub Issues. Before creating, claiming, updating, or
closing work, read `docs/agents/issue-tracker.md`.

### Domain docs

This repository uses a single-context layout. Before exploring domain
behavior or changing domain vocabulary, read `docs/agents/domain.md`.
