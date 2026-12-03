# Helm-Chart und GitLab-CI nach den Deployment-Vorgaben der IT – Umsetzungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Chart `deploy/helm/quellenpanel` und die `.gitlab-ci.yml` folgen den „Deployment-Vorgaben der IT“ (Stand 02.12.2026) des Übergabe-Leitfadens; Muss-Punkte des Leitfadens (Fassung 17.11.2026) bleiben erfüllt, Abweichungen stehen im Steckbrief.

**Architecture:** Das Chart bekommt die edu-sharing Common Lib (`edu_sharing-community-common-lib` 1.x.x) als Abhängigkeit und nutzt deren Helper für Namen, Labels, Image-Präfix und NetworkPolicy. Die Values folgen dem b-api-Schema (erst `global`, dann lokal). Standard ohne eigene Values ist EINE Instanz (Rolle `team`, alle Stufen auf einem Port, Stufe 1/2 nur mit Passwort aus einem Secret), wie im Compose-Standard; `values-partner.yaml`/`values-public.yaml` bleiben als Option für getrennte Instanzen.

**Tech Stack:** Helm 3 (Library-Chart-Abhängigkeit), GitLab CI (delete-pod-Komponente), GitHub Actions, pytest (statische Chart-Tests).

**Spec:** Übergabe-Leitfaden Team 6 inkl. „Deployment-Vorgaben der IT“ (von Jan als message.md, 03.12.2026); früherer Abgleich `/mnt/project-files/quellenpanel/leitfaden-abgleich-2026-11-27.md`.

## Global Constraints

- Chart unter `deploy/helm/quellenpanel`, `version = appVersion = backend/pyproject.toml`.
- `Chart.yaml` dependency: `name: edu_sharing-community-common-lib`, `repository: https://artifacts.edu-sharing.com/repository/helm/`, `version: 1.x.x`.
- `helm install <name> <chart>` ohne `-f`/`--set`: kein `required`/`fail`, keine Platzhalter-Hosts, kein Secret als Voraussetzung; Ingress, Monitoring, NetworkPolicy, Autoscaling aus.
- `global.image.pullPolicy: Always`; `image.tag: ""` → `appVersion`; Image = `images.image` (Registry/Repository/) + `image.name`.
- `service.type` fest `ClusterIP`; Ports `service.port.api.internal/external` 8080, `service.port.management` 9090.
- `ingress.enabled: false`, `hosts: []`; Ingress nur auf den API-Port, nicht bei `global.cluster.istio.enabled`.
- NetworkPolicy über `edusharing_common_lib.networkpolicy`; `networkPolicy.enabled: null` (= global), `clients: [bildungs-api]`, `extraIngress: []`.
- Metriken: `global.metrics.{servicemonitor,rules}.enabled` (false), `global.metrics.scrape.{interval,timeout}` (60s); Regeln unter `config.metrics.rules.<regel>` mit `enabled`, `for`, `labels`; ServiceMonitor/PrometheusRule nur bei `.Capabilities.APIVersions.Has "monitoring.coreos.com/v1"`; Regeln auf `namespace="{{ .Release.Namespace }}"` begrenzt.
- Secrets nur per Name: `config.existingSecret: ""`.
- Annotation `checksum/configmap-env` am Pod; `merge` nur mit `deepCopy`.
- Jeder Wert mit `## @param <pfad> <Beschreibung>`.
- GitLab: Image je Branch `:$CI_COMMIT_REF_SLUG`, Release `:${CI_COMMIT_TAG#v}`; Chart Branch `0.0.0-<slug>`/appVersion `<slug>`, Release `X.Y.Z`; `workflow.auto_cancel.on_new_commit: interruptible`; Deploy nicht interruptible, erst nach grünen Tests.
- Hoster-Namen nie in Repo-Dokumenten. Docker Compose bleibt Referenz.

## Review Focus

- Partner/Öffentlich-Releases neben der Standard-Instanz im selben Namespace: Namen kollidieren nicht, Export-URL zeigt auf die Team-Instanz, NetworkPolicy lässt sie an Port 9090 der Team-Instanz.
- Branch-Chart `0.0.0-feature-x` ohne `image.tag` zieht `:feature-x` (appVersion) – nicht `:1.x.y`.
- Rollen-Wechsel per `--set config.role=public` ohne `exportSource`: rendert trotzdem (kein `required`), Default-URL zeigt auf die Team-Instanz.
- Pod-Muster für delete-pod trifft `quellenpanel-<hash>-<id>`, aber nicht `quellenpanel-partner-…`.
- Alle Schalter an (Ingress, NetworkPolicy, ServiceMonitor, PrometheusRule) mit `--api-versions monitoring.coreos.com/v1` rendert gültige Objekte (kubeconform).

---

### Task 1: Chart auf Common Lib und einheitliche Values umstellen

**Files:**
- Modify: `deploy/helm/quellenpanel/Chart.yaml`, `values.yaml`, `values-{team,partner,public}.yaml`, alle `templates/*`
- Delete: `templates/_helpers.tpl` (nur noch eigener Helper `quellenpanel.secretName`/Rollen-Helfer in `_quellenpanel.tpl`), `templates/secret-env.yaml`
- Create: `templates/networkpolicy-egress.yaml` (eigene Egress-Regeln, weil die Lib nur eingehend kann), `.helmignore`-Eintrag/`.gitignore` für `charts/`
- Test: `backend/tests/test_chart.py`

- [ ] Tests zuerst: `test_chart_depends_on_common_lib`, `test_defaults_install_without_values` (kein `required`/`fail` in templates, `ingress.enabled is False`, `hosts == []`, `config.role == "team"`, `global.image.pullPolicy == "Always"`, `image.tag == ""`), `test_values_follow_it_schema` (Schlüssel aus der IT-Tabelle vorhanden), `test_service_clusterip_fixed`, `test_networkpolicy_uses_common_lib`, `test_metrics_gated_by_capabilities_and_global`, `test_rules_configurable_and_namespaced`, `test_secrets_only_by_name` (keine `teamPassword`/`tier1Password`/`sessionSecret` in values, kein `secret-env.yaml`); bestehende Tests an neue Pfade anpassen.
- [ ] Tests laufen rot.
- [ ] Umsetzen.
- [ ] `pytest backend/tests/test_chart.py` grün; `helm lint --strict` + `helm template` ohne Values, je Rolle und mit allen Schaltern (lokal per Docker `alpine/helm` gegen die Lib); kubeconform.
- [ ] Commit.

### Task 2: Alarmregeln, promtool-Tests und GitHub-CI

**Files:** `deploy/helm/quellenpanel/tests/rules.yaml`, `tests/rules-test.yaml`, `.github/workflows/ci.yml`
- [ ] `tests/rules.yaml` auf Job `quellenpanel`/`quellenpanel-public` und `namespace="quellenpanel"` umstellen; promtool lokal grün.
- [ ] CI: `helm dependency update`, Lint ohne Values und je Rolle, Render mit allen Schaltern (`--api-versions monitoring.coreos.com/v1`), Regelabgleich.
- [ ] Commit.

### Task 3: GitLab-CI nach Anhang B

**Files:** `.gitlab-ci.yml`, `backend/tests/test_deploy_files.py`
- [ ] Tests zuerst: `test_gitlab_image_je_branch_und_release`, `test_gitlab_chart_versionen`, `test_gitlab_delete_pod_nur_mit_variablen` (include mit `rules`, Pod-Muster `^quellenpanel-[0-9a-z]+-[0-9a-z]+$`), `test_gitlab_auto_cancel_und_interruptible`, Helm-Prüfung mit `helm dependency update`.
- [ ] Umsetzen, Tests grün, YAML gültig.
- [ ] Commit.

### Task 4: Doku, Steckbrief, Kompatibilitätsmatrix, Changelog

**Files:** `deploy/helm/quellenpanel/README.md`, `docs/betrieb.md`, `docs/uebergabe/{README,steckbrief,kompatibilitaet,dienste-steckbrief}.md`, `deploy/README.md`, `CHANGELOG.md`
- [ ] Neue Values, Standard-Instanz, Abweichungen mit Begründung (Egress zusätzlich, Registry-Pfad `projects/wlo`, uid 10001, Readiness `/api/health`, Pod-Muster, 403 statt 401, kein OTel), offene IT-Punkte.
- [ ] Gesamte Testsuite; Abschlussreview mit Befundbehebung; Commit, Push, Draft-PR.
