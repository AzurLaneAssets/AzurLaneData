# Pipeline heartbeat

Last refreshed: 2026-12-04T15:48:03Z

GitHub silently disables all `schedule:` triggers in a public
repository after 60 days without a commit, which would stop the
nightly shard runs and every index rebuild. This file is rewritten
whenever `main` has gone 20 days without a commit, which resets
that timer. It carries no dataset content.

Re-enable a disabled workflow manually with:

```
gh workflow enable --repo AzurLaneAssets/AzurLaneData <workflow>
```
