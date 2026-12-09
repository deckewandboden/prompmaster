# PROMPTFINISHER – Cookie- und Rechtsaudit 01.12.2026

## Status / Umfang

Geprüfter Ausgangsstand: `394ef301dc38cdd0a1c477c1f4084c0c311bbf62` (main).
Statische, gezielte Prüfung über die GitHub-Dateischnittstelle: Django-Konfiguration,
Accounts, Pro-Zugriff, Free-/Pro-Runtime und Bridges, Marketing HTML/JS/Locale/Pricing,
Caddy, öffentliche Rechtsseiten, Rechtstext-Seeding, Rechtsdokument-Administration,
Widerruf/Kündigung, Zahlungs-/Checkout-Anknüpfungspunkte, E-Mail-Queue,
Retention/Löschdienste, Deploy- und CI-Vertrag. Kein Vollscan aller Dateien oder
aller Transitivabhängigkeiten; keine Produktivdatenbank oder Live-Browser-Sitzung
in dieser Prüfung verfügbar.

## Cookie-Modul: Privacy by Design

- Keine CMP, kein Tracking-SDK, keine externen Requests im Cookie-Modul.
- Einmaliger, nichtmodularer (non-modal) Hinweis; zehn Oberflächensprachen.
- Kein Akzeptieren optionaler Dienste, keine fingierte Einwilligung.
- Nur explizite Kenntnisnahme: hostbezogener Cookie `pf_cookie_notice_v1=ack`,
  Path=/, SameSite=Lax, Secure bei HTTPS, 180 Tage. Keine ID, kein Server-Consentlog.
- Kein Setzen vor Betätigung, Escape schließt nur für die aktuelle Seite,
  Cookie-Details bleiben erneut aufrufbar. Die Anwendung funktioniert auch ohne
  Bestätigung und bei deaktivierten Cookies.
- Integration über Marketing-Index, Django-Basistemplate und serverseitige
  HTML-Derivate (Free/Pro, auch Rückfallrouten); originale Golden Masters unverändert.
- Aktuelle Datenschutzfassung 2026-12-01; bestehende Datenschutzversionen bleiben erhalten.
- Keine späteren Analyse-/Marketingdienste ohne separate Einwilligungssteuerung,
  dokumentierte Anbieter/Zwecke/Dauern, vorherige technische Sperre, gleichwertiges
  Ablehnen, nachweisbare Einwilligung und jederzeitigen Widerruf aktivieren.

## Cookie-Inventar (Konfigurations-/Quellcodebefund, Live-Verifikation offen)

| Name | Zweck | Lebensdauer / Einstellung | Quelle |
|---|---|---|---|
| sessionid | Authentifizierung/Sitzung | Standard 8h, Browser-Ende, Idle standardmäßig 30min | backend/config/settings.py |
| csrftoken | CSRF-Schutz | Django-Standard 52 Wochen; HttpOnly, Secure konfigurierbar | backend/config/settings.py |
| promptfinisher_language | gewählte Oberflächensprache | 365 Tage, SameSite=Lax, JS benötigt Lesezugriff | accounts/views.py, settings.py |
| pm_device_v2 | lizenzbezogene Gerätebindung | 400 Tage, HttpOnly, SameSite=Lax, Secure konfigurierbar | proaccess/views.py, services.py |
| pm_device | historische Gerätebindung | Migrations-/Löschpfad /pro/ | proaccess/views.py, services.py |
| pf_cookie_notice_v1 | gewünschtes Ausblenden des Hinweises | 180 Tage, fester Wert ack, kein Tracking | backend/static/js/pf_cookie_notice.20261201.js |

## Festgestellte Fehler und implementierte Gegenmaßnahmen

| ID | Schwere | Feststellung / Änderung |
|---|---|---|
| LEG-01 | Hoch | Free/Pro verwiesen auf netstyle-Firmenrechtstexte statt eigene Produktinformationen. HTML-Derivate jetzt mit eigenen Impressums-/Datenschutzlinks; Cookie-Details auf eigener Domain. |
| LEG-02 | Mittel | Historische Routen forderten externes Logo an. Lokales Produktlogo eingesetzt, Originaldateien und Integritätshashes unverändert. |
| LEG-03 | Hoch | Datenschutztext ohne vollständiges Cookie-Inventar und ohne neue Hinweispräferenz. Neue versionierte Datenschutzfassung. |
| LEG-04 | Hoch | Seed verwendete update_or_create für bestehende Version; konnte von LegalAcceptance referenzierte Texte und valid_from überschreiben. Inhaltliche Änderungen erhalten eine neue deterministische Versionskennung; historische Inhalte bleiben. |
| LEG-05 | Hoch | Custom-Admin erlaubte Änderungen an aktivem oder bereits bestätigtem Dokument. Form-Validierung verlangt eine neue Version für geänderte Inhalte, Typ, Version oder Gültigkeit. Historische nicht bestätigte/inaktive Entwürfe bleiben bearbeitbar. |
| LEG-06 | Hoch | Öffentliche Widerrufs-/Kündigungsantworten mit personenbezogenen Angaben hatten im View kein explizites Cache-Verbot. never_cache ergänzt. |
| LEG-07 | Mittel | Schlichtungsstelle bei Auswahl yes mit öffentlich sichtbarem Platzhalter. Veröffentlichung ohne Name, Anschrift und HTTPS-URL blockiert. Inhaltliche Richtigkeit muss Betreiber bestätigen. |
| LEG-08 | Mittel | USt-ID-Prüfung erlaubte nichtnumerische Zeichen. DE plus neun Ziffern erzwungen (keine amtliche Validierung). |
| LEG-09 | Mittel | Widerrufsformular suggerierte zwingend eine Bestellnummer. Vertrags-/Bestell-/Kundennummer als alternative Identifikation bezeichnet. |

## Weitere geprüfte rechtliche Anforderungen und offene Release-Gates

| Bereich | Befund | Abnahme vor Produktion |
|---|---|---|
| § 25 TDDDG / DSGVO | kein optionaler Trackingdienst in den gezielt geprüften eigenen JS-Dateien identifiziert; CSP img-src https erlaubt aber externe Bilder | Browser-Netzwerk- und Speicherinventar vor/nach Nutzeraktion für alle aktiven Routen, nach Anmeldung, Checkout, Logout, einschließlich Service Worker/IndexedDB und Drittanbieter-Ressourcen. Datenschutzbeauftragte prüft Erforderlichkeit insbesondere Gerätebindung, Speicherdauer und Hinweispräferenz. |
| § 5 DDG / §§ 36, 37 VSBG | Impressum, VSBG-Hinweis und Entfernung ehemaliger OS-Plattform im Seed vorhanden | USt-ID, HRB, Vertretungsberechtigte, DSB und Teilnahme-/Verpflichtungsstatus verbindlich durch Betreiber bestätigen; aktive Datenbanktexte prüfen. |
| § 356a BGB | öffentliche Widerrufsfunktion mit Bestätigungsseite, Timestamp und Mail-Queue implementiert | tatsächliche, unverzügliche Bestätigung auf dauerhaftem Datenträger über produktiven Mailprovider; jederzeit auffindbare Funktion, auch während Widerrufsfrist; Ausfall-/Retry-Test. |
| § 312k BGB | öffentliche Kündigungsfunktion und Bestätigung implementiert | tatsächlich angebotene Vertragsmodelle, frühestmöglicher Beendigungszeitpunkt, außerordentliche Fälle und tatsächlicher Zugang der Bestätigung prüfen. |
| § 312j BGB / § 3 PAngV / Art. 246a EGBGB | Marketing-Preise nennen 2,99 EUR/Monat und 35,88 EUR/Jahr inkl. MwSt.; Checkout-Rechtslinks, Verbraucherkennzeichnung und frühe Leistungserbringung vorhanden | konkrete Gesamtpreis-/Rabatt-/Gutscheinberechnung, Gesamtpreis-Hervorhebung, Zahlungsmittel, Lieferbeschränkungen, finaler Bestellbutton und Vertragsbestätigung auf dauerhaftem Datenträger im echten Mollie-Flow prüfen. |
| BFSG/BFSGV | Barrierefreiheitsinformationen vorhanden; Hinweis keyboard-bedienbar, responsive, keine Animation | Unternehmensanwendbarkeit und unabhängiger WCAG/EN 301 549-basierter Test einschließlich Checkout, Portal, Login, Fehlerzustände und mobil; keine Konformitätsbescheinigung ohne Nachweis. |
| DSGVO Art. 12–22, 28, 30, 32, 44 ff. | Export-, Lösch- und Retention-Dienste vorhanden, deklarierter serverseitiger Datenfluss | Provider-/Hosting-/Mail-/Backup-Verträge, tatsächliche Datenstandorte, Löschfristen, Auftragsverarbeitung, Drittlandtransfers, Berechtigungsgrenzen, Wiederherstellung und Verzeichnis der Verarbeitungstätigkeiten prüfen. |
| Zehn UI-Sprachen | Rechtsdokument-View markiert autoritative Inhalte ausdrücklich als Deutsch und zeigt Fallback-Hinweis | Zielmärkte und klare, verständliche Verbraucherinformationen je tatsächlich angebotener Sprache bzw. Markt definieren; keine ungeprüften Rechtsübersetzungen. |
| Digitale Produkte §§ 327 ff. BGB | Vertragsdokumente beschreiben digitale Dienstleistung, Lizenzlaufzeit und Updates | Mängel-/Abhilfe-/Aktualisierungsprozesse, Zugangsdauer, Rückerstattung und Informationspflichten fachlich prüfen. |
| Rechtstexte im Deploy | deploy.sh ruft den Seed automatisch auf | Abgleich mit gegebenenfalls administrativ freigegebenen neueren Rechtstexten; keine ungeprüfte Rückaktivierung durch Deploy; freigegebene Betreiberwerte dokumentieren. |

## Tests und Abnahme

Neue Regressionen in `backend/apps/legal/tests_public_legal.py`,
`backend/apps/proaccess/tests_ui_v2.py`, `scripts/browser_marketing_smoke.py`
und `scripts/browser_runtime_smoke.py`: HTML-Integration, lokale Rechtslinks,
unveränderte Golden Masters, Cookie erst bei Bestätigung, zehn Sprachen,
Wiederaufruf, Escape, Persistenz über Navigation, historischer Dokumentinhalt,
Cache-Control und Pflichtfeldvalidierung. Bestehende Workflow-Tests werden mit
bereits bestätigtem Hinweis ausgeführt, der echte Erstbesuch separat getestet.

Kein Merge, Deploy, produktiver Provideraufruf oder Zugriff auf echte Kundendaten
allein aufgrund dieses Audits. CI und vollständige Browser-/Provider-Abnahme
müssen belegt werden. Technische und rechtliche Prüfpunkte sind keine
Rechtsberatung oder rechtsverbindliche Freigabe.

## Rechtsquellen

- https://www.gesetze-im-internet.de/ttdsg/__25.html
- https://www.gesetze-im-internet.de/ddg/__5.html
- https://www.gesetze-im-internet.de/bgb/__356a.html
- https://www.gesetze-im-internet.de/bgb/__312k.html
- https://www.gesetze-im-internet.de/bgb/__312j.html
- https://www.gesetze-im-internet.de/pangv_2022/__3.html
- https://www.gesetze-im-internet.de/bgbeg/art_246a__1.html
- https://www.gesetze-im-internet.de/bgbeg/art_246a__4.html
- https://www.gesetze-im-internet.de/vsbg/__36.html
- https://www.gesetze-im-internet.de/bfsg/__3.html
- https://www.gesetze-im-internet.de/bfsgv/__19.html
- https://www.gesetze-im-internet.de/bgb/__327f.html
- https://eur-lex.europa.eu/eli/reg/2024/3228/oj
- https://eur-lex.europa.eu/eli/reg/2016/679/oj
