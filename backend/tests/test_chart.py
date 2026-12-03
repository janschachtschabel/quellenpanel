"""Static checks of the Helm chart (no helm binary needed; CI renders it with helm, kubeconform, promtool).

Follows the Diensteleitfaden and its "Deployment-Vorgaben der IT" (02.12.2026): common lib, b-api value
layout, installable without values, branch tag + pullPolicy Always, ClusterIP, ingress off, metrics under
global.metrics / config.metrics.rules.
"""
import json
import re
from pathlib import Path

import yaml

import config

ROOT = Path(__file__).resolve().parents[2]
CHART = ROOT / "deploy" / "helm" / "quellenpanel"
T = CHART / "templates"


def _values(name: str = "values.yaml") -> dict:
    return yaml.safe_load((CHART / name).read_text(encoding="utf-8"))


def _tpl(name: str) -> str:
    return (T / name).read_text(encoding="utf-8")


def test_chart_identity_and_version():
    chart = yaml.safe_load((CHART / "Chart.yaml").read_text(encoding="utf-8"))
    assert chart["name"] == "quellenpanel"
    assert chart["version"] == chart["appVersion"] == config.VERSION
    pkg = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    assert pkg["version"] == config.VERSION


def test_chart_depends_on_common_lib():
    chart = yaml.safe_load((CHART / "Chart.yaml").read_text(encoding="utf-8"))
    assert chart["dependencies"] == [{"name": "edu_sharing-community-common-lib",
                                      "repository": "https://artifacts.edu-sharing.com/repository/helm/",
                                      "version": "1.x.x"}]
    # The lib is fetched by `helm dependency update`, never committed.
    assert "deploy/helm/quellenpanel/charts/" in (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert not (T / "_helpers.tpl").exists()
    for name in ("deployment.yaml", "service.yaml", "configmap-env.yaml", "ingress.yaml"):
        assert "edusharing_common_lib.names.name" in _tpl(name), name


def _params(text: str) -> set[str]:
    return set(re.findall(r"^\s*## @param ([\w.\-/]+)", text, re.M))


def _leaves(d: dict, prefix: str = ""):
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict) and v and not key.endswith(("labels", "annotations")) and key not in (
                "podSecurityContext", "securityContext", "startupProbe", "livenessProbe", "readinessProbe",
                "resources", "ingress.annotations"):
            yield from _leaves(v, key + ".")
        else:
            yield key


def test_every_value_documented():
    text = (CHART / "values.yaml").read_text(encoding="utf-8")
    params = _params(text)
    missing = [k for k in _leaves(_values()) if k not in params]
    assert not missing, missing


def test_installs_without_values():
    """IT 3: helm install <name> <chart> without -f/--set: no required/fail, no placeholder hosts, no secret."""
    for f in T.glob("*"):
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"\b(required|fail)\b", text), f.name
    v = _values()
    assert v["ingress"]["enabled"] is False and v["ingress"]["hosts"] == []
    assert v["networkPolicy"]["enabled"] is None and v["global"]["cluster"]["networkPolicy"]["enabled"] is False
    assert v["global"]["metrics"]["rules"]["enabled"] is False
    assert v["global"]["metrics"]["servicemonitor"]["enabled"] is False
    assert v["config"]["existingSecret"] == ""
    # Default = ONE instance for all tiers (Jan, 27.11.2026), like the Compose standard.
    assert v["config"]["role"] == "team" and v["nameOverride"] == "quellenpanel"


def test_image_branch_tag_and_pull_policy():
    v = _values()
    assert v["global"]["image"]["pullPolicy"] == "Always"
    assert v["image"]["tag"] == "" and v["image"]["name"] == "quellenpanel"
    assert v["global"]["image"]["registry"] == "docker.edu-sharing.com"
    dep = _tpl("deployment.yaml")
    assert '{{ include "edusharing_common_lib.images.image" . }}{{ .Values.image.name }}:' in dep
    assert ".Values.image.tag | default .Chart.AppVersion" in dep
    assert "imagePullPolicy: {{ .Values.global.image.pullPolicy }}" in dep


def test_values_follow_it_layout():
    v = _values()
    g = v["global"]
    for path in ("annotations", "cluster.cert.annotations", "cluster.ingress.ingressClassName", "cluster.istio.enabled",
                 "cluster.networkPolicy.strict", "cluster.networkPolicy.extraIngress", "cluster.pdb.enabled",
                 "cluster.storage.data.spec", "debug", "image.pullSecrets", "image.repository",
                 "metrics.scrape.interval", "metrics.scrape.timeout", "security"):
        node = g
        for part in path.split("."):
            assert part in node, f"global.{path}"
            node = node[part]
    assert v["service"]["port"] == {"api": {"internal": 8080, "external": 8080}, "management": 9090}
    assert v["networkPolicy"]["clients"] == ["bildungs-api"] and v["networkPolicy"]["extraIngress"] == []
    for key in ("nodeAffinity", "tolerations", "podAnnotations", "podSecurityContext", "securityContext",
                "terminationGracePeriod", "startupProbe", "livenessProbe", "readinessProbe", "resources", "replicaCount"):
        assert key in v, key
    sc = v["securityContext"]
    assert sc["readOnlyRootFilesystem"] is True and sc["allowPrivilegeEscalation"] is False
    assert sc["capabilities"]["drop"] == ["ALL"] and sc["runAsNonRoot"] is True


def test_config_has_all_env_values():
    cfg = _values()["config"]
    for key in ("role", "profile", "existingSecret", "logLevel", "logFormat", "exportSource", "exportPollMinutes",
                "seedUrl", "autoRefreshHour", "allowedOrigins", "frameAncestors", "thumbCacheMB", "trustProxy",
                "repoUrl", "searchUrl", "extraEnv"):
        assert key in cfg, key
    cm = _tpl("configmap-env.yaml")
    for env in ("QE_ROLE", "QE_PROFILE", "LOG_LEVEL", "LOG_FORMAT", "TRUST_PROXY", "QE_FRAME_ANCESTORS",
                "QE_THUMB_CACHE_MB", "QE_SEED_URL", "QE_AUTO_REFRESH_HOUR", "QE_EXPORT_SOURCE", "QE_REPO_URL"):
        assert env in cm, env
    assert "global.debug" in cm


def test_secrets_only_by_name():
    """IT 3 (Soll) / Leitfaden 4: secrets only by name, never as values; no secret required."""
    cfg = _values()["config"]
    assert not {"teamPassword", "tier1Password", "sessionSecret"} & set(cfg)
    assert not (T / "secret-env.yaml").exists()
    dep = _tpl("deployment.yaml")
    assert re.search(r"with \.Values\.config\.existingSecret \}\}\s*\n\s*- secretRef:", dep)
    assert "checksum/configmap-env" in dep


def test_role_values_files():
    names = {"team": None, "partner": "quellenpanel-partner", "public": "quellenpanel-public"}
    for role, name in names.items():
        v = _values(f"values-{role}.yaml")
        assert v["config"]["role"] == role
        assert v.get("nameOverride") == name, role
        # environment-dependent parts stay off/global in the role files too
        assert "networkPolicy" not in v or "enabled" not in v["networkPolicy"], role
        assert not v.get("ingress", {}).get("hosts"), role
    for role in ("partner", "public"):
        assert _values(f"values-{role}.yaml")["config"]["exportSource"].startswith("http://quellenpanel:9090/")


def test_templates_hardened_and_two_ports():
    dep = _tpl("deployment.yaml")
    assert "securityContext: {{ toYaml .Values.securityContext | nindent 10 }}" in dep
    assert "containerPort: {{ .Values.service.port.api.internal }}" in dep
    assert "containerPort: {{ .Values.service.port.management }}" in dep
    assert re.search(r'eq \.Values\.config\.role "team".*?Recreate', dep, re.S)
    for probe in ("livenessProbe", "startupProbe"):
        assert re.search(probe + r":\s*\n\s*httpGet: \{path: /health, port: management\}", dep), probe
    assert "merge (deepCopy .Values.podSecurityContext) .Values.global.security" in dep
    for name in ("pvc.yaml", "networkpolicy.yaml", "networkpolicy-egress.yaml", "servicemonitor.yaml",
                 "prometheusrule.yaml"):
        assert (T / name).is_file(), name


def test_service_clusterip_fixed():
    svc = _tpl("service.yaml")
    assert "type: ClusterIP" in svc and ".Values.service.type" not in svc
    assert "targetPort: api" in svc and "targetPort: management" in svc
    assert "name: http-api" in svc and "name: http-management" in svc


def test_ingress_off_api_port_only_not_with_istio():
    ing = _tpl("ingress.yaml")
    assert "if and .Values.ingress.enabled .Values.ingress.hosts (not .Values.global.cluster.istio.enabled)" in ing
    assert "number: {{ $.Values.service.port.api.external }}" in ing
    assert "management" not in ing
    assert "merge (deepCopy .Values.ingress.annotations) .Values.global.cluster.cert.annotations" in ing


def test_readiness_has_no_dependencies_and_checks_public_listener():
    # Leitfaden: readiness without dependencies (never /ready), on the public port.
    dep = _tpl("deployment.yaml")
    assert re.search(r"readinessProbe:\s*\n\s*httpGet: \{path: /api/health, port: api\}", dep)
    assert "/ready" not in dep


def test_clean_shutdown_prestop_and_grace():
    import serve
    dep = _tpl("deployment.yaml")
    v = _values()
    assert "preStop" in dep and "preStopSleepSeconds" in dep
    assert v["terminationGracePeriod"] > v["preStopSleepSeconds"] + serve.GRACEFUL_SECONDS


def test_networkpolicy_uses_common_lib():
    np = _tpl("networkpolicy.yaml")
    assert 'include "edusharing_common_lib.networkpolicy"' in np
    assert '"clients"' in np and '"prometheus"' in np and '"ingress"' in np
    assert "exportClients" in np                         # team: partner/public fetch from the management port


def test_egress_policy_own_and_switchable():
    # The lib renders ingress only; the Leitfaden asks for egress too (IT open point 5).
    eg = _tpl("networkpolicy-egress.yaml")
    assert 'include "edusharing_common_lib.networkpolicy.enabled" .' in eg
    assert ".Values.networkPolicy.egress.enabled" in eg
    assert "- Egress" in eg and "port: 53" in eg and "port: 443" in eg
    assert 'ne .Values.config.role "team"' in eg and "exportServer" in eg
    assert "networkPolicy.egress.extra" in eg
    v = _values()["networkPolicy"]["egress"]
    assert v["enabled"] is True and v["extra"] == [] and v["exportServer"] == "quellenpanel"


def test_metrics_gated_by_capabilities_and_global():
    for name, switch in (("servicemonitor.yaml", "global.metrics.servicemonitor.enabled"),
                         ("prometheusrule.yaml", "global.metrics.rules.enabled")):
        text = _tpl(name)
        assert '.Capabilities.APIVersions.Has "monitoring.coreos.com/v1"' in text, name
        assert switch in text, name
    sm = _tpl("servicemonitor.yaml")
    assert "port: http-management" in sm and ".Values.global.metrics.scrape.interval" in sm


def test_alert_rules_configurable_and_namespaced():
    rules = _tpl("prometheusrule.yaml")
    for alert, key in (("QuellenpanelRebuildStale", "rebuildStale"), ("QuellenpanelNoData", "noData"),
                       ("QuellenpanelExportFetchFailing", "exportFetchFailing"), ("QuellenpanelHigh5xx", "high5xx")):
        assert alert in rules and f".Values.config.metrics.rules.{key}" in rules, alert
    assert ".Release.Namespace" in rules and r'namespace=\"%s\"' in rules
    for alert in ("QuellenpanelNoData", "QuellenpanelRebuildStale"):
        assert alert in (CHART / "tests" / "rules.yaml").read_text(encoding="utf-8")
        assert alert in (CHART / "tests" / "rules-test.yaml").read_text(encoding="utf-8")


def test_pdb_never_on_the_single_team_pod():
    pdb = _tpl("poddisruptionbudget.yaml")
    assert '(ne .Values.config.role "team")' in pdb and "gt (int .Values.replicaCount) 1" in pdb


def test_pvc_uses_global_storage_spec():
    pvc = _tpl("pvc.yaml")
    assert "global.cluster.storage.data.spec" in pvc and "ReadWriteOnce" in pvc
    assert "helm.sh/resource-policy: keep" in pvc


def test_team_ingress_allows_uploads():
    """Uploads up to 5 MB (crawler table, import) must pass the team ingress."""
    size = _values("values-team.yaml")["ingress"]["annotations"]["nginx.ingress.kubernetes.io/proxy-body-size"]
    assert size.endswith("m") and int(size[:-1]) >= 6


def test_values_resources_match_messung():
    """Requests/limits per role are those in docs/messung.md (section Empfehlung); default = team."""
    text = (ROOT / "docs/messung.md").read_text(encoding="utf-8")
    teil = text.split("## Empfehlung", 1)[1]
    for rolle in ("team", "partner", "public"):
        v = _values(f"values-{rolle}.yaml")["resources"]
        zeile = re.search(rf"^\|\s*{rolle}\s*\|([^\n]+)$", teil, re.M)
        assert zeile, rolle
        zellen = [z.strip().strip("`") for z in zeile.group(1).split("|")[:4]]
        assert zellen == [str(v["requests"]["cpu"]), str(v["requests"]["memory"]),
                          str(v["limits"]["cpu"]), str(v["limits"]["memory"])], rolle
    assert _values()["resources"] == _values("values-team.yaml")["resources"]
