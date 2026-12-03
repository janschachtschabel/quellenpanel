# Helm chart `quellenpanel`

Built after the Diensteleitfaden and its "Deployment-Vorgaben der IT" (02.12.2026): the edu-sharing
common lib provides names, labels, image prefix and the ingress NetworkPolicy; the values follow the
b-api chart (first `global`, then local). Docker Compose stays the reference for a single host
([`deploy/README.md`](../../README.md)).

```bash
helm dependency update deploy/helm/quellenpanel     # fetches edu_sharing-community-common-lib 1.x.x

# Default: ONE instance for every tier (role team, data owner with volume). Runs without any values;
# tier 1 and 2 stay closed until a Secret with their passwords is named.
helm upgrade --install quellenpanel deploy/helm/quellenpanel --set config.existingSecret=quellenpanel-secrets

# Optional separate instances in the same namespace: they fetch their export from "quellenpanel".
helm upgrade --install quellenpanel-partner deploy/helm/quellenpanel \
  -f deploy/helm/quellenpanel/values-partner.yaml --set config.existingSecret=quellenpanel-partner-secrets
helm upgrade --install quellenpanel-public deploy/helm/quellenpanel -f deploy/helm/quellenpanel/values-public.yaml

# Test without ingress
kubectl -n <namespace> port-forward svc/quellenpanel 8080:8080
```

The Secret (only by name, never values in the chart) holds the keys `QE_TEAM_PASSWORD`,
`QE_TIER1_PASSWORD`, `QE_SESSION_SECRET`, each optional: without a password its tier stays closed
(fail-closed); without a session key the team keeps one on its volume.

## What the chart sets up

- **Names and image:** every object is called `nameOverride` (`quellenpanel`; separate instances
  `quellenpanel-partner`, `quellenpanel-public`). Image
  `global.image.registry/global.image.repository/image.name:image.tag`, with an empty `image.tag` the
  chart's `appVersion`: a release chart `X.Y.Z` pulls `:X.Y.Z`, a branch chart `0.0.0-<slug>` pulls
  `:<slug>`. `global.image.pullPolicy: Always`, so deleting the pods rolls out a new branch image.
- **One Service (`ClusterIP`), two ports:** `http-api` 8080 (API, web UI, widgets; behind the b-api
  or the ingress) and `http-management` 9090 (`/health`, `/ready`, `/metrics`, team only
  `/internal/exports/…`). The ingress (off by default, `ingress.hosts: []`) only routes to 8080 and is
  not rendered with `global.cluster.istio.enabled`.
- **Probes:** startup and liveness `GET /health` on management, readiness `GET /api/health` on the
  API port; it asks no other service. The team is always ready; partner/public once their own export
  is loaded. `/ready` (data and dependency check) is for monitoring only, never a probe.
- **Clean shutdown:** `preStop` pause (`preStopSleepSeconds`, 5 s), then 20 s for running requests,
  `terminationGracePeriod` 30 s.
- **Security:** `securityContext` restricted (uid 10001 = the image's app user, read-only root
  filesystem, no privilege escalation, all capabilities dropped, seccomp `RuntimeDefault`), merged
  with `global.security` into `podSecurityContext`. Writes go to `/tmp` (emptyDir) and `/data`.
- **Team (default):** `replicas: 1`, `strategy: Recreate`, PVC `quellenpanel-data` (ReadWriteOnce,
  `persistence.size` 2 Gi, kept on uninstall; `global.cluster.storage.data.spec` adds e.g.
  `storageClassName`). First start with an empty volume seeds from `config.seedUrl` or waits for the
  uploads in the team area; until then the data routes answer 503 with `Retry-After`.
- **Partner/public:** `replicaCount` pods, export from `config.exportSource` (default
  `http://quellenpanel:9090/…`); they keep serving the last valid export if the team is down.
- **`config.trustProxy`** (default on): client IP for the rate limits = rightmost `X-Forwarded-For`
  entry. Keep it only behind an ingress that overwrites the header (ingress-nginx default).
- **NetworkPolicy** (off; `global.cluster.networkPolicy.enabled` or `networkPolicy.enabled`):
  incoming via the common lib: API port from `networkPolicy.clients` (`bildungs-api`) and, with an
  ingress, from the ingress controller; management port from Prometheus and, on the team, from
  `networkPolicy.exportClients` (the separate instances). Namespaces of ingress controller and
  Prometheus are the lib's (`ingress-nginx`, `cattle-monitoring-system`, override under
  `global.cluster.networkPolicy.*`). The lib renders ingress rules only, so the chart adds its own
  `<name>-egress` (`networkPolicy.egress.enabled`): DNS, HTTPS 443 (repository,
  `vocabs.openeduhub.de`, seed URL) and, for partner/public, the team's management port; more via
  `networkPolicy.egress.extra`.
- **Monitoring** (off; only if the cluster knows `monitoring.coreos.com/v1`):
  `global.metrics.servicemonitor.enabled` (scrape `global.metrics.scrape.interval`/`timeout`, 60 s)
  and `global.metrics.rules.enabled` with the rules under `config.metrics.rules.<rule>` (`enabled`,
  `for`, `labels`), limited to the release namespace: `rebuildStale` (team data older than 26 h),
  `noData` (no data for 6 h), `exportFetchFailing` (partner/public: only failed fetches for 30 min),
  `high5xx` (more than 5 % 5xx over 10 min).
- **`global.debug`** sets the log level to DEBUG; `global.cluster.pdb.enabled` adds a
  PodDisruptionBudget (`minAvailable: 1`) only for partner/public with `replicaCount` > 1: on the
  single team pod it would block every node drain.
- **Ingress** is only rendered with at least one entry in `ingress.hosts`.

## Checks

```bash
helm dependency update deploy/helm/quellenpanel
helm lint --strict deploy/helm/quellenpanel
helm template t deploy/helm/quellenpanel | kubeconform -strict -ignore-missing-schemas
ALL="--api-versions monitoring.coreos.com/v1 --set global.cluster.networkPolicy.enabled=true \
  --set global.metrics.rules.enabled=true --set global.metrics.servicemonitor.enabled=true \
  --set ingress.enabled=true --set ingress.hosts[0]=quellenpanel.example.com"
helm template t deploy/helm/quellenpanel -n quellenpanel $ALL | kubeconform -strict -ignore-missing-schemas
promtool test rules deploy/helm/quellenpanel/tests/rules-test.yaml
```

Windows (Git Bash): put `MSYS_NO_PATHCONV=1` in front of `helm template` with path values.
`tests/rules.yaml` is a static rendering of `templates/prometheusrule.yaml` (namespace `quellenpanel`);
the CI compares both. Every value is documented with `## @param` in `values.yaml`.
