# Dienste-Steckbrief Quellenpanel

Kompakt nach der Vorlage der Dienste-Steckbriefe. Ausführlich: [steckbrief.md](steckbrief.md),
Checkliste: [README.md](README.md).

| Stammdaten | |
|---|---|
| **Service** | Quellenpanel (Dienst-ID `quellenpanel`) |
| **Funktionalität** | Zeigt die Quellen des Repositorys (WLO): öffentliche Quellenliste mit Widgets, Steckbrief für Partner, internes Audit mit Korrekturen fürs Team |
| **Stabile Version** | `1.1.0` (Tag `v1.1.0`, GitHub-Release vom 04.12.2026; Änderungen danach unter „Unveröffentlicht“ im Changelog) |
| **Technischer Owner** | Jan Schachtschabel |
| **Jira** | `nicht vorhanden` |
| **Deployment Status** | `In Klärung` (Vorgängerversion läuft produktiv; der aktuelle Stand läuft im Testbetrieb per Docker Compose mit dem GitHub-Image `:main`, noch nicht im Cluster) |
| **Repository** | `vorhanden` ([GitLab, Branch `newrelease`](https://scm.edu-sharing.com/edu-sharing/projects/wlo/wlo-quellenliste/-/tree/newrelease); Kopie des Entwicklungs-Repos [GitHub](https://github.com/janschachtschabel/quellenpanel), Herkunft in `GITHUB_STAND.md`) |
| **OpenAPI Spec** | `vorhanden` (`GET /openapi.json`, je Instanz nur deren Pfade) |
| **Pipeline und Git-Tags** | `vorhanden` (Tags `v<version>`, Release-Workflow von Hand auf main; `.github/workflows/` und `.gitlab-ci.yml` im Repo; Images: `ghcr.io/janschachtschabel/quellenpanel` bei jedem Push auf main und jedem Release, Docker Hub bei Release-Tags; GitLab nach den Deployment-Vorgaben der IT: `docker.edu-sharing.com/projects/wlo/quellenpanel:<branch-slug>` je Branch, `:X.Y.Z` je Tag, Chart `0.0.0-<slug>` bzw. `X.Y.Z`) |
| **Endpunkte** | `vorhanden` (öffentlich: `/api/sources`, `/api/sources/{id}`, `/api/kennzahl`, `/api/stats`, `/widgets/…`, `/embed/…`; Infrastruktur: `/health`, `/ready`, `/metrics`) |
| **Endpunkte auf zwei Ports** | `vorhanden` (8080 API und Oberfläche, 9090 Infrastruktur und Exporte, nur im Cluster) |
| **Header / Content-Types** | `geprüft` (`x-tier1-password`, `x-team-password`, B3; hinter der b-api wird `Authorization: Bearer bdt_…` nur erkannt, nie genutzt; JSON, CSV, Markdown) |
| **Asynchrone Job-Endpunkte** | `geprüft` (`POST /jobs/refresh`, Status `GET /jobs/latest`) |
| **Timeout für Requests** | `geprüft` (Live-Abruf 20 s, Vorschaubild 8 s; kein Endpunkt synchron über 30 s) |
| **Readiness Status** | `bereit zur Übergabe` (offen: Vertretung, wer Updates anstößt) |

| Architektur | |
|---|---|
| **Überblick** | FastAPI-Backend und Angular-22-Oberfläche in einem Image. Server (Compose): eine Instanz auf einem Port für alle Stufen, Stufe 1 und 2 per Passwort; optional getrennte Instanzen. Cluster (Helm): ebenso eine Instanz als Standard, getrennte Instanzen team, partner, public optional |
| **Horizontale Skalierbarkeit** | `geprüft` (partner und public ja; team und Standard-Instanz 1 Pod wegen RWO-Volume, `Recreate`) |
| **Integriert in B-API** | `geprüft` (optional: Endpunkte hinter dem Dienste-Proxy `quellenpanel`, Erkennung je Anfrage; ohne b-api voll lauffähig) |
| **Schreibt Suggestions** | `geprüft` (nein) |
| **Nutzt Routing** | `geprüft` (nein, kein LLM) |
| **Nutzt API Keys** | `geprüft` (nein, Passwörter je Zugangsstufe) |
| **Repo über B-API** | `geprüft` (nein, öffentliche REST-API des Repositorys, nur lesend) |
| **Benötigte Dienste** | `geprüft` (keine; liest Repository und Vokabular `vocabs.openeduhub.de`) |

| Deployment und Infrastruktur | |
|---|---|
| **HELM** | `vorhanden` (`deploy/helm/quellenpanel` nach den Deployment-Vorgaben der IT: Common Lib, Values wie die b-api, ohne eigene Values ausrollbar; Standard eine Instanz, getrennte Rollen per `values-partner.yaml`/`values-public.yaml`) |
| **Docker-Files** | `vorhanden` (`Dockerfile`, `deploy/docker-compose.yml`, `docker-compose.yml` für Server mit Traefik, zieht bei jedem Bereitstellen das GitHub-Image; `QE_VERSION` legt eine Version fest) |
| **Abschaltbare Komponenten** | `geprüft` (ja: partner und public einzeln, in Compose per `SEPARATE_INSTANCES`; Ingress, NetworkPolicy, ServiceMonitor, Alarme per Value, alle ohne Vorgabe aus) |
| **Datenbank** | `geprüft` (nein) |
| **Große Daten** | `geprüft` (nein; Team-Volume 2 Gi, rund 25 MB belegt) |

| Security und Konfiguration | |
|---|---|
| **Authentifizierung** | `geprüft` (Stufe 0 offen; Stufe 1 Passwort `QE_TIER1_PASSWORD` auf team und partner, ohne Passwort geschlossen; Stufe 2 Team-Passwort mit signierter Sitzung, optional eigener Team-Host hinter VPN/SSO) |
| **Network Policy** | `vorhanden` (ein- und ausgehend; eingehend über die Common Lib, ausgehend als eigene Policy; ohne Vorgabe aus, bis T6 die Namespaces bestätigt) |
| **ENV Variablen** | `vorhanden` (Tabelle in `docs/betrieb.md`) |
| **Benötigte Secrets** | `vorhanden` (nur per Name, `config.existingSecret`: `QE_TEAM_PASSWORD`, `QE_SESSION_SECRET`, `QE_TIER1_PASSWORD`, je optional) |

| Monitoring und Betrieb | |
|---|---|
| **Prometheus** | `vorhanden` (`/metrics` auf 9090, ServiceMonitor über `global.metrics.servicemonitor.enabled`) |
| **Alarmregeln** | `vorhanden` (RebuildStale, NoData, High5xx, ExportFetchFailing; mit `promtool` getestet) |
| **B3-Tracing** | `vorhanden` (gelesen, an das Repository weitergegeben, `trace_id` in jeder Logzeile) |

| Ressourcen und Kosten | |
|---|---|
| **CPU, RAM und Storage** | `vorhanden` (gemessen: team 100m/448Mi, Limit 1/1Gi, PVC 2 Gi; partner 50m/192Mi, Limit 1/288Mi; public 50m/96Mi, Limit 1/160Mi) |
| **Kostenschätzung** | `vorhanden` (nur Betriebskosten. Standard eine Instanz: 0,1 CPU und 448 MiB angefordert plus 2 Gi Volume. Getrennte Instanzen: zusammen rund 0,25 CPU und 0,8 GiB angefordert (public mit 2 Replikas) plus 2 Gi Volume; keine Modelle, keine kostenpflichtigen Drittdienste) |
