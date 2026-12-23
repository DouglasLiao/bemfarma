# Study configuration

Render without applying to a cluster:

```sh
kubectl kustomize deploy/kustomize/overlays/study
```

The base generates only a ConfigMap containing `TRANSITIONS_BACKEND=python`.
The backend validates the flag at startup (`backend/config/environment.py`) and refuses any other value,
but there is no Deployment that reads this ConfigMap and no Go implementation yet.
The `study` overlay inherits the default. Future overlays can override it through
`configMapGenerator` with `behavior: merge` after the corresponding adapter exists.

When creating the Deployment, reference `bemfarma-feature-flags` using
`envFrom.configMapRef`. Keep Kustomize's generated hash to propagate changes through rollouts.

The flag will select an implementation through the module's public contract.
Go requires a separate process and will not share the Python backend's transaction.
Transaction and activation constraints are documented in section 12 of the handoff.
