# Accounts data files

- `common-passwords.txt.gz`: 20,000 common passwords (lowercased, deduplicated) created by Royce
  Williams (https://gist.github.com/roycewilliams/226886fd01572964e1431ac8afc999ce), copied from
  Django 6.1 (`django/contrib/auth/common-passwords.txt.gz`, BSD-3-Clause), which the backend used
  before ADR 0015. `accounts.policies.password_problems` rejects passwords found in it.
