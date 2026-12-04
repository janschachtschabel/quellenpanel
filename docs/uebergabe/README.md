# Übergabepaket Quellenpanel (Version 1.1.0)

Checkliste nach dem Diensteleitfaden, Kapitel 6. Kurzfassung als Dienste-Steckbrief:
[dienste-steckbrief.md](dienste-steckbrief.md). Jeder Punkt verweist auf die Stelle, die ihn
beantwortet. Offen sind die Vertretung der Ansprechperson und wer Updates anstößt. Zwei Schritte
liegen beim Betrieb (Spalte „Stand“: **Schritt für den Betrieb**).

| Punkt | Stand | Wo |
|---|---|---|
| Repo und CI | erfüllt: Übergabe-Repo [GitLab `wlo-quellenliste`, Branch `newrelease`](https://scm.edu-sharing.com/edu-sharing/projects/wlo/wlo-quellenliste/-/tree/newrelease), eine Kopie des Entwicklungs-Repos GitHub `janschachtschabel/quellenpanel` (Herkunft in `GITHUB_STAND.md`). GitHub-CI prüft Lint, Tests, Design-Regeln, `pip-audit`/`npm audit`, `helm lint --strict`, `kubeconform`, Versionsgleichheit. Sie baut bei jedem Push auf main das Image `ghcr.io/janschachtschabel/quellenpanel:main` (dazu `sha-…`), das die Server-Compose bei jedem Bereitstellen zieht, und bei einem Tag `v1.0.0` die Images `1.0.0` und `1.0` für GitHub und Docker Hub (kein `latest`). Ein Release-Workflow (von Hand, nur auf main) setzt Tag und GitHub-Release aus dem Changelog. Die GitLab-Pipeline folgt den Deployment-Vorgaben der IT (Anhang B): je Branch das Image `docker.edu-sharing.com/projects/wlo/quellenpanel:<branch-slug>` und das Chart `0.0.0-<slug>`, je Tag `vX.Y.Z` das Image `X.Y.Z` und das Chart `X.Y.Z` (Helm-Repository über `HELM_REGISTRY`); diese Registry ist der Standard im Chart (Tag = `appVersion`). Wer Docker Hub nutzt, setzt `global.image.registry`/`repository`. Optional startet ein Push auf `K8S_STAGING_BRANCH` die Staging-Pods per delete-pod neu (nur mit `K8S_STAGING_AGENT` und `K8S_STAGING_NAMESPACE`). GitLab prüft vor dem Bauen Lint, Tests, Audits, die Versionsgleichheit, bei Tags Tag = `v` + Version, `helm lint --strict` ohne eigene Values und je Rolle; `kubeconform` und `promtool` laufen nur in der GitHub-CI. Workflows mit Lese-Token (`permissions: contents: read`); Dependabot schlägt wöchentlich Updates für pip, npm, Actions und Basis-Images vor. | [ci.yml](../../.github/workflows/ci.yml), [docker-publish.yml](../../.github/workflows/docker-publish.yml), [.gitlab-ci.yml](../../.gitlab-ci.yml) |
| OpenAPI, Anzeigename, Beschreibung | erfüllt: `/openapi.json` je Instanz, nur Pfade der eigenen Rolle. Jeder Parameter hat eine Beschreibung; die öffentlichen Leserouten haben Beispielantworten und ihre Fehlerantworten in der einen Fehlerform (Test prüft die Schlüssel gegen echte Antworten). Anzeigename „Quellenpanel“, Beschreibung = `info.description` (Kurzbeschreibung im Steckbrief). | [steckbrief.md](steckbrief.md) |
| Ports (öffentlich / intern) | erfüllt: 8080 öffentlich (API, Oberfläche, Widgets; Service-Port `http-api`), 9090 nur im Cluster (`/health`, `/ready`, `/metrics`, Exporte des Teams; Service-Port `http-management`, nie hinter dem Ingress). | [betrieb.md](../betrieb.md#ports-und-probes) |
| Probes und sauberes Beenden | erfüllt: Liveness und Startup `9090/health`, Readiness `8080/api/health`, fragt keinen anderen Dienst: Team immer bereit (bleibt beim Datenaufbau erreichbar, Datenrouten 503 mit `Retry-After`), Partner/Öffentlich bereit, sobald ihr eigener Export geladen ist (ein Rolling Update bei ausgefallenem Team behält die alten Pods mit dem letzten Stand). `/ready` prüft Daten und Quelle (höchstens alle 30 s) nur fürs Monitoring. Beenden: `preStop` 5 s, dann 20 s für laufende Anfragen, `terminationGracePeriodSeconds` 30. | [betrieb.md](../betrieb.md#ports-und-probes) |
| Fehlerklassen | erfüllt: eine Fehlerform `{error, message, status, trace_id}`. Wiederholbar mit `Retry-After` und `retryAfter`: 503 ohne Daten, 429 (eigene Drossel und die des Repositorys), 502 bei Netz- oder 5xx-Fehlern des Repositorys. Nicht wiederholbar ohne Hinweis: 4xx des Repositorys als 502. Falsches Passwort ist 403 (siehe Abweichungen). | [steckbrief.md](steckbrief.md) |
| Team-Bereich schützen | **Schritt für den Betrieb:** Standard ist eine Instanz für alle Stufen (Jans Entscheidung vom 27.11.2026); Stufe 1 und 2 schützen dort Passwörter mit Fehlversuchsbremse, die Schreibrouten liegen nur in Stufe 2. Wer den Team-Bereich zusätzlich abschirmen will, betreibt die getrennten Instanzen (`values-partner.yaml`, `values-public.yaml`) und legt den Ingress der Team-Instanz hinter VPN/SSO (z. B. oauth2-proxy-Annotation) oder lässt ihn aus; ein zweiter, geschützter Host derselben Instanz geht mit dem einen Ingress des Charts nicht. `networkPolicy.enabled` (oder global) begrenzt Port 9090 auf Monitoring und die getrennten Instanzen; die NetworkPolicy setzt ein CNI voraus, das sie durchsetzt. | [values-team.yaml](../../deploy/helm/quellenpanel/values-team.yaml), [betrieb.md](../betrieb.md#rollen-und-zustand) |
| Header, Content-Types, Antwortzeiten, Job-Endpunkte | erfüllt: Anfrage-Header nur `x-tier1-password` (Stufe 1) und `x-team-password` (Team-Login), sonst das Cookie `qe_session`; B3-Header werden gelesen. Hinter der b-api wird das Delegations-Token in `Authorization` nur erkannt (keine eigene Anmeldung dort), nie geprüft, gespeichert oder weitergegeben. Antworten JSON, dazu CSV (`/api/export.csv`, `/api/protokoll.csv`, `/api/team/korrekturen.csv`) und Markdown (`/api/protokoll.md`); Uploads als `multipart/form-data` bis 5 MB. Job: `POST /jobs/refresh`, Status `GET /jobs/latest`. Laufzeiten je Endpunkt im Steckbrief. | [steckbrief.md](steckbrief.md#funktionen-laufzeit-je-endpunkt), [widgets.md](../widgets.md) |
| b-api bzw. Auth-Konzept | Läuft ohne b-api; die Endpunkte können optional hinter dem Dienste-Proxy liegen, der Dienst erkennt das je Anfrage. Passwörter je Zugangsstufe (fail-closed), Standard eine Instanz für alle Stufen, getrennte Instanzen je Stufe optional, signierte Team-Sitzung (HMAC, `QE_SESSION_SECRET`), bei getrennten Instanzen interne Daten nie auf Partner oder Öffentlich. | [betrieb.md](../betrieb.md#betrieb-mit-und-ohne-b-api), [steckbrief.md](steckbrief.md) |
| Prometheus, Metriken, Alarmregeln | erfüllt: `/metrics` auf 9090, Anfrage-, Rebuild-, Datenalter- und Export-Metriken; ServiceMonitor und PrometheusRule im Chart (Schalter `global.metrics.*`, Regeln unter `config.metrics.rules.<regel>` mit `enabled`, `for`, `labels`, auf den Namespace begrenzt), mit `promtool` getestet. | [betrieb.md](../betrieb.md#metriken-metrics-prometheus) |
| Log-Format, Dienst-ID, Trace-Header | erfüllt: JSON je Zeile auf stdout, `service: quellenpanel`, eine Zeile je Anfrage mit Routenvorlage und begrenzter Methode (unbekannte als `OTHER`, auch in den Metriken), Suchbegriffe nur als HMAC-Pseudonym mit Schlüssel je Prozess, B3 gelesen und weitergegeben, `x-client-trace-id`. OpenTelemetry (Soll) nicht eingebaut, siehe Abweichungen. | [betrieb.md](../betrieb.md#logs-und-tracing) |
| Zustand, Skalierung, Architektur | erfüllt: Team 1 Pod mit RWO-Volume (`Recreate`), Partner und Öffentlich zustandslos und skalierbar. Architektur siehe unten. | [betrieb.md](../betrieb.md#rollen-und-zustand) |
| Ressourcen gemessen | erfüllt: Leerlauf, warm, Spitze je Rolle; Empfehlung mit Puffer in den Helm-Values. Team-Limit mit mehr Reserve, bis der Live-Abruf im Cluster gemessen ist. | [messung.md](../messung.md) |
| Datenbank, große Daten | erfüllt: keine Datenbank. Daten nicht im Image; das Team baut sie im Volume `/data` (2 Gi) auf, optional aus Startdaten unter `QE_SEED_URL`. Heute 5,8 MB Startdaten und 18 MB Exporte. | [betrieb.md](../betrieb.md#erststart-seed-daten-updates), [datenaufbereitung.md](../datenaufbereitung.md) |
| Updates der Daten | erfüllt: nächtlich im Team-Pod (`QE_AUTO_REFRESH_HOUR`), kein CronJob (RWO-Volume); Alarm bei Daten älter als 26 h. | [steckbrief.md](steckbrief.md), [betrieb.md](../betrieb.md#erststart-seed-daten-updates) |
| Env, Helm-Values, Secrets, Dockerfile, Compose | erfüllt: Env-Tabelle mit Secrets in `betrieb.md`; Chart nach den Deployment-Vorgaben der IT (Common Lib, Values wie die b-api, ohne eigene Values installierbar, jeder Wert mit `## @param`), dazu `values-team.yaml`, `values-partner.yaml`, `values-public.yaml`; Secrets nur per Name (`config.existingSecret` mit `QE_TEAM_PASSWORD`, `QE_SESSION_SECRET`, `QE_TIER1_PASSWORD`); Dockerfile und Compose als Referenz. | [betrieb.md](../betrieb.md#secrets-und-umgebung), [Chart](../../deploy/helm/quellenpanel/README.md), [Compose](../../deploy/README.md), [Dockerfile](../../Dockerfile) |
| Netzpartner (NetworkPolicy) | erfüllt: im Chart ohne Vorgabe aus (`global.cluster.networkPolicy.enabled` bzw. `networkPolicy.enabled`). Eingehend über die Common Lib: 8080 von `networkPolicy.clients` (`bildungs-api`) und mit Ingress vom Ingress-Controller, 9090 vom Monitoring und beim Team von den getrennten Instanzen (`networkPolicy.exportClients`). Ausgehend als eigene Policy `<name>-egress` (die Lib kann nur eingehend): DNS (53) und HTTPS (443): Team → Repository, `vocabs.openeduhub.de` und `QE_SEED_URL`; Partner und Öffentlich → Repository und zusätzlich Team:9090. Von T6 zu bestätigen: Namespaces von Ingress-Controller und Monitoring (Annahme: Lib-Werte `ingress-nginx`, `cattle-monitoring-system`). | [Chart](../../deploy/helm/quellenpanel/README.md) |
| Deployment-Vorgaben der IT (02.12.2026) | erfüllt bis auf die begründeten Abweichungen unten: Image-Tag = Branch-Slug bzw. Version, `pullPolicy: Always`, Common Lib als Abhängigkeit, Values wie die b-api, ohne eigene Values ausrollbar, `ClusterIP`, Ingress aus, NetworkPolicy aus der Lib, Metriken unter `global.metrics`, delete-pod für Staging. Geprüft: `helm lint --strict` und `helm template` ohne Values und mit allen Schaltern (Ingress, NetworkPolicy, ServiceMonitor, PrometheusRule entstehen); das Pod-Muster trifft nur die eigenen Pods (Test). | [Chart](../../deploy/helm/quellenpanel/README.md), [.gitlab-ci.yml](../../.gitlab-ci.yml) |
| Kosten je Funktion | erfüllt: nur Betriebskosten (kein Modell, keine kostenpflichtigen Drittdienste). Laufzeit je Funktion im Steckbrief. | [steckbrief.md](steckbrief.md) |
| Kompatibilitätsmatrix | erfüllt: Zeile `quellenpanel`. | [kompatibilitaet.md](kompatibilitaet.md) |
| Changelog | erfüllt: je Release mit Hinweisen für den Betrieb. | [CHANGELOG.md](../../CHANGELOG.md) |
| Ansprechperson und Vertretung | Ansprechperson Jan Schachtschabel; Vertretung offen. | [steckbrief.md](steckbrief.md) |
| Wer Updates anstößt | offen: vor der Übergabe festzulegen (siehe Wartung). | diese Seite |

## Abweichungen mit Begründung

- **Falsches Passwort = 403, nicht 401.** Der Dienst kennt keine Anmeldung über `WWW-Authenticate`;
  Passwörter kommen als eigener Header. 401 würde Browser und Bibliotheken zu einer Basic-Auth-Abfrage
  verleiten. 403 heißt hier: Dieser Aufruf hat die Stufe nicht.
- **Kein OpenTelemetry (Soll).** Spans und B3 laufen über eigene Middleware (`obs.py`): Trace-IDs
  kommen in jede Logzeile und in die ausgehenden Aufrufe ans Repository. Ein Span-Export braucht ein
  OTLP-Ziel im Cluster, das es heute nicht gibt; sobald es eines gibt, ist die Instrumentierung ein
  eigener Schritt (FastAPI und `requests`, Propagator B3).
- **Job-ID beim Datenaufbau.** Es läuft höchstens ein Aufbau zugleich; `POST /jobs/refresh` antwortet
  `{"status": "started"}` (oder `running`, wenn schon einer läuft), `GET /jobs/latest` zeigt den
  einen laufenden oder letzten Lauf. Eine ID je Lauf bringt bei
  genau einem Lauf nichts.
- **Ausgehende NetworkPolicy zusätzlich zur Common Lib.** Die Lib rendert nur eingehende Regeln
  (offener IT-Punkt 5), der Leitfaden verlangt auch ausgehende. Das Chart legt deshalb eine eigene
  Policy `<name>-egress` an, mit demselben Schalter; `networkPolicy.egress.enabled: false` schaltet sie ab.
- **Registry-Pfad `projects/wlo` statt `community`** (offener IT-Punkt 11): Die Images liegen seit
  1.0.0 unter `docker.edu-sharing.com/projects/wlo/quellenpanel`; `global.image.repository` ändert das.
- **uid 10001 statt 1000** (`securityContext.runAsUser`, `podSecurityContext.fsGroup`): So heißt der
  Nutzer im Image; die restlichen Werte entsprechen dem Muster (`drop: [ALL]`, keine Rechteausweitung,
  dazu nur lesendes Dateisystem und seccomp `RuntimeDefault`).
- **Readiness auf `/api/health` statt `/health` am API-Port.** `/api/health` beantwortet die
  Readiness ohne Abhängigkeiten auf dem öffentlichen Port; `/health` liegt wie im Muster am
  Management-Port (Liveness, Startup).
- **Pod-Muster für delete-pod `[0-9a-z]` statt `[0-9a-f]`.** Der `pod-template-hash` von Kubernetes
  enthält auch Nicht-Hex-Buchstaben (etwa `7c5ddbdf54`, aber auch `g`, `k`, `z`); das Muster
  `^quellenpanel-[0-9a-z]+-[0-9a-z]+$` trifft trotzdem nur die Pods der Standard-Instanz, nicht
  `quellenpanel-partner-…` (Test).
- **Ein Pod beim Team.** Mit dem RWO-Volume läuft das Team (auch die Standard-Instanz) mit genau
  einem Pod und `Recreate`; delete-pod und jedes Update bedeuten einen kurzen Ausfall (IT 7, „Grenzen“).
- **Keine statische Typprüfung (mypy) in der CI.** Die Absicherung tragen über 350 Backend- und
  120 Frontend-Tests; das Frontend ist TypeScript im Strict-Modus.

## Architektur in Kürze

```
                     Repository (edu-sharing, öffentliche REST-API)
                        ▲  Live-Abruf nachts, Beispielinhalte, Vorschaubilder
                        │
  Ingress / b-api ── quellenpanel :8080 (alle Stufen, 1 und 2 mit Passwort) ── /data (RWO)
                        │ :9090 /health /ready /metrics, /internal/exports/stufe0|1.json (ETag)
                ┌───────┴────────┐   optional, getrennte Instanzen
   quellenpanel-partner :8080   quellenpanel-public :8080
      (Stufe 1, Passwort)        (Stufe 0, Widgets)
```

Standard (Compose und Helm): eine Instanz `quellenpanel` in der Rolle team. Sie baut die Daten, liefert
alle Stufen über einen Port und schreibt je Stufe einen Export. Optional holen getrennte Instanzen
(`values-partner.yaml`, `values-public.yaml`, in Compose `SEPARATE_INSTANCES=1`) nur ihren Export,
halten ihn im Speicher und behalten bei Fehlern den letzten gültigen Stand.

## Offene Punkte mit der IT (Annahmen bis zur Klärung)

Nummern wie in den Deployment-Vorgaben der IT, Kapitel 8.

| Nr. | Frage | Annahme im Chart |
|---|---|---|
| 3, 4 | Namespace und Aufrufer | gleicher Namespace wie die b-api; `networkPolicy.clients: [bildungs-api]`, andere Namespaces per `networkPolicy.extraIngress` |
| 5 | Egress-Regeln | eigene Policy `<name>-egress`, abschaltbar (siehe Abweichungen) |
| 6 | Namespaces von Ingress und Monitoring | Lib-Werte `ingress-nginx`, `cattle-monitoring-system` |
| 7, 8 | delete-pod: Eingaben, Agent, Namespace, Auslöser | CI/CD-Variablen `K8S_STAGING_AGENT`, `K8S_STAGING_NAMESPACE`, `K8S_STAGING_BRANCH` (Standard `main`); ohne sie kein Autodeployment. Annahme: die Komponente nimmt Variablen als Eingaben an (wie `deploy-k8s-custom` der b-api); nicht geprüft, weil die Komponente für uns nicht lesbar ist |
| 9, 10 | Chart-Version der Branches, Ablage | `0.0.0-<slug>`, Helm-Repository über `HELM_REGISTRY` |
| 11 | Registry-Pfad | `projects/wlo` (bisheriger Pfad) |
| 12 | Pflicht-Alarme | `rebuildStale`, `noData`, `exportFetchFailing`, `high5xx` |
| 13 | Secrets | nur per Name (`config.existingSecret`) |
| 14 | Chart-Ordner | `deploy/helm/quellenpanel` |

Ingress: Für die öffentliche Quellenliste und die Widgets braucht der Dienst im Browser einen eigenen
Host (`ingress.enabled`, `ingress.hosts`); die API-Aufrufe über die b-api brauchen ihn nicht.

## Wartung

- **Wer Updates anstößt:** vor der Übergabe festzulegen (Abhängigkeiten, Sicherheitspatches,
  Basis-Images per Digest). Dependabot (`.github/dependabot.yml`) öffnet wöchentlich Pull-Requests
  für pip, npm, GitHub Actions und die Basis-Images; jemand muss sie prüfen und mergen. `pip-audit`
  und `npm audit` laufen in der CI bei jedem Push.
- **Release:** Version in `backend/pyproject.toml`, `frontend/package.json` und im Chart gleich
  halten (Test), Changelog ergänzen, dann in GitHub unter Actions den Workflow „Release“ auf `main` starten: Er setzt den Tag `v<version>`, legt das Release mit dem Changelog-Abschnitt an und stößt den Image-Bau an.
- **Andere Repositorys:** neues Profil unter `profiles/<name>/`, Auswahl mit `QE_PROFILE`.
