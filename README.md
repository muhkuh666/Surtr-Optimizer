<img src="images/icon.png" width="96" align="right" alt="Surtr Optimizer">

# 🔥 Surtr Optimizer

**Efficiency analytics & optimizer for Wolf boilers**

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-Muhkuh666-yellow?logo=buymeacoffee)](https://buymeacoffee.com/muhkuh666)

Home-Assistant-Integration, die deine Wolf-Gastherme (z. B. CGB-2 über ISM7/Ism7MQTT) **misst, bewertet und Schritt für Schritt effizienter macht**.
Gehört zur [Surtr Heating Card](https://github.com/muhkuh666/Surtr-Heating-Card). Diese zeigt die Werte im Reiter **Effizienz** an.

## Fahrplan

| Stufe | Inhalt | Status |
|---|---|---|
| 1 – Messen | Takt, Brennwertanteil, Gradtage, Verbrauch pro Gradtag, Effizienz-Score | ✅ v0.1 |
| 2 – Experimente | jeweils eine Parameteränderung, wetterbereinigter Vorher/Nachher-Vergleich, Logbuch | geplant |
| 3 – Regeln | Heizkurve nach dem schlechtesten Raum, Wetterprognose, Warmwasser-Fenster, Sicherheitsgrenzen | geplant |

## Was gemessen wird (Stufe 1)

Die Integration verfolgt jeden Brennerlauf einzeln, also nicht nur über die Zähler der Therme:

| Sensor | Bedeutung |
|---|---|
| `sensor.surtr_optimizer_efficiency_score` | 0–100: zur Hälfte die Ø Laufzeit pro Start im Verhältnis zum Ziel, zur Hälfte der Brennwertanteil. Attribute: Tageshistorie (60 Tage), 7- und 30-Tage-Werte |
| `sensor.surtr_optimizer_kwh_per_degree_day_7d` | **Haupt-Kennzahl:** Energie pro Gradtag (G20/15). Wetterbereinigt und damit zwischen Wochen vergleichbar |
| `…_starts_today`, `…_starts_heating_today`, `…_starts_dhw_today` | Brennerstarts, getrennt nach Heizung und Warmwasser (über das 3-Wege-Ventil) |
| `…_avg_runtime_today`, `…_avg_runtime_7d`, `…_starts_per_day_7d` | Takt-Kennzahlen |
| `…_condensing_share_today`, `…_condensing_share_7d` | Anteil der Brennerzeit mit Rücklauf unter der Brennwertgrenze (Standard 45 °C) |
| `…_avg_modulation_today`, `…_burner_hours_today` | Mittlere Modulation und Brennerstunden |
| `…_energy_today`, `…_energy_7d` | kWh aus dem Gaszähler, ersatzweise geschätzt aus Modulation × Nennleistung |
| `…_degree_days_today`, `…_degree_days_7d` | Gradtage |

Die Daten liegen in `.storage` und überstehen Neustarts.

## Installation
1. HACS → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/muhkuh666/Surtr-Optimizer`, Typ **Integration**.
2. Installieren und Home Assistant neu starten.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen → Surtr Optimizer*.
   Die Ism7MQTT-Entitäten werden vorgeschlagen. Ergänze nur noch deinen Gaszähler und den Umrechnungsfaktor (Brennwert × Zustandszahl von der Gasrechnung).

Alle Werte lassen sich später unter *Konfigurieren* ändern.

Icon und Logo bringt die Integration im Ordner `brand/` selbst mit. Ab Home Assistant 2026.3 zeigt Home Assistant sie automatisch an, für den hellen und den dunklen Modus.

## Lizenz
MIT © muhkuh666
