# Kompatibilitätsmatrix: Zeile Quellenpanel

Eintrag für die gemeinsame Tabelle aller Dienste (Diensteleitfaden, Kapitel 6).

| Dienst-ID | braucht Dienste | Rechte am Schlüssel | Delegations-Scopes | LLM-Route | Repository-Bezug | nur gemeinsam mit |
|---|---|---|---|---|---|---|
| `quellenpanel` | keine | keine (läuft ohne b-api; optional hinter dem Dienste-Proxy, ohne Rechte am Schlüssel) | keine (Token wird nicht genutzt) | keine | direkt (öffentliche REST-API des Repositorys, nur lesend, anonym) | – |

Erläuterung:

- **braucht Dienste:** Kein anderer Dienst hinter der b-api. Standard ist eine Instanz
  `quellenpanel` für alle Stufen. Die optionalen getrennten Instanzen (`quellenpanel-partner`,
  `quellenpanel-public`) sind derselbe Dienst aus demselben Image und holen ihren Export von
  `quellenpanel` im selben Namespace.
- **Repository-Bezug „direkt“:** Die Team-Instanz liest Quelldatensätze, Facetten und
  Node-Metadaten über die öffentliche Such- und Node-API (`QE_REPO_URL`). Partner und Öffentlich
  rufen das Repository nur für Beispielinhalte einer Quelle und für Vorschaubilder auf. Welche
  Felder gelesen werden, legt das Repository-Profil fest (`profiles/<name>/profil.toml`), damit
  läuft der Dienst auch gegen andere edu-sharing-Repositorys. Beim Datenaufbau liest das Team
  zusätzlich das Quellen-Vokabular (`vocabs.openeduhub.de`, ebenfalls aus dem Profil).
- **Rechte:** Personen brauchen keine Rechte am Repository. Der Zugang zu Stufe 1 und 2 läuft
  über Passwörter der jeweiligen Instanz, nicht über Schlüssel der b-api.
